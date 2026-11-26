import unittest,tempfile,json,math,time,threading,urllib.request,urllib.error
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from Application.Final import SYNTHETIC,PHYSICAL
from Application.Final.protocol import Frame,Kind,WIRE_SIZE
from Application.Final.evidence import parse_line,encode_line,registers_match,MeasurementGate
from Application.Final.offline import TEST_KEY,fixture_qualification,window_lines,feed_window,run
from Application.Final.controller import Controller
from Application.Final.store import ExperienceStore,digest
from Application.Final.learning import Learner,Parameters,cost,context,wilson
from Application.Final.coordination import Node
from Application.Final.safety import Qualification,Safety,MODES
from Application.Final.transport import ReceiverSerial,MockReceiver

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name);self.controllers=[]
    def tearDown(self):
        for c in self.controllers:c.close()
        self.tmp.cleanup()
    def controller(self):
        c=Controller(self.folder/str(len(self.controllers)),fixture_qualification(),TEST_KEY,'room')
        self.controllers.append(c);return c
    def gate(self):return MeasurementGate(fixture_qualification(),SYNTHETIC)
    def feed(self,lines,gate=None):
        gate=gate or self.gate();result=None
        for line in lines:
            value=gate.feed(parse_line(line,TEST_KEY),'room|P3B0','session',1000)
            if value is not None:result=value
        return result,gate
    def evidence(self,config=1,received=10,session='s',timestamp=1000,identity='e'):
        e=self.feed(window_lines(config,received))[0]['evidence']
        return dict(e,experience_id=identity,session_id=session,timestamp=timestamp)
    def learner(self):
        c=self.controller();return c.learner
    def train(self,l,config,received=10,count=12,start=1000,ctx='room|P3B0'):
        for i in range(count):l.update(dict(self.evidence(config,received,str(i%2),start+i,f'{config}-{start}-{i}'),context=ctx))

class WireTests(Base):
    def test_roundtrip_all_kinds(self):
        for kind in Kind:
            f=Frame(kind,session=1,node=1,boot=2,peer_boot=3,transaction=4,config=1)
            self.assertEqual(Frame.decode(f.encode(TEST_KEY),TEST_KEY),f);self.assertEqual(len(f.encode(TEST_KEY)),108)
    def test_wrong_key(self):
        with self.assertRaises(ValueError):Frame.decode(Frame(Kind.DATA).encode(TEST_KEY),b'x'*32)
    def test_corrupt_payload(self):
        raw=bytearray(Frame(Kind.DATA).encode(TEST_KEY));raw[30]^=1
        with self.assertRaises(ValueError):Frame.decode(bytes(raw),TEST_KEY)
    def test_completion_without_start(self):
        with self.assertRaises(ValueError):Frame(Kind.SUMMARY,completed=1).encode(TEST_KEY)
    def test_session_duration_distinct_from_trial(self):
        Frame(Kind.SESSION_START,lease_ms=1800000).validate()
        with self.assertRaises(ValueError):Frame(Kind.PROPOSE,lease_ms=180001).validate()
    def test_bad_unsigned_values(self):
        for v in (-1,True,1.2,2**64):
            with self.subTest(value=v),self.assertRaises(ValueError):Frame(Kind.DATA,attempt=v).validate()
    def test_serial_crc(self):
        raw=bytearray(window_lines()[0]);raw[10]^=1
        with self.assertRaises(ValueError):parse_line(bytes(raw),TEST_KEY)
    def test_signal_and_length(self):
        t=parse_line(window_lines()[0],TEST_KEY)
        for field,value in [('rssi',999),('snr_quarters',-999)]:
            with self.assertRaises(ValueError):parse_line(encode_line(replace(t,**{field:value}),TEST_KEY),TEST_KEY)
        with self.assertRaises(ValueError):parse_line(b'x'*1025,TEST_KEY)
    def test_registers_require_rx_mode_ldro_power_frequency(self):
        regs=parse_line(window_lines()[0],TEST_KEY).registers
        self.assertTrue(registers_match(25,regs))
        for index,value in [(0,0x81),(1,0x82),(2,0x74),(3,12),(4,0x8f),(5,7),(8,0)]:
            r=bytearray(regs);r[index]=value;self.assertFalse(registers_match(25,r))

