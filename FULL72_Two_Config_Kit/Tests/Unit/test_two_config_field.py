"""Two-config FULL72 regressions. All packet/switch stimuli are SYNTHETIC.

No pySerial device, physical RF authorization, firmware update, or live learner DB.
Works with the full user's Adaptive-LoRa-Project checkout.
"""
import dataclasses
import time
import unittest
from unittest.mock import patch
from Application.Final.profiles import FULL, firmware_ids
from Application.Final.portable import catalog
from Application.Final.portable_live import arguments, Live
from Application.Final.commissioning import CommissioningRun, plan
from Application.Final.safety_supervisor import evaluate
from Tests.Unit.test_full72 import Full72, line

PAIR = (1, 25)


class TwoConfigField(unittest.TestCase):
    def setUp(self):
        self.fixture = Full72()
        self.fixture.setUp()

    def tearDown(self):
        self.fixture.tearDown()

    def scoped_fixture(self):
        app = self.fixture.app()
        app.allowed = PAIR
        app.base_functional = PAIR
        app.scope = dataclasses.replace(
            app.scope,
            qualified=PAIR,
            operator_allowed=PAIR,
            commissioning_allowed=PAIR,
            functionally_tested=PAIR,
        )
        app.commission = CommissioningRun(app.ledger, PAIR)
        return app

    def test_original_72_still_present_and_two_ids_are_original_settings(self):
        rows = catalog(FULL)
        self.assertEqual(len(rows), 72)
        self.assertEqual(firmware_ids(FULL), tuple(range(1, 73)))
        by_id = {r['config']: r for r in rows}
        self.assertEqual(
            [(by_id[i]['sf'], by_id[i]['bandwidth_khz'],
              by_id[i]['coding_rate_denominator'], by_id[i]['tx_power_dbm']) for i in PAIR],
            [(7, 125, 5, 10), (9, 125, 5, 10)],
        )

    def test_offline_plan_only_lists_pair_and_does_not_grant_authority(self):
        args = arguments([
            '--rx-only', '--firmware-profile', FULL,
            '--allowed', '1,25', '--commission-plan',
            '--output', str(self.fixture.f.root / 'pair-plan'),
        ])
        self.assertEqual(args.allowed, PAIR)
        app = Live(args)
        self.assertFalse(app.controls)
        self.assertEqual(app.selectable(), ())
        rows = plan(app.scope, app.ledger, app.allowed, time.time())
        self.assertEqual(tuple(r['config'] for r in rows), PAIR)
        self.assertTrue(all(not r['eligible'] for r in rows))
        self.assertEqual(app.writes, 0)

    def test_commissioning_only_targets_25_in_synthetic_wire(self):
        app = self.scoped_fixture()
        self.fixture.feed_source(app)
        app.commission_tick()
        self.assertEqual(len(app.serial.commands), 1)
        self.assertTrue(app.serial.commands[0].startswith(b'SET,25,'))
        self.assertEqual(app.engine.switch['target'], 25)
        self.assertEqual(app.engine.switch['state'], 'VERIFYING')
        self.assertNotIn(25, app.ledger.verified_ids())
        txn = app.engine.switch['txn']
        seq = app.engine.last_serial[1]
        seq += 1
        app.engine.feed(line(seq, body=f'EVENT,SYNCED,{txn},25'), self.fixture.now)
        for count in range(1, 15):
            seq += 1
            app.engine.feed(line(seq, count, 25, epoch=2, txn=txn), self.fixture.now)
        seq += 1
        app.engine.feed(line(seq, body='STATUS,PORTABLE_V2,RX,1,25'), self.fixture.now)
        app.commission_tick()
        self.assertEqual(app.ledger.latest()[25]['result'], 'PASS')
        self.assertEqual(app.ledger.latest()[25]['verification'], 'VERIFIED_SYNTHETIC_ONLY')
        self.assertEqual(len(app.serial.commands), 1)
        self.assertNotIn(4, app.selectable())

    def test_any_third_target_denied_before_serial_write(self):
        app = self.scoped_fixture()
        self.fixture.feed_source(app)
        app.commission = None
        before = len(app.serial.commands)
        with self.assertRaisesRegex(ValueError, 'Target outside explicit RF scope'):
            app.request_switch(4)
        self.assertEqual(len(app.serial.commands), before)

    def test_weak_link_rule_can_switch_only_to_25_in_synthetic_field(self):
        app = self.scoped_fixture()
        self.fixture.feed_source(app)
        app.commission = None
        app.args.auto = True
        for sample in app.engine.signal_history:
            sample['rssi_dbm'] = -112
            sample['snr_db'] = -5
        with patch.object(app.engine.learner, 'propose', return_value={
            'selected': 1, 'mode': 'RL_EVIDENCE_BACKED_PROPOSAL', 'ranking': [],
        }):
            app.tick()
        self.assertEqual(app.hybrid['supervisor']['decision'], 'OVERRIDE')
        self.assertEqual(app.hybrid['supervisor']['target'], 25)
        self.assertEqual(len(app.serial.commands), 1)
        self.assertTrue(app.serial.commands[0].startswith(b'SET,25,'))
        self.assertEqual(app.engine.switch['state'], 'VERIFYING')
        self.assertEqual(app.engine.latest['frame']['config'], 1)
        self.assertFalse(any(cmd.startswith(b'SET,4,') for cmd in app.serial.commands))

    def test_no_rf_record_still_rejects_real_field_mode_before_com_access(self):
        with self.assertRaises(SystemExit):
            arguments([
                '--rx-only', '--firmware-profile', FULL,
                '--allowed', '1,25', '--field', '--seconds', '3300',
                '--rf-scope', 'unverified user requested field',
            ])


if __name__ == '__main__':
    unittest.main()
