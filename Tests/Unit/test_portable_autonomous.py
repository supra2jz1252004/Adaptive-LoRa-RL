r"""Run the actual automatic serial worker with synthetic radios and virtual time.

Run: .\.venv\Scripts\python.exe -B -m unittest Tests.Unit.test_portable_autonomous -v
No targets, learner results, safety decisions, or executor calls are scripted.
Only the clock and serial device are mocked. All evidence is temporary SAMPLE
data; the in-memory SYNTHETIC scope cannot authorize a real serial transport.
"""
import json
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from Application.Final import PORTABLE_SAMPLE
from Application.Final.portable import PortableEngine
from Application.Final.portable_live import Live, arguments, sample_line
from Application.Final.profiles import FULL
from Application.Final.safety_supervisor import FIRMWARE_IDS, Scope
from Application.Final.store import ExperienceStore


class Clock:
    elapsed = 0

    def time(self):
        return 1792540000 + self.elapsed

    def monotonic(self):
        return 100 + self.elapsed


class RadioPair:
    """Serial emulator: ACK whichever SET the production controller chooses.

    Delivers CRC-framed FULL72 STATUS/DATA, matching registers, boot identities,
    epoch/transaction counters, and three target packets after SYNCED. This
    models protocol responses, not a firmware/RF test or qualification record.
    """

    def __init__(self, clock, fault=None):
        self.clock = clock
        self.fault = fault
        self.buffer = bytearray()
        self.commands = []
        self.opens = self.closes = 0
        self.seq = self.count = self.txn = 0
        self.config = self.epoch = 1
        self.armed = False
        self.pending_sync = False
        self.app = None
        self.read_sizes = []
        self.decisions = []

    def factory(self, **kwargs):
        assert kwargs == dict(port=None, baudrate=115200, bytesize=8, parity='N',
                              stopbits=1, timeout=.2, write_timeout=.2,
                              rtscts=False, dsrdtr=False, xonxoff=False)
        return self

    def open(self):
        assert self.port == 'MOCK_ONLY' and self.dtr is False and self.rts is False
        self.opens += 1
        assert self.opens == 1, 'No reconnect permitted'

    def close(self):
        self.closes += 1

    def emit(self, body=None):
        self.seq += 1
        raw = sample_line(self.seq, self.count, self.config, self.epoch,
                          self.txn, body=body, gps=True, profile=FULL)
        if body is None:
            fields = raw.decode().strip().split(',')[:-1]
            # A deterministic walk: strong -> weak -> recovered. No action IDs
            # are chosen here, and no observations of an unselected PHY exist.
            weak = 420 <= self.clock.elapsed < 1000
            fields[-2:] = ['-115', '-20'] if weak else ['-77', '28']
            if self.fault == 'bad_registers' and self.txn:
                fields[-3] = '81' + fields[-3][2:]
            body_bytes = ','.join(fields).encode()
            raw = body_bytes + f',{zlib.crc32(body_bytes):08x}\n'.encode()
        self.buffer.extend(raw)

    @property
    def in_waiting(self):
        if not self.buffer:
            self.clock.elapsed += 6
            if self.pending_sync:
                if self.fault != 'missing_sync':
                    self.emit(f'EVENT,SYNCED,{self.txn},{self.config}')
                self.pending_sync = False
            self.emit(f'STATUS,{FULL},RX,{int(self.armed)},{self.config}')
            if self.armed and self.clock.elapsed % 12 == 0:
                self.count += 1
                self.emit()
        # Deliberately split records across reads to exercise feed_chunk/CRC.
        return min(97, len(self.buffer))

    def read(self, size):
        self.read_sizes.append(size)
        data = bytes(self.buffer[:size])
        del self.buffer[:size]
        return data

    def write(self, data):
        assert isinstance(data, bytes) and data.endswith(b'\n')
        command = data.decode().strip()
        self.commands.append(command)
        if command.startswith('ARM,P2,'):
            assert not self.armed
            self.armed = True
        elif command.startswith('SET,'):
            _, target, txn = command.split(',')
            # Observe, don't replace, the actual independent decision.
            decision = self.app.hybrid['supervisor']
            assert decision['decision'] in ('ACCEPT', 'OVERRIDE')
            assert int(target) == decision['target']
            assert int(target) in FIRMWARE_IDS
            self.decisions.append(dict(time=self.clock.elapsed,
                source=self.config, target=int(target),
                rl=self.app.hybrid['rl']['selected'], decision=decision,
                updates=len(self.app.engine.learner.records)))
            self.config, self.txn = int(target), int(txn)
            self.epoch += 1
            self.count = 0
            self.pending_sync = True
            if self.fault == 'short_write':
                return len(data) - 1
        elif command == 'DISARM':
            self.armed = False
        else:
            raise AssertionError('Unexpected serial command: ' + command)
        return len(data)