class EvidenceTests(Base):
    def test_all_received(self):self.assertEqual(self.feed(window_lines())[0]['verified_pdr'],1)
    def test_zero_received_complete_denominator(self):self.assertEqual(self.feed(window_lines(received=0))[0]['verified_pdr'],0)
    def test_leading_loss_preserved(self):
        lines=window_lines();lines=[lines[0]]+lines[4:]
        # Reindex serial evidence: missing RF notifications never existed on USB.
        fixed=[encode_line(replace(parse_line(l,TEST_KEY),sequence=i+1),TEST_KEY) for i,l in enumerate(lines)]
        self.assertEqual(self.feed(fixed)[0]['verified_pdr'],.7)
    def test_trailing_loss_finalized(self):
        e=self.feed(window_lines(received=7))[0]['evidence'];self.assertEqual(e['trailing_loss_burst'],3)
    def test_duplicate_not_double_counted(self):self.assertEqual(self.feed(window_lines(received=7,duplicate=True))[0]['verified_pdr'],.7)
    def test_serial_gap_invalidates(self):
        lines=window_lines();del lines[3];self.assertFalse(self.feed(lines)[0]['valid'])
    def test_missing_summary_unknown(self):self.assertIsNone(self.feed(window_lines(summary=False))[0])
    def test_reset_before_first_reception_unknown(self):
        lines=window_lines(received=0);t=parse_line(lines[-1],TEST_KEY)
        lines[-1]=encode_line(replace(t,frame=replace(t.frame,boot=2)),TEST_KEY)
        self.assertFalse(self.feed(lines)[0]['valid'])
    def test_receiver_reset_invalidates(self):
        lines=window_lines();lines[-1]=encode_line(replace(parse_line(lines[-1],TEST_KEY),rx_boot=2),TEST_KEY)
        self.assertIsNone(self.feed(lines)[0])
    def test_overrun_and_phy_flags_reject(self):
        for flags in (0,1,3,5,6):self.assertFalse(self.feed(window_lines(flags=flags))[0]['valid'])
    def test_summary_incomplete_reject(self):
        lines=window_lines();t=parse_line(lines[-1],TEST_KEY);lines[-1]=encode_line(replace(t,frame=replace(t.frame,completed=1022)),TEST_KEY)
        self.assertFalse(self.feed(lines)[0]['valid'])
    def test_wrong_payload_identity(self):
        lines=window_lines();t=parse_line(lines[2],TEST_KEY);lines[2]=encode_line(replace(t,frame=replace(t.frame,transaction=55)),TEST_KEY)
        self.assertFalse(self.feed(lines)[0]['valid'])
    def test_physical_gate_issued_digest(self):
        result,g=self.feed(window_lines());e=result['evidence'];self.assertTrue(g.authentic(e));self.assertFalse(g.authentic(dict(e,received=2)))
    def test_control_overhead_is_nonzero_model(self):self.assertGreater(self.feed(window_lines())[0]['evidence']['control_airtime_ms'],0)
    def test_loss_burst_never_bridges_trial_recovery_gap(self):
        c=self.controller();feed_window(c,1,0,1,1);feed_window(c,1,0,1,2)
        self.assertEqual(c.previous['trailing_loss_burst'],10)

