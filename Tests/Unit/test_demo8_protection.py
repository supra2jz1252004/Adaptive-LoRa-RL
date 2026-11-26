"""Focused protection regressions: immutable samples, injected serial, no hardware."""
import dataclasses,json,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from Application.Final.demo8_protection import LinkSample,assess,MODE
from Application.Final.safety_supervisor import Scope,Evidence,evaluate
from Application.Final.profiles import DEMO8,FULL
from Application.Final.portable import PortableEngine
from Application.Final.portable_live import Live,arguments,sample_line
from Application.Final.portable_serial import StartupRecovery
from Tools.Diagnostics.replay_demo8_protection import replay

ROOT=Path(__file__).resolve().parents[2]

class ProtectiveTests(unittest.TestCase):
    def setUp(self):
        self.samples=tuple(LinkSample(976+i*12,1,'tx',1,i+1,-104,5.) for i in range(3))
        self.scope=Scope(domain='SYNTHETIC',operator_allowed=tuple(range(1,9)),functionally_tested=tuple(range(1,9)),firmware_profile=DEMO8)
        self.e=Evidence(1000,1000,999,1,1,1,'rx','rx','tx',True,True,True,True,True,True,1200,120,'NONE',0,4,999,1,1.,0,12.5,0.,-104.,(1.,),2217.,3000.,(),False,self.samples)
    def decision(self,**kwargs):
        return evaluate(1,'RL_EXPLORATION_PROPOSAL',dataclasses.replace(self.e,**kwargs),self.scope,2)
    def test_sustained_signal_not_single_noise_and_repeated_counter_loss(self):
        self.assertTrue(assess(self.samples,1,1000,DEMO8)['active'])
        for i in range(3):
            rows=list(self.samples);rows[i]=dataclasses.replace(rows[i],rssi=-70,snr=10.)
            self.assertFalse(assess(rows,1,1000,DEMO8)['active'])
        rows=tuple(LinkSample(964+i*12,1,'tx',1,n,-70,10.) for i,n in enumerate((1,3,5,6)))
        self.assertEqual(assess(rows,1,1000,DEMO8)['reason'],'REPEATED_COUNTER_GAPS')
        self.assertFalse(assess(rows,1,1000,FULL)['active'])
        for bad in (dataclasses.replace(self.samples[-1],counter=2),dataclasses.replace(self.samples[-1],epoch=2),dataclasses.replace(self.samples[-1],snr=float('nan'))):
            self.assertFalse(assess(self.samples[:-1]+(bad,),1,1000,DEMO8)['active'])
    def test_early_override_without_rl_confidence_exploration_or_closed_window(self):
        for pdr in (None,1.,.8):
            d=self.decision(dwell=0,pdr=pdr)
            self.assertEqual((d.decision,d.target,d.mode),('OVERRIDE',2,MODE))
            self.assertIn('RL_PROPOSAL_NOT_APPLIED',d.risk)
        normal=evaluate(2,'RL_EXPLORATION_PROPOSAL',dataclasses.replace(self.e,signal_samples=()),self.scope,1)
        self.assertIn('INSUFFICIENT_OBSERVATION_DWELL',normal.reasons)
        normal=evaluate(2,'RL_EXPLORATION_PROPOSAL',dataclasses.replace(self.e,signal_samples=(),dwell=4,exploration=True),self.scope,1)
        self.assertIn('BOUNDED_EXPLORATION_NOT_DUE_OR_AUTHORIZED',normal.reasons)
    def test_all_physical_gates_remain_and_source_is_independently_checked(self):
        for fields,reason in [({'controls':False},'READ_ONLY_NO_CONTROL_AUTHORITY'),({'armed':False},'RADIO_NOT_CONNECTED_AND_ARMED'),
                ({'timestamp':940},'NO_FRESH_PACKET'),({'status_timestamp':980},'STALE_RX_STATUS'),({'phy_ok':False},'PHY_TRANSITION_OR_CONTINUITY_INVALID'),
                ({'stable':False},'PHY_TRANSITION_OR_CONTINUITY_INVALID'),({'continuity_ok':False},'PHY_TRANSITION_OR_CONTINUITY_INVALID'),
                ({'status_boot':'other'},'BOOT_ID_MISMATCH'),({'status_config':2},'SOURCE_CONFIG_NOT_CONFIRMED'),
                ({'switch_state':'VERIFYING'},'SWITCH_PENDING_OR_FAILED'),({'switch_state':'FAILED_SWITCH_TIMEOUT'},'SWITCH_PENDING_OR_FAILED'),
                ({'switches':4},'SWITCH_LIMIT_REACHED'),({'lease_remaining':100},'LEASE_TOO_SHORT'),({'since_switch':89},'SWITCH_DWELL_TIME'),
                ({'session_elapsed':59},'AIRTIME_ACCUMULATION_WAIT'),({'control_airtime_ms':3001},'CONTROL_OVERHEAD_BUDGET'),
                ({'tx_boot':'different'},'PROTECTIVE_SOURCE_EVIDENCE_MISMATCH')]:
            with self.subTest(fields=fields):
                d=self.decision(**fields);self.assertEqual(d.decision,'HOLD');self.assertIn(reason,d.reasons)
        self.assertEqual(self.decision(pdr=.4).decision,'HOLD')
    def test_target_choice_uses_margin_and_never_reduces_robustness(self):
        weak=tuple(dataclasses.replace(r,snr=-6.) for r in self.samples)
        d=self.decision(signal_samples=weak,snr_margin=1.5,rssi=-110.)
        self.assertEqual(d.target,4) # SF8/6 gives headroom; no blind SF10 jump.
        scope=dataclasses.replace(self.scope,functionally_tested=(1,3))
        self.assertEqual(evaluate(1,'RL_EXPLORATION_PROPOSAL',self.e,scope,3).target,3)
        scope=dataclasses.replace(self.scope,functionally_tested=(1,))
        d=evaluate(1,'RL_EXPLORATION_PROPOSAL',self.e,scope,1)
        self.assertEqual(d.decision,'HOLD');self.assertIn('TARGET_2_BLOCKED:TARGET_NOT_FUNCTIONALLY_VERIFIED',d.reasons)
        d=self.decision(lease_remaining=160)
        self.assertIn('TARGET_2_BLOCKED:LEASE_TOO_SHORT_FOR_TARGET_PHY',d.reasons)
    def test_blocked_normal_rule_target_has_explicit_reason(self):
        d=self.decision(signal_samples=())
        self.assertIn('RULE_TARGET_2_BLOCKED:INSUFFICIENT_OBSERVATION_DWELL',d.reasons)
    def test_per_packet_executor_and_failed_switch_never_retry_or_train_target(self):
        with tempfile.TemporaryDirectory() as folder:
            args=arguments(['--sample','--firmware-profile',DEMO8,'--output',folder,'--seconds','3300','--max-switches','4'])
            args.auto=True;app=Live(args,serial_factory=lambda **kw:self.fail('Unexpected transport open'));app.controls=True;app.scope=self.scope;app.base_functional=self.scope.functionally_tested
            app.engine=PortableEngine(Path(folder),'test',sample=True,profile=DEMO8)
            app.phase='CONNECTED';app.started=100;app.startup_verified_at=100;app.startup=StartupRecovery(DEMO8,100);app.startup.verified=True;app.armed_sent=True
            commands=[]
            class Port:
                def write(self,data):commands.append(data.decode().strip());return len(data)
            app.serial=Port();seq=0
            def feed(n,weak=False):
                nonlocal seq
                now=1000+n*12
                with patch('serial.Serial',side_effect=AssertionError('No COM access')),patch('Application.Final.portable_live.time.time',return_value=now),patch('Application.Final.portable_live.time.monotonic',return_value=now):
                    seq+=1;app.engine.feed(sample_line(seq,n,body=f'STATUS,{DEMO8},RX,1,1',profile=DEMO8),now)
                    seq+=1;raw=sample_line(seq,n,profile=DEMO8)
                    if weak:
                        import zlib
                        fields=raw.decode().strip().split(',')[:-1];fields[-2:]=['-104','20'];body=','.join(fields).encode();raw=body+f',{zlib.crc32(body):08x}\n'.encode()
                    app.engine.feed(raw,now);app.tick()
            try:
                for n in range(1,12):feed(n)
                self.assertEqual(len(app.engine.windows),1)
                feed(12,True);feed(13,True);self.assertEqual(commands,[])
                feed(14,True)
                self.assertEqual(len(app.engine.windows),1);self.assertEqual(len(commands),1);self.assertTrue(commands[0].startswith('SET,2,'))
                self.assertEqual(app.engine.switch['state'],'VERIFYING')
                txn=app.engine.switch['txn'];seq+=1
                app.engine.feed(sample_line(seq,14,body=f'EVENT,SWITCH_TIMEOUT,{txn},1',profile=DEMO8),1170)
                feed(15,True)
                self.assertTrue(app.stop_event.is_set());self.assertEqual(len(commands),1)
                self.assertEqual({r['applied_config'] for r in app.engine.learner.records},{1})
            finally:app.engine.close()
    def test_failed_field_session_real_wire_replay_stops_at_hypothetical_set(self):
        session=ROOT/'Runtime/DEMO8/PORTABLE_V2_DEMO8/live/sessions/20261022T165115-9c7b36570f'
        report,state=replay(session)
        self.assertIsNone(report['error']);self.assertGreater(report['seconds_earlier'],180)
        request=report['hypothetical_request'];self.assertEqual(request['decision_path'],MODE);self.assertEqual(request['target'],2)
        self.assertEqual(report['functional_ids_available'],list(range(1,9)))
        self.assertEqual(report['verification_events'],0);self.assertEqual(report['replay_actions_trained'],[1])
        self.assertGreater(report['later_recorded_data_packets'],0)
        page=subprocess.run(['node',str(ROOT/'Tests/Unit/portable_status_page.cjs'),str(ROOT/'Application/Final/static/portable_live.html')],input=json.dumps(state),text=True,capture_output=True,check=True,timeout=10)
        dom=json.loads(page.stdout);self.assertFalse(dom['feedback'].startswith('Dashboard error'))
        self.assertIn('Protective link adaptation',dom['protective-status']);self.assertIn('24.0 s',dom['protective-status'])

if __name__=='__main__':unittest.main()
