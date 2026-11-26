import tempfile
import unittest
from pathlib import Path

from Application.Final import LEGACY
from Application.Final.legacy_adapter import LegacySketchBridge
from Application.Final.learning import Parameters


class LegacyAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.bridge = LegacySketchBridge(
            root / "legacy.sqlite3",
            Parameters(min_attempts=1, min_windows=1, min_sessions=1),
            wall=lambda: 2000.0,
        )
        self.session = self.bridge.start_session(root / "sessions", "indoor", "legacy-run-0001")
        self.session.feed_rx(b"CONFIG_STATUS,1,7,125,5,10", 2000.0)

    def tearDown(self):
        self.session.close()
        self.bridge.close()
        self.tmp.cleanup()

    @staticmethod
    def tx_lines(packet_id):
        return [f"Sending Packet: {packet_id}".encode(), b"SF: 7", b"Bandwidth: 125 kHz",
                b"Coding Rate: 4/5", b"TX Power: 10 dBm", b"Packet sent successfully."]

    @staticmethod
    def rx_line(packet_id):
        return f"DATA,{packet_id},7,125,5,10,0,NA,NA,0,-50,9.25".encode()

    def populate(self, received_ids):
        for packet_id in range(11):
            timestamp = 2001.0 + packet_id * 2
            for line in self.tx_lines(packet_id):
                self.session.feed_tx(line, timestamp)
        for packet_id in received_ids:
            self.session.feed_rx(self.rx_line(packet_id), 2030.0 + packet_id / 100)

    def test_complete_paired_window_updates_existing_learner_in_separate_domain(self):
        self.populate(range(11))
        outcome = self.session.seal_window(2040.0)
        self.assertTrue(outcome["valid"])
        self.assertTrue(outcome["learning_update"])
        self.assertEqual(outcome["domain"], LEGACY)
        self.assertEqual((outcome["attempts"], outcome["received"]), (10, 10))
        self.assertFalse(outcome["recommendation"]["switch_eligible"])
        self.assertFalse(outcome["recommendation"]["applied"])
        self.assertTrue(outcome["evidence"]["coverage_receipt"]["hardware_qualification"] is False)

    def test_leading_loss_is_counted_and_does_not_become_trailing_loss(self):
        self.populate(range(1, 11))
        outcome = self.session.seal_window(2040.0)
        self.assertTrue(outcome["valid"])
        self.assertEqual(outcome["received"], 9)
        self.assertEqual(outcome["trailing_loss_burst"], 0)

    def test_duplicate_rx_id_withholds_learning(self):
        self.populate(range(11))
        self.session.feed_rx(self.rx_line(4), 2035.0)
        outcome = self.session.seal_window(2040.0)
        self.assertFalse(outcome["valid"])
        self.assertEqual(outcome["reason"], "DUPLICATE_RX_PACKET_ID")

    def test_tx_sequence_reset_withholds_the_session(self):
        for packet_id in range(5):
            for line in self.tx_lines(packet_id):
                self.session.feed_tx(line, 2001.0 + packet_id)
        for line in self.tx_lines(0):
            self.session.feed_tx(line, 2010.0)
        outcome = self.session.seal_window(2020.0)
        self.assertEqual(outcome["reason"], "SESSION_PROTOCOL_FAULT")

    def test_invalid_rx_signal_is_rejected_and_preserved_as_a_fault(self):
        self.session.feed_rx(b"DATA,1,7,125,5,10,0,NA,NA,0,999,9.25", 2001.0)
        self.assertTrue(any(item.startswith("RX:") for item in self.session.faults))

    def test_blank_lines_and_fragmented_serial_chunks_are_supported(self):
        self.session.feed_chunk("RX", b"CONFIG_STATUS,1,7,125,5,10\r\n", 2000.0)
        for packet_id in range(11):
            lines = self.tx_lines(packet_id)
            self.session.feed_chunk("TX", b"\r\n" + lines[0] + b"\r\n", 2001.0 + packet_id)
            for line in lines[1:]:
                self.session.feed_chunk("TX", line + b"\r\n", 2001.0 + packet_id)
        for packet_id in range(11):
            self.session.feed_chunk("RX", self.rx_line(packet_id)[:12], 2030.0 + packet_id)
            self.session.feed_chunk("RX", self.rx_line(packet_id)[12:] + b"\r\n", 2030.1 + packet_id)
        outcome = self.session.seal_window(2040.0)
        self.assertTrue(outcome["valid"])
        self.assertEqual(outcome["received"], 10)

    def test_window_waits_for_rx_watermark(self):
        for packet_id in range(10):
            for line in self.tx_lines(packet_id):
                self.session.feed_tx(line, 2001.0 + packet_id)
        for packet_id in range(10):
            self.session.feed_rx(self.rx_line(packet_id), 2020.0 + packet_id / 100)
        outcome = self.session.seal_window(2030.0)
        self.assertEqual(outcome["reason"], "WAITING_FOR_RX_WATERMARK_TO_CLOSE_WINDOW")


if __name__ == "__main__":
    unittest.main()
