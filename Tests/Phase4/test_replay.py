from copy import deepcopy
import io
from pathlib import Path
import unittest
from unittest.mock import patch
from Application.Replay.archive import Phase2Archive, ArchiveError, decode_csv
from Application.Replay.environment import ObservedReplay, RecordedReplay
from Application.Environment.demo import main, display

ROOT = Path(__file__).resolve().parents[2]


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Phase2Archive(ROOT)
        cls.run_id = cls.archive.windows()[0]['source_run_id']

    def env(self, **kw):
        return ObservedReplay(self.archive, self.run_id, **kw)

    def test_all_window_sizes_conserve_chronology(self):
        expected = [r['record_id'] for r in self.archive.table('attempt_evidence', 'HISTORICAL') if r['window_admissible']]
        for size, complete, partial in [(5,335,26),(10,160,34),(20,69,35)]:
            windows = self.archive.windows(size)
            self.assertEqual([i for w in windows for i in w['attempt_ids']], expected)
            self.assertEqual(sum(w['complete'] for w in windows), complete)
            self.assertEqual(sum(not w['complete'] for w in windows), partial)

    def test_replays_all_44_runs(self):
        runs = self.archive.table('run', 'HISTORICAL')
        self.assertEqual(len(runs), 44)
        for size in (5,10,20):
            count = 0
            for run in runs:
                env = ObservedReplay(self.archive, run['source_run_id'], size=size)
                while not env.done:
                    if env.boundary_pending:
                        env.advance_boundary()
                    result = env.step_observed()
                    self.assertEqual(result['outcome'], dict(provenance='OBSERVED_REPLAY', **self.archive.windows(size, run_id=run['source_run_id'])[env.index-1]))
                    count += 1
            self.assertEqual(count, len(self.archive.windows(size)))

    def test_exact_action_identity(self):
        env = self.env()
        identifier = env.observed_action()['catalog_id']
        self.assertEqual(env.step_observed(identifier)['action']['catalog_id'], identifier)

    def test_counterfactual_does_not_advance(self):
        env = self.env(); before = env.current_state()
        result = env.step_observed(72)
        self.assertEqual(result['status'], 'UNSUPPORTED_COUNTERFACTUAL')
        self.assertIsNone(result['outcome']); self.assertIsNone(result['reward'])
        self.assertEqual(env.index, 0); self.assertEqual(env.current_state(), before)

    def test_invalid_action_is_not_substituted(self):
        for identifier in (True, 0, 73, '1'):
            with self.assertRaises(ValueError): self.env().step_observed(identifier)

    def test_reset_is_deterministic(self):
        env = self.env(); first = env.step_observed(); env.reset()
        self.assertEqual(first, env.step_observed())

    def test_end_of_run_is_stable(self):
        env = self.env()
        while not env.done:
            if env.boundary_pending: env.advance_boundary()
            env.step_observed()
        self.assertEqual(env.step_observed(), env.step_observed())
        self.assertEqual(env.step_observed()['status'], 'END_OF_RUN')

    def test_unknown_intervals_remain_nonattempts(self):
        rows = self.archive.table('attempt_evidence', 'HISTORICAL')
        unknown = [r for r in rows if r['evidence_type']=='UNKNOWN_CENSORED']
        self.assertEqual(len(unknown), 89)
        self.assertTrue(all(not r['is_attempt'] and not r['window_admissible'] for r in unknown))
        self.assertEqual(sum(r['is_attempt'] for r in rows), 1752)

    def test_missed_signals_remain_null(self):
        missed = [r for r in self.archive.table('attempt_evidence') if r['is_attempt'] and r['evidence_type']!='DIRECT_RECEIVED']
        self.assertTrue(all(r['rssi_dbm'] is None and r['snr_db'] is None for r in missed))

    def test_pilot_evidence_retained_without_windows(self):
        pilots = [r for r in self.archive.table('run_quality','HISTORICAL') if r['status']=='QUARANTINE_PILOT']
        self.assertEqual(len(pilots), 7)
        counts = []
        for pilot in pilots:
            env = ObservedReplay(self.archive, pilot['source_run_id'])
            self.assertTrue(env.done)
            self.assertIsNotNone(env.get_provenance()['quality'][0]['quarantine_source'])
            counts.extend(r for r in env.iter_evidence() if r['record']['is_attempt'])
        self.assertEqual(len(counts),20)
        self.assertTrue(all(r['record']['quarantined'] for r in counts))

    def test_partial_windows_keep_flags(self):
        for size in (5,10,20):
            for w in self.archive.windows(size):
                if not w['complete']:
                    self.assertLess(w['attempts'],size)
                    self.assertEqual(w['partial_reason'],'SAFE_SEGMENT_ENDED')

    def test_mixed_location_boundary_clears_history(self):
        run = next(r for r in self.archive.table('run_quality','HISTORICAL') if r['status']=='MIXED_LOCATION')
        env = ObservedReplay(self.archive,run['source_run_id'])
        while not env.boundary_pending: env.step_observed()
        self.assertEqual(env.step_observed()['status'],'BOUNDARY')
        self.assertIsNone(env.step_observed()['outcome'])
        state = env.advance_boundary()
        self.assertIsNone(state['recent_pdr']); self.assertEqual(state['current_loss_burst'],0)
        self.assertNotIn('floor',state); self.assertNotIn('place',state)

    def test_recorded_mock_session_stays_simulated(self):
        run = self.archive.table('run','SIMULATED')[0]
        with self.assertRaises(ValueError): ObservedReplay(self.archive,run['source_run_id'])
        env = RecordedReplay(self.archive,run['source_run_id'],domain='SIMULATED')
        result = env.step_observed()
        self.assertEqual(result['provenance'],'SIMULATED')
        self.assertEqual(result['reward']['provenance'],'SIMULATED')

    def test_recorded_config_and_reset_boundaries(self):
        run = self.archive.table('run','SIMULATED')[0]
        env = RecordedReplay(self.archive,run['source_run_id'],domain='SIMULATED')
        segments=[]
        while not env.done:
            if env.boundary_pending:
                env.advance_boundary(); self.assertIsNone(env.current_state()['recent_pdr'])
            result=env.step_observed(); segments.append(result['outcome']['segment_id'])
            self.assertEqual(len({r['config_id'] for r in result['attempts']}),1)
        self.assertGreater(len(set(segments)),1)
        reasons=[b['reason'] for b in env.get_provenance()['boundaries']]
        self.assertTrue(any('REBOOT' in r for r in reasons))

    def test_wrong_session_rejected(self):
        with self.assertRaises(ValueError): self.env(session_id='unrelated')

    def test_outcomes_cannot_mutate_archive(self):
        env=self.env(); first=env.step_observed(); first['attempts'][0]['rssi_dbm']=100
        env.reset(); self.assertNotEqual(env.step_observed()['attempts'][0]['rssi_dbm'],100)

    def test_state_before_does_not_contain_next_outcome(self):
        env=self.env(); before=env.current_state(); next_meta=env.get_window()
        self.assertIsNone(before['recent_pdr']); self.assertIsNone(before['rssi']['mean'])
        self.assertNotIn('pdr_observed',next_meta); self.assertNotIn('attempt_ids',next_meta)
        first=env.step_observed()
        self.assertEqual(first['state_before'],before)
        self.assertEqual(env.current_state()['source_window_id'],first['outcome']['window_id'])

    def test_future_mutation_cannot_affect_earlier_state(self):
        env=self.env(); first=env.step_observed(); original=env.current_state()
        self.assertGreater(len(env._windows),1)
        env._windows[1]['pdr_observed']=0.123
        env._windows[1]['mean_rssi']=-160
        self.assertEqual(env.current_state(),original)

    def test_historical_age_unsupported(self):
        self.assertIsNone(self.env().step_observed()['state_after']['age_since_last_reception_s'])

    def test_historical_censored_reward_withheld(self):
        result=self.env().step_observed()
        self.assertIsNone(result['reward']['value'])
        self.assertEqual(result['reward']['status'],'CENSORED_OR_UNKNOWN')

    def test_grouped_splits_remain_unassigned(self):
        rows=self.archive.table('split_metadata')
        self.assertEqual(len({r['group_run'] for r in rows}),45)
        self.assertTrue(all(r['assignment']=='UNASSIGNED' for r in rows))

    def test_hash_tamper_rejected(self):
        archive=Phase2Archive.__new__(Phase2Archive)
        archive.root=ROOT; archive.inputs={}; archive._bytes={}
        with self.assertRaises(ArchiveError): archive._read('Configuration/phase4.json','0'*64)

    def test_input_escape_rejected(self):
        archive=Phase2Archive.__new__(Phase2Archive); archive.root=ROOT
        with self.assertRaises(ArchiveError): archive._read('../outside','0'*64)

    def test_bad_schema_rejected(self):
        with self.assertRaises(ArchiveError): decode_csv(b'wrong\n1\n','decision_window')

    def test_offline_demo_visible_labels(self):
        out=io.StringIO()
        with patch('sys.stdout',out): self.assertEqual(main(['--limit','1']),0)
        self.assertIn('OBSERVED HISTORICAL',out.getvalue())
        self.assertIn('CENSORED_OR_UNKNOWN',out.getvalue())

    def test_no_automatic_boundary_acknowledgement(self):
        with self.assertRaises(ValueError): self.env().advance_boundary()

    def test_unsupported_window_size(self):
        for size in (True,0,15):
            with self.assertRaises(ValueError): self.env(size=size)
