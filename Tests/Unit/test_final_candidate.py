"""Candidate-only activation and evidence boundaries; all ports are mocks."""
import tempfile
import time
import unittest
from unittest.mock import patch
from Application.Final.candidate_serial import CandidateSerialReader, PROFILE
from Application.Final.legacy_live import LiveApplication, main
from Application.Final.legacy_switch import SupervisedSwitch
from Tests.Unit.test_final_legacy_live import FakePort


class CandidateTransportTests(unittest.TestCase):
    def setUp(self):
        self.now=100.;self.ports=[]
        def factory(**kw):
            p=FakePort(**kw);self.ports.append(p);return p
        self.r=CandidateSerialReader('COM47','COM48',120, approved=True,candidate_approved=True,
              rf_basis='UNIT TEST ONLY',recovery_ready=True,factory=factory,clock=lambda:self.now)
    def tearDown(self):
        for p in self.ports:p.partial_write=False
        self.r.close()
    def line(self,side,state='DISARMED'):
        return f'RF_PROFILE,{PROFILE},{side},433920000,125,10,10,12000,64,{state}\n'.encode()
    def profile(self,side,config=1):
        self.r.observe_candidate(side,self.line(side))
        prefix='TX_CONFIG_STATUS' if side=='TX' else 'CONFIG_STATUS'
        self.r.observe_candidate(side,f'{prefix},{config},{7 if config==1 else 9},125,5,10\n'.encode())
    def query(self):
        self.r.open();self.now+=2;self.r.service_candidate()
    def arm(self):
        self.query()
        for side in ('RX','TX'):self.profile(side)
        self.r.service_candidate()
        self.r.observe_candidate('RX',f'RF_ARMED,{PROFILE},RX\n'.encode())
        self.r.service_candidate()
        self.r.observe_candidate('TX',f'RF_ARMED,{PROFILE},TX\n'.encode())
    def test_missing_activation_permission_prevents_open(self):
        with self.assertRaises(PermissionError):CandidateSerialReader('COM47','COM48',120,approved=True)
        self.assertEqual(self.ports,[])
    def test_unverified_profiles_never_arm(self):
        self.query();self.now+=10
        with self.assertRaises(TimeoutError):self.r.service_candidate()
        self.assertEqual([p.writes for p in self.ports],[[b'STATUS\n'],[b'STATUS\n']])
    def test_swapped_role_or_changed_profile_rejected(self):
        self.query()
        with self.assertRaises(ValueError):self.r.observe_candidate('RX',self.line('TX'))
        with self.assertRaises(ValueError):self.r.observe_candidate('RX',self.line('RX').replace(b'10,10',b'10,17'))
    def test_already_armed_profile_rejected(self):
        self.query()
        with self.assertRaises(PermissionError):self.r.observe_candidate('RX',self.line('RX','ARMED'))
    def test_one_rx_then_tx_arm_with_expiring_lease_and_disarm(self):
        self.arm()
        self.assertEqual(self.ports[0].writes,[b'STATUS\n',b'ARM,RF433920_V1,116\n'])
        self.assertEqual(self.ports[1].writes,[b'STATUS\n',b'ARM,RF433920_V1,116\n'])
        self.r.service_candidate();self.r.close();self.r.close()
        self.assertEqual(self.r.serial_writes,6)
        self.assertEqual([p.writes[-1] for p in self.ports],[b'DISARM\n',b'DISARM\n'])
        self.assertEqual(self.r.opens,{'RX':1,'TX':1})
    def test_tx_never_armed_without_rx_ack(self):
        self.query()
        for side in ('RX','TX'):self.profile(side)
        self.r.service_candidate();self.r.service_candidate()
        self.assertEqual(self.r.arm_attempts,{'RX'})
    def test_partial_arm_never_retried_shutdown_once(self):
        self.query()
        for side in ('RX','TX'):self.profile(side)
        self.ports[0].partial_write=True
        with self.assertRaises(ConnectionError):self.r.service_candidate()
        self.ports[0].partial_write=False;self.r.close()
        self.assertEqual(sum(p.startswith(b'ARM,') for p in self.ports[0].writes),1)
        self.assertEqual(self.ports[1].writes,[b'STATUS\n'])
    def test_reboot_and_firmware_fault_stop_run(self):
        self.arm()
        with self.assertRaises(ConnectionError):self.r.observe_candidate('TX',self.line('TX'))
        with self.assertRaises(ConnectionError):self.r.observe_candidate('RX',b'CONFIG_ERROR,NO_READY_NO_RETRY\n')
    def test_deadline_reserves_shutdown_time(self):
        self.arm();self.now=self.r.deadline-3
        self.assertEqual(self.r.read_available(),([],False))
        self.assertEqual(self.r.disarm_attempts,{'RX','TX'})
    def test_missing_rf_basis_stops_before_inventory(self):
        with patch('Application.Final.legacy_live.port_inventory') as inventory:
            with self.assertRaises(SystemExit):main(['--live','--candidate-profile'])
            inventory.assert_not_called()
    def test_mismatched_confirmed_configurations_prevent_arm(self):
        self.query();self.profile('RX',1);self.profile('TX',25)
        with self.assertRaises(PermissionError):self.r.service_candidate()
        self.assertFalse(self.r.arm_attempts)
    def test_new_session_can_resume_confirmed_25_for_learner_return(self):
        self.query();self.profile('RX',25);self.profile('TX',25);self.r.service_candidate()
        self.assertEqual(self.r.arm_attempts,{'RX'})
    def test_actual_worker_queries_arms_then_stops_with_only_six_writes(self):
        self.r.clock=time.monotonic
        def factory(**kw):
            side='RX' if not self.ports else 'TX'
            p=FakePort(**kw);original=p.write
            def write(data):
                count=original(data)
                status=(('TX_CONFIG_STATUS' if side=='TX' else 'CONFIG_STATUS')+',1,7,125,5,10\n').encode()
                if data==b'STATUS\n':p.data.extend(self.line(side)+status)
                elif data.startswith(b'ARM,'):p.data.extend(f'RF_ARMED,{PROFILE},{side}\n'.encode()+self.line(side,'ARMED')+status)
                return count
            p.write=write;self.ports.append(p);return p
        self.r.factory=factory
        with tempfile.TemporaryDirectory() as folder:
            app=LiveApplication(folder,candidate=True,reader=self.r)
            try:
                app.start();until=time.monotonic()+5
                while self.r.arm_acks!={'RX','TX'} and time.monotonic()<until and not app.done.is_set():time.sleep(.01)
                self.assertIsNone(app.error)
                self.assertEqual(self.r.arm_acks,{'RX','TX'})
                app.stop();app.thread.join(3)
                self.assertTrue(app.done.is_set());self.assertIsNone(app.error)
                self.assertEqual(app.snapshot()['serial_writes'],6)
                self.assertEqual(app.snapshot()['session_updates'],0)
            finally:app.close()
    def test_candidate_deadline_covers_wait_and_three_target_packets(self):
        sw=SupervisedSwitch(25,sample=True,candidate=True,data_period_seconds=12)
        self.assertEqual(sw.verify_seconds,58)
        self.assertFalse(sw.snapshot()['firmware_rf_retries_not_host_bounded'])
    def test_separate_candidate_store_preserves_original_results(self):
        with tempfile.TemporaryDirectory() as temp:
            app=LiveApplication(temp,reader=self.r,candidate=True)
            try:
                self.assertIn('candidate-rf433920-v1',str(app.bridge.store.path))
                self.assertEqual(app.snapshot()['candidate_profile'],PROFILE)
                self.assertEqual(app.snapshot()['session_updates'],0)
                self.assertEqual(self.ports,[])
            finally:app.close()