class LearningTests(Base):
    def test_small_sample_not_eligible(self):
        l=self.learner();self.train(l,1,count=1);self.assertFalse(l.candidates('room|P3B0',1001,(1,25))[0]['eligible'])
    def test_cheap_reliable_wins_with_evidence(self):
        l=self.learner();self.train(l,25);self.train(l,1,start=1020)
        d=l.choose('room|P3B0',1050,25,(1,25),25,10);self.assertEqual(d['selected'],1);self.assertTrue(d['candidates'][0]['eligible'])
    def test_unreliable_cheap_rejected(self):
        l=self.learner();self.train(l,25);self.train(l,1,received=5,start=1020)
        self.assertEqual(l.choose('room|P3B0',1050,25,(1,25),25,10)['selected'],25)
    def test_evidence_changes_decision(self):
        l=self.learner();self.assertEqual(l.choose('room|P3B0',1000,25,(1,25),25,10)['selected'],25)
        self.train(l,1);self.assertEqual(l.choose('room|P3B0',1020,25,(1,25),25,10)['selected'],1)
    def test_dwell_and_switch_cost(self):
        l=self.learner();self.train(l,25);self.train(l,1,start=1020)
        self.assertEqual(l.choose('room|P3B0',1050,25,(1,25),25,0)['selected'],25)
        self.assertEqual(l.choose('room|P3B0',1050,25,(1,25),25,10,1e8)['selected'],25)
    def test_stale_data_withheld(self):
        l=self.learner();self.train(l,1);self.assertFalse(l.candidates('room|P3B0',10000,(1,25))[0]['eligible'])
    def test_two_bad_windows_reassess(self):
        l=self.learner();self.train(l,1);self.train(l,1,received=2,count=2,start=1020)
        self.assertEqual(l.choose('room|P3B0',1030,1,(1,25),25,10)['reason'],'SUSTAINED_DETERIORATION_REASSESS')
    def test_applied_action_only(self):
        l=self.learner();e=self.evidence(config=25);l.update(dict(e,recommended_config=1));self.assertEqual(l.records[0]['applied_config'],25)
    def test_invalid_incomplete_cross_domain_reject(self):
        l=self.learner();e=self.evidence()
        for changes in ({'censored':True},{'qualified':False},{'complete':False},{'domain':PHYSICAL},{'attempts':0},{'timestamp':float('nan')}):
            with self.assertRaises(ValueError):l.update(dict(e,**changes))
    def test_physical_requires_measurement_gate(self):
        s=ExperienceStore(self.folder/'p.db',PHYSICAL)
        try:
            with self.assertRaises(ValueError):Learner(s).update(dict(self.evidence(),domain=PHYSICAL))
        finally:s.close()
    def test_duplicate_idempotent_conflict_reject(self):
        l=self.learner();e=self.evidence();self.assertTrue(l.update(e));self.assertFalse(l.update(e))
        with self.assertRaises(ValueError):l.update(dict(e,received=3))
    def test_unknown_not_feasible(self):
        l=self.learner();d=l.choose('new',1000,25,(),25);self.assertIsNone(d['selected']);self.assertFalse(any(r['eligible'] for r in d['candidates']))
    def test_cost_not_joules(self):
        self.assertLess(cost(1)['value'],cost(25)['value']);self.assertIsNone(cost(1)['measured_joules'])
        self.assertGreater(cost(1,received_fraction=.5)['value'],cost(1)['value'])
    def test_confidence_nine_of_ten(self):self.assertLess(wilson(9,10)[0],.9)
    def test_context_uses_closed_previous(self):self.assertEqual(context(None,'indoor'),'indoor|START')
    def test_single_session_insufficient(self):
        l=self.learner()
        for i in range(10):l.update(self.evidence(timestamp=1000+i,identity=str(i)))
        self.assertFalse(l.candidates('room|P3B0',1020,(1,25))[0]['eligible'])
    def test_bounded_exploration_can_try_new_qualified_arm(self):
        l=self.learner();self.train(l,25,count=6)
        decision=l.choose('room|P3B0',1020,25,(1,25),25,dwell=6,exploration=True)
        self.assertEqual(decision['selected'],1);self.assertEqual(decision['reason'],'OPERATOR_ALLOWED_BOUNDED_EXPLORATION')

