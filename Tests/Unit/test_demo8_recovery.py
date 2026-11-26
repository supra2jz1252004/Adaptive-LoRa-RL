"""Offline recovery policy/executor regressions; temporary stores and no COM."""
import dataclasses,json,subprocess,tempfile,unittest,zlib
from pathlib import Path
from unittest.mock import patch
from Application.Final.demo8_protection import LinkSample
from Application.Final.demo8_recovery import MODE,assess,projection
from Application.Final.safety_supervisor import Evidence,Scope,evaluate
from Application.Final.profiles import DEMO8,FULL
from Application.Final.portable import PortableEngine
from Application.Final.portable_live import Live,arguments,sample_line
from Application.Final.portable_serial import StartupRecovery
from Tools.Diagnostics.replay_demo8_recovery import replay

ROOT=Path(__file__).resolve().parents[2]

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.samples=tuple(LinkSample(880+12*i,8,'tx',4,i+1,-85,11.) for i in range(11))
        self.scope=Scope(domain='SYNTHETIC',operator_allowed=tuple(range(1,9)),functionally_tested=tuple(range(1,9)),firmware_profile=DEMO8)
        self.e=Evidence(1000,1000,999,8,8,8,'rx','rx','tx',True,True,True,True,True,True,1200,300,'VERIFIED_SYNTHETIC_ONLY',3,4,300,1,.9,0,26.,0.,-85.,(.9,),2217.,3000.,(),False,self.samples)
    def decision(self,**changes):return evaluate(3,'RL_EXPLORATION_PROPOSAL',dataclasses.replace(self.e,**changes),self.scope,8)
    def test_five_strong_and_ten_counter_intervals_are_independent_of_training(self):
        r=assess(self.samples,8,1000,DEMO8)
        self.assertTrue(r['active']);self.assertEqual((r['count'],r['attempts'],r['received']),(5,10,10))
        self.assertEqual(projection(r,8,1)['projected_margin_db'],14.5)
        self.assertFalse(assess(self.samples[1:],8,1000,DEMO8)['active'])
        d=self.decision();self.assertEqual((d.decision,d.target,d.mode),('OVERRIDE',1,MODE))
        for pdr in (None,.9,1.):self.assertEqual(self.decision(pdr=pdr,dwell=0).target,1)
    def test_noisy_or_declining_signal_restarts_recovery_streak(self):
        for i in range(6,11):
            rows=list(self.samples);rows[i]=dataclasses.replace(rows[i],rssi=-100)
            self.assertFalse(assess(rows,8,1000,DEMO8)['active'])
        rows=list(self.samples)
        rows[-2:]=[dataclasses.replace(r,snr=9.) for r in rows[-2:]]
        self.assertEqual(assess(rows,8,1000,DEMO8)['reason'],'RECOVERY_SIGNAL_TREND_UNSTABLE')
        self.assertIn('RECOVERY_SIGNAL_TREND_UNSTABLE',self.decision(snr_trend=-1.1).reasons[-1])
    def test_intermittent_loss_duplicate_epoch_and_staleness_fail_closed(self):
        rows=list(self.samples)
        rows[6:]=[dataclasses.replace(r,counter=r.counter+1) for r in rows[6:]]
        self.assertEqual(assess(rows,8,1000,DEMO8)['reason'],'RECENT_COUNTER_LOSS_BLOCKS_RECOVERY')
        for bad in (dataclasses.replace(self.samples[-1],counter=10),dataclasses.replace(self.samples[-1],epoch=5),
                    dataclasses.replace(self.samples[-1],snr=float('nan'))):
            self.assertFalse(assess(self.samples[:-1]+(bad,),8,1000,DEMO8)['active'])
        self.assertFalse(assess(self.samples,8,1100,DEMO8)['active'])
        self.assertIn('NO_FRESH_PACKET',self.decision(now=1100).reasons)
    def test_target_specific_headroom_selects_intermediate_or_holds(self):
        # SF7/2 has only 8.5 dB projected margin. SF7/6 has 12.5: do not jump to #1.
        rows=tuple(dataclasses.replace(r,snr=5.) for r in self.samples)
        d=self.decision(signal_samples=rows,snr_margin=20.)
        self.assertEqual(d.target,2)
        scope=dataclasses.replace(self.scope,functionally_tested=(1,8))
        d=evaluate(1,'RL_EXPLORATION_PROPOSAL',dataclasses.replace(self.e,signal_samples=rows,snr_margin=20.),scope,1)
        self.assertEqual(d.decision,'HOLD');self.assertIn('TARGET_1_BLOCKED:PROJECTED_TARGET_SNR_HEADROOM_INSUFFICIENT',d.reasons)
        # No 10%-benefit target for a power-only #2 -> #1 change.
        rows=tuple(dataclasses.replace(r,config=2) for r in self.samples)
        self.assertFalse(assess(rows,2,1000,DEMO8)['active'])
        rows=tuple(dataclasses.replace(r,rssi=-90) for r in self.samples)
        self.assertGreaterEqual(projection(assess(rows,8,1000,DEMO8),8,1)['projected_rssi_dbm'],-95)
    def test_every_hardware_gate_and_cooldown_survives(self):
        cases=[({'controls':False},'READ_ONLY_NO_CONTROL_AUTHORITY'),({'armed':False},'RADIO_NOT_CONNECTED_AND_ARMED'),
            ({'status_timestamp':980},'STALE_RX_STATUS'),({'phy_ok':False},'PHY_TRANSITION_OR_CONTINUITY_INVALID'),
            ({'continuity_ok':False},'PHY_TRANSITION_OR_CONTINUITY_INVALID'),({'status_boot':'other'},'BOOT_ID_MISMATCH'),
            ({'status_config':1},'SOURCE_CONFIG_NOT_CONFIRMED'),({'switch_state':'VERIFYING'},'SWITCH_PENDING_OR_FAILED'),
            ({'switch_state':'FAILED_SWITCH_TIMEOUT'},'SWITCH_PENDING_OR_FAILED'),({'switches':4},'SWITCH_LIMIT_REACHED'),
            ({'lease_remaining':100},'LEASE_TOO_SHORT'),({'since_switch':89},'SWITCH_DWELL_TIME'),
            ({'session_elapsed':59},'AIRTIME_ACCUMULATION_WAIT'),({'control_airtime_ms':3001},'CONTROL_OVERHEAD_BUDGET'),
            ({'tx_boot':'other'},'RECOVERY_SOURCE_EVIDENCE_MISMATCH')]
        for values,reason in cases:
            with self.subTest(values=values):
                d=self.decision(**values);self.assertEqual(d.decision,'HOLD');self.assertIn(reason,d.reasons)
        d=self.decision(evidence_rows=((1,20,12,2,1,999,True),))
        self.assertNotEqual(d.target,1)
    def test_normal_rl_confidence_exploration_and_full72_unchanged(self):
        e=dataclasses.replace(self.e,signal_samples=(),dwell=3,pdr=1.,recent_pdrs=(1.,1.))
        d=evaluate(1,'RL_EXPLORATION_PROPOSAL',e,self.scope,8)
        self.assertIn('BOUNDED_EXPLORATION_NOT_DUE_OR_AUTHORIZED',d.reasons)
        d=evaluate(1,'RL_EVIDENCE_BACKED_PROPOSAL',e,self.scope,8)
        self.assertIn('INDEPENDENT_RELIABILITY_GATE_FAILED',d.reasons)
        self.assertFalse(assess(self.samples,8,1000,FULL)['active'])
    def test_executor_per_packet_and_verification_rejects_wrong_sync(self):
        for fault in ('wrong_sync','wrong_registers','correct'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as folder:
                args=arguments(['--sample','--firmware-profile',DEMO8,'--output',folder,'--seconds','3300','--max-switches','4'])
                args.auto=True;app=Live(args,serial_factory=lambda **kw:self.fail('Transport open'))
                app.controls=app.armed_sent=True;app.scope=self.scope;app.base_functional=self.scope.functionally_tested
                app.engine=PortableEngine(Path(folder),'test',sample=True,profile=DEMO8);engine=app.engine
                app.phase='CONNECTED';app.started=100;app.startup_verified_at=100;app.startup=StartupRecovery(DEMO8,100);app.startup.verified=True
                commands=[];seq=0;now=1000
                class Port:
                    def write(self,data):commands.append(data.decode().strip());return len(data)
                app.serial=Port()
                def feed(n,cfg=8,epoch=4,txn=0,body=None,weak=False,bad=False,tick=True):
                    nonlocal seq,now
                    seq+=1;now+=12
                    raw=sample_line(seq,n,cfg,epoch,txn,body=body,profile=DEMO8)
                    if body is None:
                        fields=raw.decode().strip().split(',')[:-1];fields[-2:]=['-100','8'] if weak else ['-85','44']
                        if bad:fields[-3]='81'+fields[-3][2:]
                        value=','.join(fields).encode();raw=value+f',{zlib.crc32(value):08x}\n'.encode()
                    with patch('Application.Final.portable_live.time.time',return_value=now),patch('Application.Final.portable_live.time.monotonic',return_value=now):
                        engine.feed(raw,now)
                        if body is None:engine.status_time=now # status refreshed below per observation
                        if tick:app.tick()
                try:
                    for n in range(1,17):
                        feed(n,body=f'STATUS,{DEMO8},RX,1,8')
                        feed(n,weak=n<=11)
                        if n<16:self.assertFalse(commands)
                    self.assertEqual(len(engine.windows),1);self.assertEqual(len(commands),1);self.assertTrue(commands[0].startswith('SET,1,'))
                    self.assertEqual(len(engine.signal_history),0) # switch resets recovery evidence
                    txn=engine.switch['txn'];engine.status['config']=1
                    feed(1,1,5,txn,body=f'EVENT,SYNCED,{txn+1 if fault=="wrong_sync" else txn},1',tick=False)
                    for n in range(1,4):feed(n,1,5,txn,bad=fault=='wrong_registers',tick=False)
                    if fault=='correct':
                        self.assertEqual(engine.switch['state'],'VERIFIED_SYNTHETIC_ONLY');self.assertEqual(len(engine.switch['packets']),3)
                        self.assertEqual(len(engine.signal_history),0)
                    else:
                        self.assertEqual(engine.switch['state'],'VERIFYING');self.assertFalse(engine.switch['packets'])
                        now=engine.switch['deadline']+1
                        with patch('Application.Final.portable_live.time.time',return_value=now):app.tick()
                        self.assertTrue(app.stop_event.is_set());self.assertEqual(len(commands),1)
                    self.assertEqual({r['applied_config'] for r in engine.learner.records},{8})
                finally:engine.close()
    def test_historical_journal_replay_and_dashboard(self):
        report,state=replay(ROOT/'Runtime/DEMO8/PORTABLE_V2_DEMO8/live/sessions/20261022T181716-d57d77f27f')
        self.assertIsNone(report['error']);self.assertAlmostEqual(report['seconds_earlier'],180.002,delta=.1)
        self.assertEqual(report['hypothetical_request']['target'],1)
        self.assertEqual(report['hypothetical_request']['safety']['mode'],MODE)
        self.assertEqual(report['new_verification_events'],0);self.assertEqual(report['new_update_actions'],[8])
        self.assertEqual(len(report['mock_commands']),1)
        self.assertFalse(report['raw_serial_available'])
        page=subprocess.run(['node',str(ROOT/'Tests/Unit/portable_status_page.cjs'),str(ROOT/'Application/Final/static/portable_live.html')],input=json.dumps(state),text=True,capture_output=True,check=True,timeout=10)
        dom=json.loads(page.stdout);self.assertFalse(dom['feedback'].startswith('Dashboard error'))
        self.assertIn(MODE,dom['recovery-status']);self.assertIn('14.3',dom['recovery-status']);self.assertIn('not a verified physical switch',dom['recovery-status'])

if __name__=='__main__':unittest.main()