class AutonomousSerialIntegration(unittest.TestCase):
    def run_worker(self, fault=None, rf_valid=True, seconds=2520):
        temporary = tempfile.TemporaryDirectory(prefix='lora-autonomous-synthetic-')
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        clock = Clock()
        radio = RadioPair(clock, fault)
        args = arguments(['--sample', '--firmware-profile', FULL,
            '--rx', 'MOCK_ONLY', '--allowed', ','.join(map(str, FIRMWARE_IDS)),
            '--seconds', str(seconds), '--max-switches', '4', '--output', str(root)])
        # Set up an isolated worker, not a LIVE CLI qualification file. The
        # regular --sample CLI correctly forbids hardware control authority.
        args.auto = args.explore = True
        app = Live(args, serial_factory=radio.factory)
        app.engine = PortableEngine(root, 'synthetic_walk', sample=True, profile=FULL)
        self.addCleanup(app.engine.close)
        app.engine.learner.phy_transfer = True
        app.controls = True
        app.base_functional = FIRMWARE_IDS
        app.scope = Scope(domain='SYNTHETIC', qualified=FIRMWARE_IDS,
            operator_allowed=FIRMWARE_IDS, functionally_tested=FIRMWARE_IDS,
            rf_verified=rf_valid, expires=clock.time() + 10000,
            reference='SYNTHETIC_TEST_ONLY_NOT_RF_AUTHORIZATION', firmware_profile=FULL)
        radio.app = app
        app.started = clock.monotonic()
        with patch('serial.Serial', side_effect=AssertionError('Real USB forbidden')), \
             patch('Application.Final.portable_live.time.time', clock.time), \
             patch('Application.Final.portable_live.time.monotonic', clock.monotonic), \
             patch('Application.Final.portable_live.secrets.randbelow', side_effect=range(100, 104)):
            # Actual collector -> parser -> learner/rule -> supervisor -> SET
            # -> verification -> learning, with no request_switch from the test.
            app.run()
            snapshot = app.snapshot()
        self.assertEqual((radio.opens, radio.closes), (1, 1))
        self.assertTrue(all(0 < n <= 512 for n in radio.read_sizes))
        self.assertFalse(list(root.rglob('live')))
        self.assertEqual(app.engine.domain, PORTABLE_SAMPLE)
        self.assertEqual(len(snapshot['hybrid']['rl']['ranking']), 72)
        self.assertEqual(len(app.engine.learner.actions), 72)
        return app, radio, snapshot

    def test_autonomous_multi_action_serial_verification_and_persistence(self):
        app, radio, snapshot = self.run_worker()
        self.assertIsNone(app.error)
        self.assertEqual(app.phase, 'CLOSED')
        self.assertEqual(radio.commands[0], 'ARM,P2,2520')
        self.assertEqual(radio.commands[-1], 'DISARM')
        requests = [e for e in app.engine.events if e['event'] == 'APPLIED_REQUEST']
        verified = [e for e in app.engine.events if e['event'] == 'SWITCH_VERIFIED']
        self.assertGreaterEqual(len(requests), 3)
        self.assertEqual(len(requests), len(verified))
        self.assertTrue(all(e['automatic'] and not e['actually_applied'] for e in requests))
        self.assertEqual(len(radio.commands), len(requests) + 2)
        self.assertTrue(all(e['evidence']['state'] == 'VERIFIED_SYNTHETIC_ONLY' for e in verified))
        self.assertTrue(all(len(e['evidence']['packets']) == 3 for e in verified))
        selected = {1} | {e['target'] for e in requests}
        self.assertGreaterEqual(len(selected), 3)
        self.assertTrue(selected.issubset(FIRMWARE_IDS))
        self.assertEqual(len(snapshot['operating']['selectable']), 16)
        self.assertIn('ACCEPT', {e['safety']['decision'] for e in requests})
        self.assertIn('OVERRIDE', {e['safety']['decision'] for e in requests})
        self.assertTrue(any(d['rl'] != d['target'] for d in radio.decisions
                            if d['decision']['decision'] == 'OVERRIDE'))
        safety = [e['decision'] for e in app.engine.events if e['event'] == 'SAFETY_DECISION']
        self.assertIn('REJECT', {d['decision'] for d in safety})
        self.assertIn('HOLD', {d['decision'] for d in safety})
        records = app.engine.learner.records
        self.assertEqual({e['applied_config'] for e in records}, selected)
        self.assertTrue(all(e['domain'] == PORTABLE_SAMPLE for e in records))
        self.assertTrue(all(e['recommended_config'] is None for e in records))
        self.assertGreater(len(records), radio.decisions[-1]['updates'])
        # No learning during any pending transaction or on its three verifier
        # packets. The learner only receives subsequent closed DATA windows.
        events = app.engine.events
        for request, receipt in zip(requests, verified):
            between = events[events.index(request):events.index(receipt) + 1]
            self.assertFalse(any(e['event'] == 'LEARNING_UPDATE' for e in between))
        database = app.engine.store.path
        reopened = ExperienceStore(database, PORTABLE_SAMPLE)
        try:
            self.assertEqual(reopened.experiences(), list(records))
            self.assertEqual(reopened.db.execute('SELECT count(*) FROM updates').fetchone()[0], len(records))
        finally:
            reopened.close()
        reloaded = PortableEngine(database.parents[2], 'synthetic_walk', sample=True, profile=FULL)
        try:
            self.assertEqual(list(reloaded.learner.records), list(records))
        finally:
            reloaded.close()
        print('\nSYNTHETIC_AUTONOMOUS_PROOF ' + json.dumps(dict(
            catalog=72, selectable=16, path=[1] + [e['target'] for e in requests],
            decisions=[e['safety']['decision'] for e in requests],
            rejected_proposals=sum(d['decision'] == 'REJECT' for d in safety),
            verified_mock_switches=len(verified), persisted_updates=len(records),
            physical_operations=0)))

    def test_failed_verification_stops_without_retry_or_target_learning(self):
        for fault in ('missing_sync', 'bad_registers', 'short_write'):
            with self.subTest(fault=fault):
                app, radio, snapshot = self.run_worker(fault=fault, seconds=900)
                self.assertEqual(app.phase, 'STOPPED_ON_ERROR')
                self.assertEqual(app.engine.switch['state'],
                    'FAILED_SERIAL_WRITE' if fault == 'short_write' else 'FAILED_DEADLINE')
                self.assertEqual(sum(c.startswith('SET,') for c in radio.commands), 1)
                if fault == 'short_write':
                    self.assertTrue(radio.commands[-1].startswith('SET,'))
                else:
                    self.assertEqual(radio.commands[-1], 'DISARM')
                self.assertFalse(any(e['event'] == 'SWITCH_VERIFIED' for e in app.engine.events))
                self.assertEqual({e['applied_config'] for e in app.engine.learner.records}, {1})
                self.assertEqual(len(app.engine.learner.records), radio.decisions[0]['updates'])

    def test_missing_operating_scope_never_arms_or_switches(self):
        app, radio, snapshot = self.run_worker(rf_valid=False, seconds=900)
        self.assertEqual(app.phase, 'STOPPED_ON_ERROR')
        self.assertEqual(radio.commands, [])
        self.assertEqual(snapshot['updates'], 0)
        self.assertEqual(snapshot['operating']['selectable'], [])
        self.assertIn('RF qualification absent/expired', app.error)


if __name__ == '__main__':
    unittest.main(verbosity=2)
