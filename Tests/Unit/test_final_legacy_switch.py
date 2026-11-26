"""Software-only supervised switching, censored transitions and authority regressions."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from Application.Final.legacy_live import LiveApplication, main
from Application.Final.legacy_switch import SupervisedSwitch, SwitchFailure
from Application.Final.legacy_serial import SerialPairReader
from Tests.Unit.test_final_legacy_live import FakePort


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.sw = SupervisedSwitch(25, sample=True)
        self.app = LiveApplication(self.temp.name, sample=True, seconds=300, supervised=self.sw, scenario='indoor')
        self.now = self.app.epoch
        self.app.utc = lambda: self.now
        self.app.bridge.wall = self.app.utc
        self.app.session.wall = self.app.utc
        self.packet = 100
        self.line('RX', 'CONFIG_STATUS,1,7,125,5,10')

    def tearDown(self):
        self.app.close()
        self.temp.cleanup()

    def line(self, side, text):
        self.now += .01
        self.app.ingest(side, (text+'\n').encode(), self.app.monotonic_epoch+self.now-self.app.epoch)

    def pairs(self, count, config=1, seal=True):
        sf = 7 if config == 1 else 9
        for _ in range(count):
            self.packet += 1
            self.line('TX', f'Sending Packet: {self.packet}\nSF: {sf}\nBandwidth: 125 kHz\nCoding Rate: 4/5\nTX Power: 10 dBm\nPacket sent successfully.')
            self.line('RX', f'DATA,{self.packet},{sf},125,5,10,0,NA,NA,0,-58,9.25')
            if seal:
                self.app.seal_ready()

    def begin(self):
        self.pairs(31)
        self.app.request_switch()
        self.app._switch_tick()
        self.assertEqual(self.sw.state, 'VERIFYING')

    def handshake(self):
        self.line('RX', 'CONFIG_QUEUED,25,9,125,5,10\nCONFIG_SENT,1')
        self.line('TX', 'Configuration request received: CFG,1,9,125,5,10\n*** NEW DATA CONFIG APPLIED ***\nSF=9 BW=125 CR=4/5 P=10 dBm')
        self.line('RX', 'CONFIG_SYNCED,25,9,125,5,10')
        self.app._switch_tick()

    def test_specific_authority_and_rf_basis_required(self):
        for options in ({}, {'approved':True}, {'approved':True,'rf_basis':'project permission'},
                        {'approved':True,'recovery_ready':True}):
            with self.assertRaises(PermissionError):
                SupervisedSwitch(25, **options)
        for target in (0, 2, 72, True):
            with self.assertRaises(ValueError):
                SupervisedSwitch(target, sample=True)

    def test_no_status_no_dwell_no_fresh_pairs_means_no_set(self):
        with self.assertRaises(PermissionError):
            self.app.request_switch()
        self.pairs(31)
        self.app.session.rx_config_events.clear()
        with self.assertRaises(PermissionError):
            self.app.request_switch()
        self.line('RX', 'CONFIG_STATUS,1,7,125,5,10')
        self.now += 20
        with self.assertRaises(PermissionError):
            self.app.request_switch()
        self.assertIsNone(self.sw.sent_at)

    def test_complete_switch_censors_transition_then_updates_target_learner(self):
        self.begin()
        self.handshake()
        self.assertIsNotNone(self.sw.status_requested_at)
        self.line('RX', 'CONFIG_STATUS,25,9,125,5,10')
        self.pairs(3, 25)
        self.assertEqual(len(self.app.bridge.learner.records), 3)
        self.app._switch_tick()
        self.assertEqual(self.sw.state, 'VERIFIED')
        self.assertEqual(len(self.sw.matches), 3)
        self.pairs(11, 25)
        self.assertEqual([r['applied_config'] for r in self.app.bridge.learner.records], [1, 1, 1, 25])
        self.assertEqual(self.app.bridge.learner.records[-1]['context'], 'indoor|START')
        retained = [o for o in self.app.outcomes if not o['valid']]
        self.assertEqual([o['attempts'] for o in retained], [1, 3])
        self.assertEqual(self.app.snapshot()['serial_writes'], 0)
        with self.assertRaises(PermissionError):
            self.app.request_switch()

    def test_sync_alone_or_three_payloads_without_status_cannot_verify(self):
        self.begin()
        self.handshake()
        self.pairs(3, 25)
        self.app._switch_tick()
        self.assertEqual(self.sw.state, 'VERIFYING')
        self.assertEqual(len(self.app.bridge.learner.records), 3)
        self.now = self.sw.deadline
        with self.assertRaisesRegex(SwitchFailure, '20-second'):
            self.app._switch_tick()

    def test_no_queue_times_out_at_three_seconds(self):
        self.begin()
        self.now = self.sw.sent_at+3
        with self.assertRaisesRegex(SwitchFailure, '3 seconds'):
            self.app._switch_tick()
        self.assertEqual(self.sw.state, 'RECOVERY_REQUIRED')

    def test_firmware_retry_or_unconfirmed_switch_demands_manual_recovery(self):
        self.begin()
        with self.assertRaisesRegex(SwitchFailure, 'REMOVE RX POWER'):
            self.line('RX', 'CONFIG_RETRY_NO_READY,1')
        self.assertFalse(any(r['applied_config']==25 for r in self.app.bridge.learner.records))

    def test_transaction_mismatch_is_not_sync_success(self):
        self.begin()
        self.line('RX', 'CONFIG_QUEUED,25,9,125,5,10\nCONFIG_SENT,1')
        with self.assertRaisesRegex(SwitchFailure, 'transaction IDs disagree'):
            self.line('TX', 'Configuration request received: CFG,2,9,125,5,10')

    def test_repeat_rf_transaction_is_detected(self):
        self.begin()
        self.line('RX', 'CONFIG_QUEUED,25,9,125,5,10\nCONFIG_SENT,1')
        with self.assertRaisesRegex(SwitchFailure, 'Repeated'):
            self.line('RX', 'CONFIG_SENT,1')

    def test_wrong_post_status_is_failure(self):
        self.begin()
        self.handshake()
        with self.assertRaisesRegex(SwitchFailure, 'STATUS disagrees'):
            self.line('RX', 'CONFIG_STATUS,1,7,125,5,10')

    def test_duplicate_target_data_cannot_count_as_three_distinct_pairs(self):
        self.begin()
        self.handshake()
        self.line('RX', 'CONFIG_STATUS,25,9,125,5,10')
        self.pairs(3,25)
        self.line('RX', f'DATA,{self.packet},9,125,5,10,0,NA,NA,0,-58,9.25')
        self.app._switch_tick()
        self.assertEqual(len(self.sw.matches), 2)
        self.assertEqual(self.sw.state, 'VERIFYING')

    def test_request_is_rechecked_by_collector_and_not_retried(self):
        self.pairs(31)
        self.app.request_switch()
        self.now += 20
        self.app._switch_tick()
        self.assertIsNone(self.sw.sent_at)
        self.assertFalse(self.sw.requested)

    def test_stop_cancels_queued_unsent_command(self):
        self.pairs(31)
        self.app.request_switch()
        self.app.stop()
        self.app._switch_tick()
        self.assertIsNone(self.sw.sent_at)
        self.assertFalse(self.sw.requested)
        self.assertFalse(self.app.switch_readiness()[0])

    def test_requested_switch_does_not_relax_model_requirements(self):
        self.pairs(31)
        before = self.app.snapshot()['parameters']
        self.sw.policy = 'learner'
        with self.assertRaises(PermissionError):
            self.app.request_switch()
        self.assertEqual(self.app.snapshot()['parameters'], before)
        self.assertEqual(before['min_sessions'], 2)
        self.assertEqual(before['min_attempts'], 50)

    def test_learner_policy_accepts_only_its_supported_lower_cost_target(self):
        # Build explicit synthetic evidence using the UNCHANGED learner and gates.
        self.pairs(31)
        template = self.app.bridge.learner.records[-1]
        for config in (25, 1):
            for n in range(6):
                self.app.bridge.learner.update(dict(template, experience_id=f'fixture-{config}-{n}',
                    session_id=f'synthetic-{n%2}', context='indoor|P3B0', applied_config=config,
                    timestamp=self.now, received=10))
        self.app.bridge.observed_configs.add(25)
        self.line('RX','CONFIG_STATUS,25,9,125,5,10')
        self.pairs(41,25)
        self.sw = SupervisedSwitch(1, sample=True, policy='learner')
        self.app.supervised = self.sw
        choice = self.app.bridge.recommendation(25,'indoor')
        self.assertEqual(choice['selected'],1)
        self.assertTrue(next(c for c in choice['candidates'] if c['config']==1)['eligible'])
        self.assertTrue(self.sw.ready(self.app.session,self.now,250)[0])


class TransportSwitchTests(unittest.TestCase):
    def test_slow_approved_profile_has_explicit_watchdog_without_radio_write(self):
        sw = SupervisedSwitch(25, sample=True, data_period_seconds=12)
        self.assertEqual(sw.verify_seconds,46)
        self.assertEqual(sw.required_remaining,778)
        self.assertIsNone(sw.sent_at)
        self.assertEqual(sw.snapshot()['expected_data_period_seconds'],12)

    def reader(self, **kwargs):
        ports=[]
        def factory(**options):
            port=FakePort(**options);ports.append(port);return port
        reader=SerialPairReader('COM47','COM48',300,approved=True,factory=factory,**kwargs)
        return reader,ports

    def test_default_observer_cannot_send_set(self):
        reader,ports=self.reader()
        reader.open()
        with self.assertRaises(PermissionError):reader.set_config_once(25)
        self.assertEqual([p.writes for p in ports],[[],[]])
        reader.close()

    def test_one_exact_set_and_one_post_status_rx_only(self):
        reader,ports=self.reader(switch_target=25,switch_approved=True,rf_basis='TEST FIXTURE ONLY',recovery_ready=True)
        reader.open()
        with self.assertRaises(PermissionError):reader.set_config_once(1)
        with self.assertRaises(PermissionError):reader.verify_switch_status_once()
        reader.set_config_once(25)
        with self.assertRaises(PermissionError):reader.set_config_once(25)
        reader.verify_switch_status_once()
        with self.assertRaises(PermissionError):reader.verify_switch_status_once()
        self.assertEqual(ports[0].writes,[b'SET,25\n',b'STATUS\n'])
        self.assertEqual(ports[1].writes,[])
        reader.close()

    def test_partial_set_consumes_authority_and_closes_both(self):
        reader,ports=self.reader(switch_target=25,switch_approved=True,rf_basis='TEST FIXTURE ONLY',recovery_ready=True)
        reader.open();ports[0].partial_write=True
        with self.assertRaises(ConnectionError):reader.set_config_once(25)
        with self.assertRaises(PermissionError):reader.set_config_once(25)
        self.assertTrue(all(not p.is_open for p in ports))
        self.assertEqual(reader.serial_writes,1)

    def test_missing_rf_basis_cli_stops_before_discovery(self):
        with patch('Application.Final.legacy_live.port_inventory',side_effect=AssertionError('no enumeration')):
            with self.assertRaises(SystemExit) as error:
                main(['--live','--rx','COM12','--tx','COM3','--seconds','300','--supervised-target','25'])
            self.assertEqual(error.exception.code,2)


if __name__ == '__main__':
    unittest.main()