class StoreTests(Base):
    def test_restart_preserves_learning(self):
        l=self.learner();self.train(l,1);path=l.store.path
        reopened=ExperienceStore(path,SYNTHETIC)
        try:self.assertEqual(Learner(reopened).records,l.records)
        finally:reopened.close()
    def test_checkpoint_restore_new_path(self):
        l=self.learner();self.train(l,1);p=l.store.checkpoint(self.folder/'checkpoints')
        restored=ExperienceStore.restore(p,self.folder/'restored.db')
        try:self.assertEqual(restored.experiences(),l.records)
        finally:restored.close()
        with self.assertRaises(ValueError):ExperienceStore.restore(p,l.store.path)
    def test_checkpoint_corruption_detected(self):
        l=self.learner();p=Path(l.store.checkpoint(self.folder/'checkpoints'));d=json.loads(p.read_text());d['payload']['domain']=PHYSICAL;p.write_text(json.dumps(d))
        with self.assertRaises(ValueError):ExperienceStore.restore(p,self.folder/'new.db')
    def test_database_tamper_detected(self):
        l=self.learner();l.update(self.evidence());l.store.db.execute("UPDATE experiences SET body='{}'");l.store.db.commit()
        with self.assertRaises(ValueError):l.store.verify()
    def test_domain_cannot_mix(self):
        l=self.learner()
        with self.assertRaises(ValueError):ExperienceStore(l.store.path,PHYSICAL)
    def test_transaction_rollback(self):
        l=self.learner();e=self.evidence()
        with self.assertRaises(ValueError):l.store.append(e,{'model_version':'wrong','experience_id':'e'})
        self.assertEqual(l.store.experiences(),[])

class CoordinationTests(Base):
    def nodes(self):
        rx=Node('RX',2,20,1,1,10);tx=Node('TX',1,10,1,2,20);rx.arm(0,600);tx.arm(0,600);return rx,tx
    def handshake(self,drop=None):
        rx,tx=self.nodes();p=rx.propose(1,1,0,180);a=tx.receive(p,.6)[0]
        if drop=='ack':return rx,tx
        c=rx.receive(a,8)[0];ca=tx.receive(c,9)[0]
        if drop=='commit_ack':tx.committed_on_air(16);return rx,tx
        tx.committed_on_air(16);rx.receive(ca,16.01)
        applied=tx.tick(22.1)[0];rx.tick(22.1)
        if drop=='applied':return rx,tx
        verify=rx.receive(applied,23)[0];ok=tx.receive(verify,24)[0]
        if drop!='link_ok':rx.receive(ok,31)
        return rx,tx
    def test_paced_switch_and_lease(self):
        rx,tx=self.handshake();self.assertEqual((rx.state,tx.state),('LINK VERIFIED','LINK VERIFIED'));rx.tick(203);tx.tick(203);self.assertEqual((rx.config,tx.config),(25,25))
    def test_lost_control_messages_recover(self):
        for drop in ('ack','commit_ack','applied','link_ok'):
            rx,tx=self.handshake(drop);rx.tick(250);tx.tick(250);self.assertEqual((rx.config,tx.config),(25,25));self.assertNotEqual(rx.state,'LINK VERIFIED')
    def test_tx_cannot_switch_before_commit_sent(self):
        rx,tx=self.nodes();p=rx.propose(1,1,0,180);a=tx.receive(p,1)[0];c=rx.receive(a,2)[0];tx.receive(c,3);tx.tick(10);self.assertEqual(tx.config,25);tx.tick(24);self.assertEqual(tx.state,'RENDEZVOUS')
    def test_wrong_boot_and_replay_rejected(self):
        rx,tx=self.nodes();p=rx.propose(1,1,0,180);self.assertEqual(tx.receive(replace(p,boot=999),1),[]);tx.receive(p,1);tx.recover();self.assertEqual(tx.receive(p,2),[])
    def test_duplicate_does_not_extend_deadline(self):
        rx,tx=self.nodes();p=rx.propose(1,1,0,180);tx.receive(p,1);deadline=tx.deadline;tx.receive(p,10);self.assertEqual(tx.deadline,deadline)
    def test_reboot_disarms(self):
        rx,tx=self.handshake();tx.reboot(11);self.assertEqual(tx.config,25);self.assertEqual(tx.state,'DISARMED')
    def test_bad_readback_recovers(self):
        rx,tx=self.nodes();p=rx.propose(1,1,0,180);a=tx.receive(p,1)[0];c=rx.receive(a,2)[0];ca=tx.receive(c,3)[0];tx.committed_on_air(4);rx.receive(ca,4);tx.tick(11,False);self.assertEqual(tx.state,'RENDEZVOUS')

