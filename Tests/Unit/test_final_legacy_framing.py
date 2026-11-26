"""Exact saved failure replay and bounded TX framing regressions; no hardware."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from Application.Final.legacy_adapter import LegacyTxParser, LegacyProtocolError, LegacySketchBridge
from Application.Final.legacy_live import LiveApplication
from Tests.Unit.test_final_legacy_live import tx_lines


FIXTURE = Path(__file__).resolve().parents[1]/'Fixtures'/'legacy_tx_startup_20261017.jsonl'
# Exact byte-for-byte copy of serial_chunks.jsonl from the failed live session:
# Runtime/LegacyLive/live/sessions/legacy-20261017T110407-6645838f931d
FIXTURE_SHA = 'bda30dc38892c7ce85aaf8285784b4e8b149f4cb18c7710a713877e255c65e3e'


class FramingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.bridge = LegacySketchBridge(Path(self.temp.name)/'test.sqlite3', wall=lambda: 3000.)
        self.session = self.bridge.start_session(self.temp.name, 'offline-framing-test', 'framing-test-01')

    def tearDown(self):
        self.session.close()
        self.bridge.close()
        self.temp.cleanup()

    def journal_bytes(self):
        self.session.journal.flush()
        return b''.join(bytes.fromhex(json.loads(line)['raw_hex'])
                        for line in (self.session.folder/'raw.jsonl').read_text().splitlines())

    def test_exact_saved_chunks_preserve_all_bytes_and_never_infer_attempts(self):
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), FIXTURE_SHA)
        rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]
        raw = b''.join(bytes.fromhex(row['raw_hex']) for row in rows)
        self.assertEqual((len(rows), len(raw)), (11, 28443))
        for row in rows:
            self.session.feed_chunk(row['side'], bytes.fromhex(row['raw_hex']), row['host_utc'])
        self.assertEqual(self.journal_bytes(), raw)
        self.assertFalse(self.session.faults)
        self.assertEqual(self.session.tx.startup_unattributed_completions, 999)
        self.assertEqual(self.session.tx.nonpacket_lines, 1)
        self.assertEqual(self.session.tx.pending['packet_id'], 159)
        self.assertEqual(self.session.tx.attempts, [])  # Capture ends before its completion.
        self.assertFalse(self.session.seal_window()['valid'])
        self.assertEqual(self.bridge.learner.records, [])

    def test_exact_rejected_separator_is_decoration_not_a_tx_attempt(self):
        raw = b''.join(bytes.fromhex(json.loads(line)['raw_hex']) for line in FIXTURE.read_text().splitlines())
        separator, = [line for line in raw.splitlines(keepends=True) if len(line)>512]
        self.assertEqual(separator, b'-'*1349+b'\r\n')
        self.assertEqual(hashlib.sha256(separator).hexdigest(), 'bf93a14ff967b0147fc952f8efab3314ed08f8277ce02cbfb18b2fc737b5ca92')
        self.assertIsNone(self.session.feed_tx(separator, 2000.))
        self.assertFalse(self.session.faults)
        self.assertEqual(self.journal_bytes(), separator)
        self.assertEqual(self.session.tx.attempts, [])

    def test_saved_bytes_are_independent_of_usb_chunk_boundaries(self):
        raw = b''.join(bytes.fromhex(json.loads(line)['raw_hex']) for line in FIXTURE.read_text().splitlines())
        # Different boundaries split CRLF, the long separator and packet markers.
        for offset in range(0, len(raw), 37):
            self.session.feed_chunk('TX', raw[offset:offset+37], 2000.)
            self.assertLessEqual(len(self.session.buffers['TX']), 2048)
        self.assertFalse(self.session.faults)
        self.assertEqual(self.journal_bytes(), raw)
        self.assertEqual(self.session.tx.pending['packet_id'], 159)
        self.assertEqual(self.session.tx.startup_unattributed_completions, 999)

    def test_blank_empty_and_split_crlf_do_not_damage_valid_packet(self):
        raw = b' \t\r\n\r\n' + tx_lines(150).replace(b'\n', b'\r\n\r\n')
        self.session.feed_chunk('TX', b'', 2000.)
        self.session.feed_tx(b'', 2000.)
        for byte in raw:
            self.session.feed_chunk('TX', bytes([byte]), 2000.)
        self.assertFalse(self.session.faults)
        self.assertEqual([a.packet_id for a in self.session.tx.attempts], [150])
        self.assertEqual(self.journal_bytes(), raw)

    def test_one_initial_binary_fragment_is_censored_before_alignment(self):
        raw = b'\xff\x00partial-tail\r\n' + tx_lines(150)
        self.session.feed_chunk('TX', raw[:4], 2000.)
        self.session.feed_chunk('TX', raw[4:], 2001.)
        self.assertFalse(self.session.faults)
        self.assertEqual(self.session.tx.startup_fragments, 1)
        self.assertEqual([a.packet_id for a in self.session.tx.attempts], [150])
        self.assertEqual(self.journal_bytes(), raw)

    def test_declared_or_oversized_bad_records_are_never_startup_fragments(self):
        for raw in (b'Sending Packet: '+b'1'*600+b'\r\n', b'X'*600+b'\n',
                    b'\xffSending Packet: 150\r\n', b'Sending Packet: nope\n',
                    b'Packet sent successfully.BROKEN\n', b'-'*2049+b'\n',
                    b'-'*600+b'Sending Packet: 150\n'):
            with self.subTest(raw=raw[:35]):
                parser = LegacyTxParser()
                with self.assertRaises(LegacyProtocolError):
                    parser.feed(raw, 2000.)
                self.assertEqual(parser.attempts, [])

    def test_non_bytes_and_embedded_newlines_remain_invalid(self):
        for raw in ('SF: 7', bytearray(b'SF: 7'), None, b'SF: 7\nBandwidth: 125 kHz\n'):
            with self.subTest(raw=raw):
                parser = LegacyTxParser()
                with self.assertRaises(LegacyProtocolError):
                    parser.feed(raw, 2000.)

    def test_corruption_after_alignment_stops_acceptance_but_keeps_bytes(self):
        raw = b'Sending Packet: 150\nSF: 7\n\xffbroken\n' + tx_lines(151)
        self.session.feed_chunk('TX', raw, 2000.)
        self.assertTrue(self.session.faults)
        self.assertEqual(self.session.tx.attempts, [])
        self.assertEqual(self.journal_bytes(), raw)
        self.assertEqual(self.session.seal_window()['reason'], 'SESSION_PROTOCOL_FAULT')

    def test_oversized_terminated_line_is_preserved_without_accepting_later_records(self):
        raw = b'X'*2400 + b'\n' + tx_lines(150)
        self.session.feed_chunk('TX', raw, 2000.)
        self.assertTrue(any('oversized serial line (2401 bytes)' in f for f in self.session.faults))
        self.assertEqual(self.session.tx.attempts, [])
        self.assertEqual(self.journal_bytes(), raw)

    def test_oversized_unterminated_data_stays_bounded_and_closes_cleanly(self):
        raw = b'X'*3000
        self.session.feed_chunk('TX', raw[:1800], 2000.)
        self.session.feed_chunk('TX', raw[1800:], 2001.)
        self.assertTrue(any('oversized unterminated' in f for f in self.session.faults))
        self.assertLessEqual(len(self.session.buffers['TX']), 2048)
        self.assertEqual(self.journal_bytes(), raw)
        self.session.close()  # Previously close could raise while journalling >2048 bytes.
        self.assertTrue(self.session.closed)

    def test_oversized_nonseparator_record_remains_a_preserved_protocol_fault(self):
        raw = b'Sending Packet: '+b'1'*600+b'\n'
        self.session.feed_chunk('TX', raw, 2000.)
        self.assertTrue(any('exceeds 512 bytes' in f for f in self.session.faults))
        self.assertEqual(self.journal_bytes(), raw)
        self.assertEqual(self.session.tx.attempts, [])


class SavedCaptureApplicationTests(unittest.TestCase):
    def test_full_saved_capture_reaches_application_without_fabricating_metrics(self):
        with tempfile.TemporaryDirectory() as folder:
            app = LiveApplication(folder, sample=True, scenario='OFFLINE_SAVED_FAILURE_REPLAY')
            with patch('serial.Serial', side_effect=AssertionError('no device access')), \
                    patch('serial.tools.list_ports.comports', side_effect=AssertionError('no discovery')):
                for line in FIXTURE.read_text().splitlines():
                    row = json.loads(line)
                    app.ingest(row['side'], bytes.fromhex(row['raw_hex']), app.monotonic_epoch + row['monotonic_s'])
                app.seal_ready()
            state = app.snapshot()
            self.assertIsNone(state['error'])
            self.assertEqual(state['tx_startup_unattributed_completions'], 999)
            self.assertEqual((state['tx_completed'], state['session_updates'], state['rx_lines']), (0, 0, 0))
            self.assertTrue(state['tx_in_progress'])
            self.assertIsNone(state['observed_delivery_fraction'])
            self.assertEqual(state['serial_opens'], {'RX': 0, 'TX': 0})
            self.assertEqual(state['serial_writes'], 0)
            app.close()


if __name__ == '__main__':
    unittest.main()
