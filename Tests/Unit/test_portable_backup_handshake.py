"""Offline regressions for the RX's observed fourth-SYNC success; no serial."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "Tools/Hardware/portable_backup.py"
spec = importlib.util.spec_from_file_location("portable_backup", SCRIPT)
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class SyncError(Exception):
    pass


class FakeROM:
    def __init__(self, errors):
        self.errors = iter(errors)
        self.calls = 0
        self.flushes = 0

    def flush_input(self):
        self.flushes += 1

    def sync(self):
        self.calls += 1
        error = next(self.errors, None)
        if error:
            raise error


class BackupHandshake(unittest.TestCase):
    def invoke(self, rom):
        with patch.object(backup.time, "sleep"), patch("builtins.print"):
            return backup.synchronize(rom, SyncError)

    def test_first_response_stops(self):
        rom = FakeROM([])
        self.assertEqual(self.invoke(rom), 1)
        self.assertEqual(rom.calls, 1)

    def test_actual_diagnostic_pattern_succeeds_fourth(self):
        rom = FakeROM([SyncError("No serial data received.")] * 3)
        self.assertEqual(self.invoke(rom), 4)
        self.assertEqual((rom.calls, rom.flushes), (4, 4))

    def test_missing_response_stops_at_five(self):
        rom = FakeROM([SyncError("No serial data received.")] * 6)
        with self.assertRaises(SyncError):
            self.invoke(rom)
        self.assertEqual(rom.calls, 5)

    def test_corruption_is_not_retried(self):
        rom = FakeROM([SyncError("Invalid head of packet (0x2D)")])
        with self.assertRaises(SyncError):
            self.invoke(rom)
        self.assertEqual(rom.calls, 1)

    def test_disconnect_is_not_retried(self):
        rom = FakeROM([OSError("USB disconnected")])
        with self.assertRaises(OSError):
            self.invoke(rom)
        self.assertEqual(rom.calls, 1)


if __name__ == "__main__":
    unittest.main()
