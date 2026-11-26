import unittest
from Application.Communication.parser import PacketParser
from Application.Communication.scenarios import packet
from Application.Configuration_Control.catalog import by_id
from Application.Data_Collection.accounting import AttemptBoundary, RunTracker
from Application.Utilities.errors import AccountingError
from Application.Utilities.settings import Settings


class AccountingTests(unittest.TestCase):
    def setUp(self):
        self.t = RunTracker('test_session', Settings())
        self.parser = PacketParser()

    def accept(self, pid, at):
        return self.t.accept(self.parser.parse(packet(pid)), at)

    def start_anchored(self):
        self.accept(500,0)
        self.t.start(5.2,by_id(1))

    def end_boundary(self, pid):
        return AttemptBoundary(self.t.epoch.epoch_id,1,pid,'MOCK_GROUND_TRUTH')

    def test_existing_leading_loss_equation_and_gap(self):
        self.start_anchored()
        self.assertEqual(self.t.expected_first,503)
        self.accept(540,6)
        self.assertEqual(self.t.counts['leading_lost'],37)
        self.assertEqual(self.t.counts['received'],1)

    def test_prestart_guard_does_not_count_buffered_prestart_packets(self):
        self.start_anchored()
        self.assertEqual(self.accept(502,6)['disposition'],'PRESTART')
        self.assertEqual(self.t.counts['received'],0)
        self.accept(503,7)
        self.assertEqual(self.t.counts['inferred_lost'],0)

    def test_unannounced_tx_reset_before_first_reception_is_retained(self):
        self.start_anchored()
        result = self.accept(1,6)
        self.assertEqual(result['disposition'],'ACCEPTED')
        self.assertEqual(self.t.counts['received'],1)
        self.assertEqual(self.t.counts['inferred_lost'],0)
        self.assertIn('POSSIBLE_TX_RESET_BEFORE_FIRST_RECEPTION',self.t.run.flags)
        self.assertFalse(self.t.epoch.physical_boot_confirmed)

    def test_explicit_mock_tx_boot_reanchors(self):
        self.start_anchored()
        self.t.boundary('SIMULATED_TX_REBOOT',6,confirmed=True)
        self.accept(1,7)
        self.assertEqual(self.t.counts['received'],1)
        self.assertTrue(self.t.epoch.physical_boot_confirmed)

    def test_reset_before_first_is_retained_even_when_id_was_seen_before_start(self):
        self.accept(1,0)
        self.accept(500,1)
        self.t.start(6.2,by_id(1))
        self.assertEqual(self.accept(1,7)['disposition'],'ACCEPTED')
        self.assertEqual(self.t.counts['received'],1)
        self.assertIn('POSSIBLE_TX_RESET_BEFORE_FIRST_RECEPTION',self.t.run.flags)

    def test_nonadjacent_duplicates_do_not_create_false_resets(self):
        self.start_anchored()
        self.accept(504,6)
        self.accept(506,10)
        epoch = self.t.epoch.epoch_id
        self.assertEqual(self.accept(504,11)['disposition'],'DUPLICATE')
        self.assertEqual(self.t.epoch.epoch_id,epoch)
        self.assertEqual(self.t.counts['received'],2)
        self.assertEqual(self.t.counts['inferred_lost'],2)

    def test_unseen_out_of_order_or_reset_retained_with_uncertainty(self):
        self.start_anchored()
        self.accept(504,6)
        self.accept(499,7)
        self.assertIn('AMBIGUOUS_ID_DECREASE_RESET_REORDER_OR_WRAP',self.t.run.flags)
        self.assertEqual(self.t.counts['received'],2)

    def test_trailing_loss_from_explicit_mock_attempt_boundary(self):
        self.start_anchored()
        self.accept(504,6)
        summary = self.t.stop(12,self.end_boundary(507))
        self.assertEqual(summary['counts']['trailing_lost'],3)
        self.assertEqual(summary['counts']['inferred_lost'],4)
        self.assertEqual(summary['trailing_status'],'FINALIZED_FROM_EXPLICIT_MOCK_ATTEMPTS')
        self.assertFalse(summary['formal_evaluation_eligible'])

    def test_trailing_loss_without_tx_evidence_is_censored_not_fabricated(self):
        self.start_anchored()
        self.accept(504,6)
        summary = self.t.stop(100)
        self.assertEqual(summary['counts']['trailing_lost'],0)
        self.assertEqual(summary['trailing_status'],'UNKNOWN_CENSORED')
        self.assertFalse(summary['denominator_complete'])

    def test_fully_silent_anchored_run_is_finalized(self):
        self.start_anchored()
        summary = self.t.stop(12,self.end_boundary(505))
        self.assertEqual(summary['counts']['received'],0)
        self.assertEqual(summary['counts']['trailing_lost'],3)
        self.assertEqual(summary['recorded_attempt_pdr'],0)

    def test_fully_silent_unanchored_run_retains_unknown_summary(self):
        self.t.start(0,by_id(1))
        summary = self.t.stop(20)
        self.assertIsNone(summary['recorded_attempt_pdr'])
        self.assertEqual(summary['counts']['inferred_lost'],0)

    def test_stale_mismatched_and_high_sf_anchors_do_not_infer_leading(self):
        for config, start in [(by_id(1),11),(by_id(2),5),(by_id(63),5)]:
            with self.subTest(config=config,start=start):
                self.t = RunTracker('test',Settings())
                self.accept(500,0)
                self.t.start(start,config)
                self.assertIsNone(self.t.expected_first)

    def test_no_gap_across_disconnect_reconnect(self):
        self.start_anchored()
        self.accept(503,6)
        self.t.connection(False,7)
        with self.assertRaises(AccountingError): self.accept(504,8)
        self.t.connection(True,9)
        self.accept(600,10)
        self.assertEqual(self.t.counts['inferred_lost'],0)
        self.assertIn('SERIAL_OBSERVATION_GAP',self.t.run.flags)

    def test_gap_limit_prevents_unbounded_false_losses(self):
        self.start_anchored()
        self.accept(1000000,6)
        self.assertEqual(self.t.counts['inferred_lost'],0)
        self.assertIn('GAP_TOO_LARGE_DENOMINATOR_UNKNOWN',self.t.run.flags)

    def test_wrap_does_not_create_billions_of_lost_rows(self):
        self.accept(2**32-1,0)
        self.t.start(0,by_id(1))
        self.accept(0,2)
        self.assertEqual(self.t.counts['inferred_lost'],0)
        self.assertEqual(self.t.counts['received'],1)

    def test_boundary_epoch_mismatch_rejected(self):
        self.start_anchored()
        boundary = self.end_boundary(505)
        self.t.boundary('SIMULATED_TX_REBOOT',6,confirmed=True)
        with self.assertRaises(AccountingError): self.t.stop(10,boundary)

    def test_simulator_truth_cannot_finalize_live_loss(self):
        self.t = RunTracker('test',Settings(),evidence='LIVE_EXPLORATORY')
        self.start_anchored()
        with self.assertRaises(AccountingError): self.t.stop(10,self.end_boundary(505))

    def test_stop_boundary_before_received_id_rejected(self):
        self.start_anchored()
        self.accept(506,6)
        with self.assertRaises(AccountingError): self.t.stop(10,self.end_boundary(505))

    def test_closed_run_cannot_be_finalized_twice(self):
        self.t.start(0,by_id(1))
        self.t.stop(1)
        with self.assertRaises(AccountingError): self.t.stop(2)

    def test_nonmonotonic_and_nan_timestamps_rejected(self):
        self.accept(1,10)
        for at in [9,float('nan'),float('inf')]:
            with self.assertRaises(AccountingError): self.accept(2,at)

    def test_duplicate_cache_is_bounded(self):
        for n in range(5000): self.accept(n,n)
        self.assertEqual(len(self.t.seen),4096)
