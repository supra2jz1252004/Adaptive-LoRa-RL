"""Focused software-only collector, accounting, persistence and dashboard checks."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from Application.Final import LEGACY, LEGACY_SAMPLE
from Application.Final.legacy_adapter import LegacySketchBridge
from Application.Final.legacy_live import LiveApplication, make_server, main
from Application.Final.legacy_serial import SerialPairReader, verify_selected
from Application.Final.store import ExperienceStore


class FakePort:
    def __init__(self, **options):
        self.options = options
        self.port = self.dtr = self.rts = None
        self.is_open = False
        self.opens = self.closes = 0
        self.writes = []
        self.data = bytearray()
        self.disconnected = False
        self.fail_open = False
        self.partial_write = False

    def open(self):
        self.opens += 1
        self.controls_at_open = self.dtr, self.rts
        if self.fail_open:
            raise OSError('port busy')
        self.is_open = True

    @property
    def in_waiting(self):
        if self.disconnected:
            raise OSError('USB removed')
        return len(self.data)

    def read(self, count):
        raw = bytes(self.data[:count])
        del self.data[:count]
        return raw

    def write(self, data):
        self.writes.append(data)
        return 2 if self.partial_write else len(data)

    def close(self):
        self.is_open = False
        self.closes += 1


class SerialTests(unittest.TestCase):
    def setUp(self):
        self.ports = []
        self.now = 50.
        def factory(**options):
            p = FakePort(**options)
            self.ports.append(p)
            return p
        self.factory = factory

    def reader(self, **kwargs):
        return SerialPairReader('COM47', 'COM48', 30, factory=self.factory,
                                clock=lambda: self.now, **kwargs)

    def test_no_serial_construction_without_approval(self):
        with self.assertRaises(PermissionError):
            self.reader().open()
        self.assertEqual(self.ports, [])

    def test_distinct_explicit_ports_and_bounded_duration(self):
        for rx, tx, seconds in [('COM7', 'com7', 30), ('auto', 'COM7', 30),
                                 ('COM7', 'COM8', 0), ('COM7', 'COM8', float('inf'))]:
            with self.assertRaises(ValueError):
                SerialPairReader(rx, tx, seconds)

    def test_metadata_change_stops_before_open_and_cannot_retry(self):
        reader = self.reader(approved=True, identity_check=Mock(side_effect=PermissionError('changed')))
        with self.assertRaises(PermissionError):
            reader.open()
        with self.assertRaises(PermissionError):
            reader.open()
        self.assertFalse(self.ports)
        with patch('Application.Final.legacy_serial.port_inventory', return_value=[]):
            with self.assertRaises(PermissionError):
                verify_selected({'RX': 'COM47'}, {'RX': {'port': 'COM47'}})

    def test_115200_8n1_inactive_controls_fair_reads_and_deadline_close(self):
        r = self.reader(approved=True)
        r.open()
        for p in self.ports:
            self.assertEqual(p.controls_at_open, (False, False))
            self.assertEqual((p.options['baudrate'], p.options['bytesize'], p.options['parity'],
                              p.options['stopbits']), (115200, 8, 'N', 1))
            self.assertEqual(p.options['timeout'], 0)
            p.data.extend(b'telemetry\n')
        chunks, drained = r.read_available()
        self.assertTrue(drained)
        self.assertEqual([c[0] for c in chunks], ['RX', 'TX'])
        self.assertEqual([c[2] for c in chunks], [50., 50.])
        self.now = 80.
        self.assertEqual(r.read_available(), ([], False))
        self.assertTrue(r.finished)
        self.assertEqual(r.opens, {'RX': 1, 'TX': 1})
        self.assertEqual(r.closes, {'RX': 1, 'TX': 1})
        self.assertEqual([p.writes for p in self.ports], [[], []])
        r.close()
        with self.assertRaises(PermissionError):
            r.open()
        self.assertEqual([p.opens for p in self.ports], [1, 1])

    def test_second_open_failure_closes_first_without_retry(self):
        def factory(**options):
            p = self.factory(**options)
            p.fail_open = len(self.ports) == 2
            return p
        r = SerialPairReader('COM47', 'COM48', 30, approved=True, factory=factory)
        with self.assertRaisesRegex(OSError, 'port busy'):
            r.open()
        self.assertTrue(all(not p.is_open for p in self.ports))
        self.assertEqual([p.opens for p in self.ports], [1, 1])
        with self.assertRaises(PermissionError):
            r.open()

    def test_disconnect_closes_both_no_reconnect(self):
        r = self.reader(approved=True)
        r.open()
        self.ports[0].disconnected = True
        with self.assertRaisesRegex(OSError, 'USB removed'):
            r.read_available()
        self.assertTrue(all(not p.is_open for p in self.ports))
        self.assertEqual(r.read_available(), ([], False))

    def test_status_requires_separate_permission_and_is_one_rx_write(self):
        r = self.reader(approved=True)
        r.open()
        with self.assertRaises(PermissionError):
            r.query_status_once()
        self.assertEqual(self.ports[0].writes, [])
        r.close()
        r = self.reader(approved=True, status_approved=True)
        r.open()
        r.query_status_once()
        with self.assertRaises(PermissionError):
            r.query_status_once()
        self.assertEqual(self.ports[-2].writes, [b'STATUS\n'])
        self.assertEqual(self.ports[-1].writes, [])
        r.close()

    def test_partial_status_write_closes_without_retry(self):
        r = self.reader(approved=True, status_approved=True)
        r.open()
        self.ports[0].partial_write = True
        with self.assertRaisesRegex(ConnectionError, 'Partial'):
            r.query_status_once()
        self.assertTrue(r.finished)
        self.assertEqual(r.serial_writes, 1)


def tx_lines(number):
    return (f'Sending Packet: {number}\nSF: 7\nBandwidth: 125 kHz\n'
            'Coding Rate: 4/5\nTX Power: 10 dBm\nPacket sent successfully.\n').encode()


def rx_line(number):
    return f'DATA,{number},7,125,5,10,0,NA,NA,0,-58,9.25\n'.encode()


class AccountingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.bridge = LegacySketchBridge(self.root/'learner.sqlite3', wall=lambda: 3000.)
        self.session = self.bridge.start_session(self.root, 'indoor', 'test-session-01')

    def tearDown(self):
        self.session.close()
        self.bridge.close()
        self.temp.cleanup()

    def populate(self, start, end, received):
        for n in range(start, end):
            self.session.feed_chunk('TX', tx_lines(n), 2000.+n)
            if n in received:
                self.session.feed_chunk('RX', rx_line(n), 2000.1+n)

    def test_midpacket_start_skips_partial_and_preserves_leading_loss(self):
        self.session.feed_rx(b'CONFIG_STATUS,1,7,125,5,10', 1900.)
        self.session.feed_chunk('TX', b'Bandwidth: 125 kHz\nPacket sent successfully.\n', 1901.)
        self.populate(100, 111, range(101, 111))
        result = self.session.seal_window()
        self.assertEqual((result['attempts'], result['received']), (10, 9))
        self.assertEqual(result['evidence']['coverage_receipt']['packet_ids'][0], 100)

    def test_missing_status_is_not_invented_or_retroactively_validated(self):
        self.populate(100, 111, range(100, 111))
        result = self.session.seal_window()
        self.assertEqual(result['reason'], 'RX_CONFIGURATION_NOT_CONFIRMED_AT_WINDOW_START')
        self.session.feed_rx(b'CONFIG_STATUS,1,7,125,5,10', 2110.5)
        self.assertFalse(self.session.seal_window()['valid'])
        self.session.discard_window(result['reason'])
        self.populate(111, 121, range(111, 121))
        result = self.session.seal_window()
        self.assertFalse(result['valid'])  # Packet 110 began before status arrived.
        self.session.discard_window(result['reason'])
        self.populate(121, 131, range(121, 131))
        result = self.session.seal_window()
        self.assertTrue(result['learning_update'])
        self.assertEqual(len(self.bridge.learner.records), 1)
        self.assertEqual(result['evidence']['context'], 'indoor|START')

    def test_watermark_must_match_a_completed_tx(self):
        self.session.feed_rx(b'CONFIG_STATUS,1,7,125,5,10', 1900.)
        self.populate(100, 110, range(100, 110))
        self.session.feed_rx(rx_line(110), 2110.1)
        self.assertEqual(self.session.seal_window()['reason'], 'WAITING_FOR_RX_WATERMARK_TO_CLOSE_WINDOW')
        self.session.feed_chunk('TX', tx_lines(110), 2111.)
        self.assertTrue(self.session.seal_window()['valid'])

    def test_trailing_loss_carries_between_closed_windows_tail_stays_censored(self):
        self.session.feed_rx(b'CONFIG_STATUS,1,7,125,5,10', 1900.)
        self.populate(100, 121, {100, 120})
        first = self.session.seal_window()
        second = self.session.seal_window()
        self.assertEqual((first['received'], first['trailing_loss_burst']), (1, 9))
        self.assertEqual((second['received'], second['trailing_loss_burst']), (0, 19))
        self.assertFalse(self.session.seal_window()['valid'])
        self.assertEqual(len(self.bridge.learner.records), 2)

    def test_role_swap_reset_and_backwards_timestamp_stop_learning(self):
        for side, raw in [('TX', rx_line(100)), ('RX', tx_lines(100))]:
            self.session.feed_chunk(side, raw, 2000.)
        self.assertEqual(self.session.seal_window()['reason'], 'SESSION_PROTOCOL_FAULT')
        self.assertTrue(any('check port roles' in f for f in self.session.faults))

    def test_receiver_reboot_before_first_data_is_not_silently_accepted(self):
        self.session.feed_rx(b'CONFIG_STATUS,1,7,125,5,10', 1900.)
        self.session.feed_rx(b'LoRa GPS Receiver Starting...', 1901.)
        self.assertTrue(any('reboot' in f for f in self.session.faults))

    def test_rx_id_reset_and_backwards_host_time_are_faults(self):
        self.session.feed_rx(rx_line(100), 2000.)
        self.session.feed_rx(rx_line(1), 2001.)
        self.session.feed_rx(rx_line(101), 1999.)
        self.assertTrue(any('moved backwards' in f for f in self.session.faults))
        self.assertEqual(len(self.session.rx_records), 1)  # Preserve, but do not parse more after a protocol fault.
        self.assertFalse(self.session.seal_window()['valid'])

    def test_persistent_learning_survives_restart_but_preceding_context_resets(self):
        self.session.feed_rx(b'CONFIG_STATUS,1,7,125,5,10', 1900.)
        self.populate(100, 111, range(100, 111))
        self.assertTrue(self.session.seal_window()['learning_update'])
        self.session.close()
        self.bridge.close()
        self.bridge = LegacySketchBridge(self.root/'learner.sqlite3', wall=lambda: 3001.)
        self.assertEqual(len(self.bridge.learner.records), 1)
        self.session = self.bridge.start_session(self.root, 'indoor', 'test-session-02')
        self.assertIsNone(self.bridge.previous)


class ApplicationTests(unittest.TestCase):
    def test_live_worker_with_fake_ports_closes_at_bound_and_updates_from_paired_streams(self):
        with tempfile.TemporaryDirectory() as folder:
            now = [time.monotonic()]
            ports = []
            def factory(**options):
                p = FakePort(**options)
                p.data.extend(b'CONFIG_STATUS,1,7,125,5,10\n' + b''.join(rx_line(n) for n in range(101, 111))
                              if not ports else b''.join(tx_lines(n) for n in range(100, 111)))
                ports.append(p)
                return p
            reader = SerialPairReader('COM47', 'COM48', 30, approved=True, factory=factory, clock=lambda: now[0])
            read = reader.read_available
            def advance():
                result = read()
                now[0] += 30
                return result
            reader.read_available = advance
            app = LiveApplication(folder, reader=reader, seconds=30)
            app.start()
            self.assertTrue(app.done.wait(3))
            state = app.snapshot()
            self.assertIsNone(state['error'])
            self.assertEqual(state['domain'], LEGACY)
            self.assertEqual((state['closed_attempts'], state['closed_received'], state['session_updates']), (10, 9, 1))
            self.assertEqual(state['serial_closes'], {'RX': 1, 'TX': 1})
            self.assertEqual([p.writes for p in ports], [[], []])
            app.close()

    def test_sample_runs_end_to_end_without_hardware_and_saves_verified_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            app = LiveApplication(folder, sample=True, scenario='sample')
            # Offline sample must never even enumerate devices or call Serial.
            with patch('serial.Serial', side_effect=AssertionError('hardware forbidden')), \
                    patch('serial.tools.list_ports.comports', side_effect=AssertionError('discovery forbidden')):
                app.start()
                self.assertTrue(app.done.wait(15))
            state = app.snapshot()
            self.assertIsNone(state['error'])
            self.assertEqual((state['session_updates'], state['closed_attempts'], state['closed_received']), (8, 80, 75))
            self.assertEqual(state['pending_tx'], 1)
            self.assertEqual(state['domain'], LEGACY_SAMPLE)
            self.assertEqual(state['serial_opens'], {'RX': 0, 'TX': 0})
            self.assertEqual(state['serial_writes'], 0)
            self.assertEqual(json.loads((app.folder/'result.json').read_text())['closed_received'], 75)
            import hashlib
            hashes = json.loads((app.folder/'sha256.json').read_text())
            for name, expected in hashes.items():
                self.assertEqual(hashlib.sha256((app.folder/name).read_bytes()).hexdigest(), expected)
            self.assertFalse((Path(folder)/'live').exists())
            with self.assertRaises(ValueError):
                ExperienceStore(app.bridge.store.path, LEGACY)
            app.close()

    def test_app_discards_unconfirmed_windows_without_stalling_future_learning(self):
        with tempfile.TemporaryDirectory() as folder:
            app = LiveApplication(folder, sample=True)
            for n in range(100, 111):
                app.ingest('TX', tx_lines(n))
                app.ingest('RX', rx_line(n))
            app.seal_ready()
            state = app.snapshot()
            self.assertEqual(state['withheld_attempts'], 10)
            self.assertEqual(state['session_updates'], 0)
            self.assertIsNone(state['rx_status_config'])
            self.assertIn('7 serial bytes', state['status_note'])
            app.close()

    def test_loopback_dashboard_state_stop_and_no_radio_routes(self):
        with tempfile.TemporaryDirectory() as folder:
            app = LiveApplication(folder, sample=True)
            server = make_server(app)
            thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01})
            thread.start()
            base = f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(base) as r:
                    html = r.read().decode()
                self.assertIn('RADIO CHANGES DISABLED', html)
                token = html.split("const token='")[1].split("'")[0]
                with urlopen(base+'/state') as r:
                    self.assertTrue(json.load(r)['sample'])
                with self.assertRaises(HTTPError) as e:
                    urlopen(Request(base+'/stop', method='POST'))
                self.assertEqual(e.exception.code, 403)
                with self.assertRaises(HTTPError) as e:
                    urlopen(Request(base+'/set', method='POST', headers={'X-Session-Token': token}))
                self.assertEqual(e.exception.code, 404)
                with urlopen(Request(base+'/stop', method='POST', headers={'X-Session-Token': token})):
                    pass
                self.assertTrue(app.stop_event.is_set())
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
                app.close()

    def test_sample_cli_rejects_hardware_arguments_before_discovery(self):
        with patch('Application.Final.legacy_live.port_inventory', side_effect=AssertionError('no discovery')):
            with self.assertRaises(SystemExit) as e:
                main(['--sample', '--rx', 'COM47'])
            self.assertEqual(e.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
