"""Focused DEMO8 pre-ARM integration tests; injected serial, temporary SAMPLE data."""
import tempfile
import unittest
import json
import subprocess
from pathlib import Path
from unittest.mock import patch

from Application.Final.portable import PortableEngine
from Application.Final.portable_live import Live, arguments
from Application.Final.profiles import DEMO8
from Application.Final.safety_supervisor import Scope
from Application.Final.commissioning import CommissioningRun
from Tests.Unit.test_demo8 import DemoRadio
from Tests.Unit.test_portable_autonomous import Clock


class StartupRadio(DemoRadio):
    """Existing switching mock plus noise and independently activated portable TX."""
    def __init__(self, clock, fault=None):
        super().__init__(clock, fault)
        self.noise_bytes=0
        self.prearm_packets=0

    @property
    def in_waiting(self):
        if self.clock.elapsed<40 or self.fault=='no_status':return 512
        # Model TX local activation separately from RX ARM. A disarmed RX really
        # receives DATA; this is the evidence needed before any host RF command.
        if not self.buffer and not self.armed and self.fault!='no_data':
            self.clock.elapsed+=6
            self.emit(f'STATUS,{DEMO8},RX,{int(self.fault=="already_armed")},1')
            self.count+=1
            self.prearm_packets+=1
            if self.fault=='bad_prearm_registers':
                self.txn=1
                old=self.fault;self.fault='bad_registers';self.emit();self.fault=old
                self.txn=0
            else:self.emit()
        return super().in_waiting

    def read(self,n):
        if self.clock.elapsed<40 or self.fault=='no_status':
            self.clock.elapsed+=.2;self.noise_bytes+=n
            return b'\r\n'*(n//2)+b'\n'*(n%2)
        return super().read(n)

    def write(self,data):
        assert self.app.startup.verified, 'Write during startup noise'
        if data.startswith(b'ARM,'):
            assert self.prearm_packets and self.app.prearm_reason() is None
        if data.startswith(b'SET,'):
            assert self.clock.monotonic()-self.app.startup_verified_at>=60
        return super().write(data)


class Demo8PreflightTests(unittest.TestCase):
    def run_worker(self, mode='commission', fault=None):
        with tempfile.TemporaryDirectory(prefix='demo8-preflight-SAMPLE-') as folder:
            root=Path(folder);clock=Clock();radio=StartupRadio(clock,fault)
            args=arguments(['--sample','--firmware-profile',DEMO8,'--rx','MOCK_DEMO8',
                '--seconds','1800' if mode=='commission' else '3300','--allowed','auto' if mode=='adaptive' else '1,3',
                '--max-switches','4' if mode=='adaptive' else '1','--output',folder])
            args.auto=args.explore=mode in ('field','adaptive');args.adaptive=mode=='adaptive'
            if mode=='adaptive':radio.weak_link=False
            app=Live(args,serial_factory=radio.factory)
            app.engine=PortableEngine(root,'preflight_sample',sample=True,profile=DEMO8)
            app.engine.learner.phy_transfer=True
            app.controls=True
            app.scope=Scope(domain='SYNTHETIC',operator_allowed=args.allowed,
                functionally_tested=(1,3) if mode=='field' else (),firmware_profile=DEMO8)
            app.base_functional=app.scope.functionally_tested
            if mode=='commission':app.commission=CommissioningRun(app.ledger,(1,3))
            radio.app=app;app.started=clock.monotonic()
            with (patch('serial.Serial',side_effect=AssertionError('No COM access')),
                patch.object(Scope,'valid',side_effect=AssertionError('No DEMO8 qualification checks')),
                patch('Application.Final.portable_live.load_scope',side_effect=AssertionError('No DEMO8 qualification files')),
                patch('Application.Final.portable_live.time.time',clock.time),
                patch('Application.Final.portable_live.time.monotonic',clock.monotonic),
                patch.object(app.stop_event,'wait',return_value=False)):
                app.run()
                state=app.snapshot()
                if mode=='adaptive':
                    reloaded=Live(args,serial_factory=lambda **kw:self.fail('No physical transport'))
                    self.assertEqual(set(reloaded.selectable()),set(state['operating']['commissioning_passed']))
                    saved=PortableEngine(root,'preflight_reload',sample=True,profile=DEMO8)
                    try:self.assertEqual(list(saved.learner.records),list(app.engine.learner.records))
                    finally:saved.close()
            self.assertEqual((radio.opens,radio.closes),(1,1))
            self.assertGreater(radio.noise_bytes,65536)
            self.assertFalse(list(root.rglob('live')))
            return app,radio,state

    def test_commission_recovers_before_arm_then_verifies_1_to_3_and_learns(self):
        app,radio,state=self.run_worker()
        self.assertIsNone(app.error)
        self.assertEqual([d['target'] for d in radio.decisions],[3])
        self.assertEqual(tuple(state['operating']['commissioning_passed']),(1,3))
        requests=[e for e in app.engine.events if e['event']=='APPLIED_REQUEST']
        self.assertFalse(requests[0]['automatic'])
        self.assertEqual(requests[0]['safety']['mode'],'COMMISSIONING_TRIAL')
        self.assertEqual(state['switch']['state'],'VERIFIED_SYNTHETIC_ONLY')
        self.assertGreater(state['switch']['post_verification_packets'],0)
        self.assertIn(3,{r['applied_config'] for r in app.engine.learner.records})
        self.assertEqual(sum(c.startswith('ARM,') for c in radio.commands),1)

    def test_field_recovers_and_existing_rl_executes_without_target_selection(self):
        app,radio,state=self.run_worker('field')
        self.assertIsNone(app.error)
        self.assertEqual(len(radio.decisions),1)
        requests=[e for e in app.engine.events if e['event']=='APPLIED_REQUEST']
        self.assertTrue(requests[0]['automatic'])
        self.assertEqual(requests[0]['target'],3)
        self.assertEqual(state['switch']['state'],'VERIFIED_SYNTHETIC_ONLY')
        self.assertIn(3,{r['applied_config'] for r in app.engine.learner.records})

    def test_startup_and_prearm_failures_never_write(self):
        for fault in ('no_status','no_data','bad_prearm_registers','already_armed'):
            with self.subTest(fault=fault):
                app,radio,state=self.run_worker(fault=fault)
                self.assertTrue(app.error)
                self.assertEqual(radio.commands,[])
                self.assertEqual(state['serial_writes'],0)
                self.assertEqual(state['set_commands_sent'],0)
                self.assertFalse(state['operating']['commissioning_passed'])

    def test_data_before_status_respects_startup_then_enforces_armed_timeouts(self):
        class EarlyDataRadio(DemoRadio):
            def __init__(self,clock,expiry):
                super().__init__(clock)
                self.expiry=expiry;self.prearm=[];self.arm_times=[]

            @property
            def in_waiting(self):
                if not self.buffer:
                    self.clock.elapsed+=1
                    at=self.clock.elapsed
                    if at in (23,58,60,64):
                        self.prearm.append((at,self.app.writes,self.app.stop_event.is_set()))
                    # First CRC-valid DATA arrives before any STATUS. At 59s
                    # STATUS arrives, but the 10s DATA is now stale (>48s).
                    if at==10 or (self.expiry!='no_status' and at==65) or (self.expiry=='status' and at==78):
                        self.count+=1;self.emit()
                    if self.expiry!='no_status' and (at in (59,66) or (self.expiry=='data' and at>66 and at%5==0)):
                        self.emit(f'STATUS,{DEMO8},RX,{int(self.armed)},1')
                return min(97,len(self.buffer))

            def write(self,data):
                if data.startswith(b'ARM,'):
                    assert self.app.startup.verified
                    assert self.app.prearm_reason() is None
                    self.arm_times.append(self.clock.elapsed)
                return super().write(data)

        for expiry in ('no_status','status','data'):
            with self.subTest(expiry=expiry), tempfile.TemporaryDirectory(prefix='demo8-startup-SAMPLE-') as folder:
                clock=Clock();radio=EarlyDataRadio(clock,expiry)
                args=arguments(['--sample','--firmware-profile',DEMO8,'--rx','MOCK_DEMO8',
                    '--seconds','180','--output',folder])
                app=Live(args,serial_factory=radio.factory)
                app.engine=PortableEngine(Path(folder),'startup_sample',sample=True,profile=DEMO8)
                app.controls=True;app.started=clock.monotonic();radio.app=app
                with (patch('serial.Serial',side_effect=AssertionError('No COM access')),
                    patch('Application.Final.portable_live.time.time',clock.time),
                    patch('Application.Final.portable_live.time.monotonic',clock.monotonic),
                    patch.object(app.stop_event,'wait',return_value=False)):
                    app.run()
                self.assertEqual((radio.opens,radio.closes),(1,1))
                self.assertIn((58,0,False),radio.prearm)
                self.assertEqual(app.engine.switches,0)
                self.assertEqual(len(app.engine.learner.records),0)
                if expiry=='no_status':
                    self.assertEqual(clock.elapsed,60)
                    self.assertIn('No matching RX firmware STATUS within 60 seconds',app.error)
                    self.assertEqual(radio.commands,[])
                else:
                    self.assertIn((64,0,False),radio.prearm)
                    self.assertEqual(radio.arm_times,[65])
                    self.assertEqual(radio.commands,['ARM,P2,180','DISARM'])
                    self.assertEqual(clock.elapsed,79 if expiry=='status' else 150)
                    self.assertEqual(app.error,'Packet link or RX status expired; stopping control')

    def test_launcher_defaults_to_eight_action_adaptive_without_documents(self):
        with tempfile.TemporaryDirectory() as folder:
            for mode in ('--commission','--field','--demo8-launcher'):
                with patch('Application.Final.portable_live.load_scope',side_effect=AssertionError('No qualification files')):
                    args=arguments(['--firmware-profile',DEMO8,mode,'--seconds','3300','--output',folder])
                    app=Live(args,serial_factory=lambda **kw:self.fail('No port may open'))
                self.assertTrue(args.startup_recovery)
                if mode!='--commission':
                    self.assertTrue(args.adaptive)
                    self.assertTrue(args.auto)
                    self.assertTrue(args.explore)
                self.assertEqual(args.allowed,tuple(range(1,9)))
                self.assertEqual(app.scope.qualified,())
                self.assertFalse(app.scope.rf_verified)
                self.assertEqual(app.scope.expires,0)
                self.assertEqual(app.scope.equipment_reference,'')
                self.assertEqual(app.start_count,0)
                self.assertEqual(app.scope.functionally_tested,())
            read=arguments(['--firmware-profile',DEMO8,'--demo8-launcher','--read-only'])
            self.assertFalse(read.controls_approved)

    def test_integrated_commissioning_then_rl_no_manual_target_and_no_paperwork(self):
        app,radio,state=self.run_worker('adaptive')
        self.assertIsNone(app.error)
        requests=[e for e in app.engine.events if e['event']=='APPLIED_REQUEST']
        commissioning=[e for e in requests if not e['automatic']]
        automatic=[e for e in requests if e['automatic']]
        self.assertTrue(commissioning)
        self.assertTrue(automatic)
        self.assertEqual(commissioning[0]['safety']['mode'],'COMMISSIONING_TRIAL')
        self.assertTrue(all(e['safety']['mode']!='COMMISSIONING_TRIAL' for e in automatic))
        # Regression for the live 7-update rejection: three baseline windows
        # cannot count toward exploration dwell after commissioning config #2.
        closed=dwell=0
        deferred=[]
        automatic_windows=[]
        for event in app.engine.events:
            if event['event']=='CENSORED':dwell=0
            elif event['event']=='LEARNING_UPDATE':closed+=1;dwell+=1
            elif event['event']=='SAFETY_DECISION':
                decision=event['decision']
                if 'BOUNDED_EXPLORATION_NOT_DUE_OR_AUTHORIZED' in decision['reasons']:
                    deferred.append((closed,dwell,decision['proposal']))
            elif event['event']=='APPLIED_REQUEST' and event['automatic']:
                automatic_windows.append((closed,dwell,event['target']))
        self.assertIn((7,4,1),deferred)
        self.assertIn((8,5,1),deferred)
        self.assertEqual(automatic_windows[0],(9,6,1))
        self.assertEqual([e['target'] for e in requests[:2]],[2,1])
        self.assertLessEqual(len(requests),4)
        receipts=[e for e in app.engine.events if e['event']=='SWITCH_VERIFIED']
        self.assertEqual(len(receipts),len(requests))
        self.assertEqual(len(state['hybrid']['rl']['ranking']),8)
        self.assertGreaterEqual(len(state['operating']['commissioning_passed']),2)
        self.assertEqual(set(state['operating']['selectable']),set(state['operating']['commissioning_passed']))
        self.assertTrue(all(e['evidence']['state']=='VERIFIED_SYNTHETIC_ONLY' for e in receipts))
        for request,receipt in zip(requests,receipts):
            between=app.engine.events[app.engine.events.index(request):app.engine.events.index(receipt)+1]
            self.assertFalse(any(e['event']=='LEARNING_UPDATE' for e in between))
        last=automatic[-1]
        self.assertTrue(any(r['applied_config']==last['target'] and r['timestamp']>last['timestamp'] for r in app.engine.learner.records))
        root=Path(__file__).resolve().parents[2]
        page=subprocess.run(['node',str(root/'Tests/Unit/portable_status_page.cjs'),str(root/'Application/Final/static/portable_live.html')],
            input=json.dumps(state),text=True,capture_output=True,check=True,timeout=10)
        rendered=json.loads(page.stdout)
        self.assertFalse(rendered['feedback'].startswith('Dashboard error'))
        self.assertEqual(rendered['scope-column'],'Firmware support')
        self.assertEqual(rendered['scope-label'],'Verified for selection')
        print('\nDEMO8 INTEGRATED SYNTHETIC PROOF '+json.dumps(dict(path=[1]+[e['target'] for e in requests],
            request_types=['RL' if e['automatic'] else 'COMMISSIONING' for e in requests],
            verified_mock_switches=len(receipts),persisted_updates=len(app.engine.learner.records),
            functional_ids=state['operating']['commissioning_passed'],catalog_count=8,physical_operations=0)))


if __name__=='__main__':unittest.main(verbosity=2)