class SafetyTests(Base):
    def safety(self):
        self.now=1000.;q=Qualification(PHYSICAL,(1,25),25,1,2,101,202,'receipt',10000,.08,433920000,10000)
        return Safety(q,lambda:self.now,lambda:self.now)
    def receipt(self):return dict(approval_id='approved_test_001',board='RX',port='COM12',allowed_actions=['open','read','write','rf','switch','auto','explore'],session_id=1,expires_utc=2000,max_seconds=600,max_switches=3,configurations=[1,25],antenna_power_regulatory_confirmed=True,qualification_sha256='receipt',remote_tx={'node':1,'firmware':101,'rf_authorized':True})
    def authorize(self,s,r=None):s.authorize(r or self.receipt(),self.folder/'consumed')
    def test_starts_disarmed(self):self.assertEqual(self.safety().mode,MODES[0])
    def test_old_permission_missing(self):
        with self.assertRaises(PermissionError):self.safety().permits('open')
    def test_remote_tx_explicit(self):
        with self.assertRaises(PermissionError):self.authorize(self.safety(),dict(self.receipt(),remote_tx=None))
    def test_approval_single_use(self):
        self.authorize(self.safety())
        with self.assertRaises(FileExistsError):self.authorize(self.safety())
    def test_supervised_approval_required(self):
        s=self.safety();self.authorize(s);s.arm(MODES[1],600)
        with self.assertRaises(PermissionError):s.proposal(1,1,180000)
        s.proposal(1,1,180000,True)
    def test_auto_scope_required(self):
        s=self.safety();r=self.receipt();r['allowed_actions'].remove('auto');self.authorize(s,r)
        with self.assertRaises(PermissionError):s.arm(MODES[2],600)
    def test_expiry_rejects(self):
        s=self.safety();self.authorize(s);self.now=1700
        with self.assertRaises(PermissionError):s.permits('read')
    def test_unqualified_action_and_budget(self):
        s=self.safety();self.authorize(s);s.arm(MODES[2],600)
        with self.assertRaises(PermissionError):s.proposal(27,1,180000)
        for txn in (1,2,3):s.proposal(1,txn,180000)
        with self.assertRaises(PermissionError):s.proposal(1,4,180000)
    def test_unqualified_receipt_rejects(self):
        p=self.folder/'q.json';p.write_text('{}')
        with self.assertRaises(ValueError):Qualification.load(p,self.folder)
    def test_no_automatic_serial_retry(self):
        s=self.safety();self.authorize(s)
        class Device:
            def __init__(self,**kw):self.kw=kw;self.calls=[]
            def open(self):self.calls.append('open')
            def close(self):self.calls.append('close')
            def read(self,n):return b''
            def write(self,b):self.calls.append(b);return len(b)
        t=ReceiverSerial(s,Device);t.open();device=t.serial;self.assertEqual(device.port,'COM12');self.assertEqual(device.kw['baudrate'],115200)
        t.close()
        with self.assertRaises(PermissionError):t.open()
        self.assertEqual(device.calls,['open','close'])
    def test_read_only_blocks_commands(self):
        s=self.safety();r=self.receipt();r['allowed_actions']=['open','read'];r['remote_tx']=None;self.authorize(s,r)
        with self.assertRaises(PermissionError):ReceiverSerial(s).send('ARM 1 300 80000 10000')

