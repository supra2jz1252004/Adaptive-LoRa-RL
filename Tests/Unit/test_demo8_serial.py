"""Targeted connection regression: recorded RX STATUS, no physical serial access."""
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from Application.Final.portable import parse
from Application.Final.portable_live import Live, arguments
from Application.Final.profiles import BASE, DEMO8
from Application.Final.portable_serial import read_chunk, StartupRecovery

ROOT = Path(__file__).resolve().parents[2]
# Actual COM3 capture, 20261021T155219-23724e6616. No DATA or learned outcomes.
STATUS = (
    b'P2,2,a08d1b9cdc04ac8f,STATUS,PORTABLE_V2_DEMO8,RX,0,1,333ef60d\r\n',
    b'P2,3,a08d1b9cdc04ac8f,STATUS,PORTABLE_V2_DEMO8,RX,0,1,b70feffc\r\n',
    b'P2,4,a08d1b9cdc04ac8f,STATUS,PORTABLE_V2_DEMO8,RX,0,1,9d7aaea9\r\n',
)
BASE_STATUS = b'P2,48,746ccfcd2733057a,STATUS,PORTABLE_V2,RX,0,1,66e48d9a\r\n'


class Demo8SerialTests(unittest.TestCase):
    def run_worker(self, payload, profile=DEMO8, flood=False, recovery=False, flood_reads=None):
        with tempfile.TemporaryDirectory() as folder:
            handles = []
            clock = [0.0]

            class Serial:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs
                    self.buffer = bytearray(payload)
                    self.opens = self.closes = self.writes = self.reads = 0
                    self.bytes_read = 0
                    handles.append(self)

                def open(self):
                    self.opens += 1
                    self.open_lines = self.dtr, self.rts

                @property
                def in_waiting(self):
                    return 512 if flood else min(7, len(self.buffer))

                def read(self, count):
                    assert 1 <= count <= 512
                    clock[0] += .1
                    self.reads += 1
                    if flood and (flood_reads is None or self.reads <= flood_reads):
                        # Exact byte pattern saved by the failed dashboard session.
                        result = b'\x0a' * count
                    else:
                        result = bytes(self.buffer[:count])
                        del self.buffer[:count]
                        if not result:
                            app.stop_event.set()
                    self.bytes_read += len(result)
                    return result

                def write(self, data):
                    self.writes += 1
                    raise AssertionError('Read-only collector must never write')

                def close(self):
                    self.closes += 1

            app = Live(arguments(['--rx-only', '--rx', 'COM3', '--firmware-profile', profile,
                                  '--seconds', '210' if recovery else '30', '--output', folder]+(['--startup-recovery'] if recovery else [])), Serial)
            if recovery:
                with patch('Application.Final.portable_live.time.monotonic', side_effect=lambda:clock[0]), \
                     patch.object(app.stop_event, 'wait', return_value=False):
                    app.start()
                    app.thread.join(8)
            else:
                app.start()
                app.thread.join(8)
            self.assertFalse(app.thread.is_alive())
            state = app.snapshot()
            handle = handles[0]
            self.assertEqual((handle.opens, handle.closes, handle.writes), (1, 1, 0))
            self.assertEqual((handle.dtr, handle.rts), handle.open_lines)
            self.assertEqual((handle.kwargs['baudrate'], handle.kwargs['bytesize'],
                              handle.kwargs['parity'], handle.kwargs['stopbits']), (115200, 8, 'N', 1))
            self.assertTrue(all(handle.kwargs[x] is False for x in ('rtscts', 'dsrdtr', 'xonxoff')))
            self.assertEqual((state['received_records'], state['updates'], state['serial_writes']), (0, 0, 0))
            self.assertFalse(state['controls'])
            return state, handle

    def test_recorded_status_reaches_real_dashboard_with_unchanged_lines(self):
        state, handle = self.run_worker(b''.join(STATUS))
        self.assertEqual(handle.open_lines, (False, False))
        self.assertIsNone(state['error'])
        self.assertEqual((state['status']['serial_seq'], state['status']['config'], state['status']['armed']), (4, 1, False))
        page = subprocess.run(['node', str(ROOT/'Tests/Unit/portable_status_page.cjs'),
                               str(ROOT/'Application/Final/static/portable_live.html')],
                              input=json.dumps(state), text=True, capture_output=True, timeout=10, check=True)
        rendered = json.loads(page.stdout)
        self.assertIn('RX STATUS received: DISARMED', rendered['feedback'])
        self.assertIn('config #1', rendered['feedback'])
        self.assertEqual(rendered['writes'], 'Serial write attempts: 0')

    def test_64k_guard_still_stops_genuine_newline_flood(self):
        state, handle = self.run_worker(b'', flood=True)
        self.assertIn('64 KiB without valid RX STATUS', state['error'])
        self.assertLessEqual(handle.bytes_read, 65536+512)
        self.assertIsNone(state['status'])

    def test_crc_validation_is_not_relaxed(self):
        bad = STATUS[0].replace(b'333ef60d', b'333ef60e')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            parse(bad, DEMO8)
        state, _ = self.run_worker(bad)
        self.assertIsNone(state['status'])

    def test_other_profile_keeps_existing_line_levels(self):
        state, handle = self.run_worker(BASE_STATUS, BASE)
        self.assertEqual(handle.open_lines, (False, False))
        self.assertIsNone(state['error'])
        self.assertEqual(state['status']['serial_seq'], 48)

    def test_supported_read_api_is_bounded_and_preserves_bytes(self):
        class Port:
            in_waiting = 9999
            def read(self, n):
                assert n == 512
                return b'\x0a\xff'+STATUS[0]
        self.assertEqual(read_chunk(Port()), b'\x0a\xff'+STATUS[0])

    def test_recovery_outlasts_64k_and_12s_without_closing_or_resetting(self):
        state, handle = self.run_worker(b''.join(STATUS), flood=True, recovery=True, flood_reads=200)
        self.assertIsNone(state['error'])
        self.assertEqual(state['status']['serial_seq'], 4)
        self.assertTrue(state['startup']['status_verified'])
        self.assertEqual(state['startup']['invalid_bytes'], 200*512)
        self.assertLessEqual(len(state['startup']['prefix_hex']), 1024)

    def test_recovery_deadline_stops_one_open_without_retry(self):
        state, handle = self.run_worker(b'', flood=True, recovery=True)
        self.assertIn('60 seconds', state['error'])
        self.assertIsNone(state['status'])
        self.assertLessEqual(handle.reads, 601)

    def test_startup_bounds_and_crc_do_not_make_diagnostics_into_data(self):
        s = StartupRecovery(DEMO8, 0)
        for _ in range(200):
            self.assertEqual(s.feed(b'\r\n'*256), [])
        bad = STATUS[0].replace(b'333ef60d', b'333ef60e')
        self.assertEqual(s.feed(bad), [])
        self.assertFalse(s.verified)
        self.assertEqual(s.feed(STATUS[0]), [STATUS[0]])
        self.assertTrue(s.verified)
        self.assertLessEqual(len(s.buffer)+len(s.prefix), 1024)
        split = StartupRecovery(DEMO8, 0)
        self.assertEqual(split.feed(STATUS[0]+STATUS[1][:9]), [STATUS[0]])
        self.assertEqual(bytes(split.buffer), STATUS[1][:9])
        with self.assertRaises(SystemExit):
            arguments(['--firmware-profile', DEMO8, '--startup-recovery', '--controls-approved'])


if __name__ == '__main__':
    unittest.main()