class IntegrationTests(Base):
    def test_parser_to_persistent_dashboard_state(self):
        c=self.controller();feed_window(c,1,8,1,1);s=c.snapshot();self.assertEqual(s['updates'],1);self.assertEqual(s['verified_pdr'],.8);self.assertEqual(s['applied'],1);self.assertEqual(s['valid_physical_experiences'],0)
    def test_invalid_coverage_no_update(self):
        c=self.controller();feed_window(c,1,8,1,1,flags=1);self.assertEqual(c.snapshot()['updates'],0)
    def test_disconnected_arm_veto(self):
        with self.assertRaises(PermissionError):self.controller().arm(MODES[2])
    def test_serial_exception_closes_once(self):
        c=self.controller();c.transport=MockReceiver([ConnectionError('unplugged')]);c.connected=True;c.poll();self.assertFalse(c.connected);self.assertTrue(c.transport.closed);self.assertEqual(c.phase,'FAILED')
    def test_twelve_synthetic_scenarios_no_hardware(self):
        c=self.controller();report=run(c);self.assertEqual(len(report['scenarios']),12);self.assertEqual(report['updates'],280);self.assertEqual(c.recommend()['selected'],1)
        self.assertEqual(report['scenarios'][-2]['updates_before'],report['scenarios'][-2]['updates_after'])
    def test_synthetic_runner_rejects_physical(self):
        c=self.controller();c.q=Qualification(PHYSICAL)
        with self.assertRaises(PermissionError):run(c)
    def test_http_state_assets_and_cross_origin_block(self):
        from Application.Final.dashboard import make_server
        c=self.controller()
        class Playback:
            def state(self):return {}
        server=make_server(c,Playback(),0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url=f'http://127.0.0.1:{server.server_port}'
            with urllib.request.urlopen(url+'/final/state') as r:self.assertEqual(json.load(r)['updates'],0)
            with urllib.request.urlopen(url) as r:self.assertIn(b'id="final-panel"',r.read())
            req=urllib.request.Request(url+'/final/control',data=b'{"command":"auto"}',headers={'Origin':'https://evil.example','Content-Type':'application/json'})
            with self.assertRaises(urllib.error.HTTPError) as result:urllib.request.urlopen(req)
            self.assertEqual(result.exception.code,403)
        finally:server.shutdown();server.server_close();thread.join()

class QualificationBenchTests(Base):
    def bench(self):
        from Application.Final.bench import BenchAuthority
        import hashlib
        path=self.folder/'manifest.json';path.write_text('{"test":true}')
        receipt=dict(schema='final-bench-1',approval_id='bench_test_001',board='RX',port='COM12',session_id=7,
            expires_utc=time.time()+1000,max_seconds=600,tx_rf_authorized=True,rx_rf_authorized=True,
            antenna_power_regulatory_confirmed=True,manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            configurations=[25,1],operator_reviewed=True)
        return BenchAuthority,receipt,path
    def test_preview_does_not_consume_authority(self):
        cls,r,p=self.bench();a=cls(r,p)
        with self.assertRaises(PermissionError):a.permits('open')
    def test_bench_needs_both_rf_scopes(self):
        cls,r,p=self.bench()
        for field in ('tx_rf_authorized','rx_rf_authorized','antenna_power_regulatory_confirmed'):
            with self.assertRaises(PermissionError):cls(dict(r,**{field:False}),p)
    def test_bench_build_and_fixed_duration(self):
        cls,r,p=self.bench()
        with self.assertRaises(PermissionError):cls(dict(r,max_seconds=601),p)
        with self.assertRaises(PermissionError):cls(dict(r,manifest_sha256='wrong'),p)
    def test_bench_error_closes_no_retry_no_learning(self):
        from Application.Final.bench import execute
        cls,r,p=self.bench();a=cls(r,p)
        class Device:
            def __init__(self,**kw):pass
            def open(self):pass
            def close(self):pass
            def write(self,data):return len(data)
            def read(self,n):return b'E1,FAULT\n'
        with patch('Application.Final.bench.ROOT',self.folder):result=execute(a,self.folder/'capture',TEST_KEY,{'TX':101,'RX':202},Device)
        self.assertEqual(result['serial_opens'],1);self.assertEqual(result['serial_closes'],1);self.assertEqual(result['learner_updates'],0)
        self.assertEqual([x['command'] for x in result['commands']],['READ','STOP']);self.assertEqual(result['status'],'STOPPED')
    def test_recorded_export_cannot_control(self):
        from Application.Final.manage import RecordedController
        c=self.controller();feed_window(c,1,10,1,1);p=c.export();replay=RecordedController(p)
        self.assertFalse(replay.snapshot()['connected'])
        with self.assertRaises(PermissionError):replay.arm(MODES[2])
    def test_cost_rejects_nan(self):
        with self.assertRaises(ValueError):cost(1,control_airtime_ms=float('nan'))
    def test_settings_reject_zero_evidence_threshold(self):
        c=self.controller()
        with self.assertRaises(ValueError):Learner(c.store,Parameters(min_windows=0))

if __name__=='__main__':unittest.main()
