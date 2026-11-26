from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from Application.Baselines.metrics import summarize_session, recovery_events, distribution, aggregate
from Application.Baselines.evaluation import evaluate_session, paired_differences
from Application.Baselines.protocol import Session, load_protocol
from Application.Baselines.fixed import FixedController
from Application.Baselines.rule_based import RuleController
from Application.Baselines.publication import save, integrity, checked_test_summary, csv_bytes
from Application.Baselines.demo import load_build, render
from Application.Baselines import labels

ROOT=Path(__file__).resolve().parents[2]


def fixture():
    rows=[]
    for i,(action,rx,regime,cost,toa) in enumerate([(1,10,'STRONG',.1,.071936),(1,8,'MODERATE',.1,.071936),
             (27,0,'OUTAGE',.2,.246784),(63,0,'OUTAGE',.8,1.810432),(63,10,'RECOVERY',.8,1.810432),(63,10,'RECOVERY',.8,1.810432)],1):
        rows.append(dict(**labels(),session_id='toy',split='TEST',seed=1,scenario='TOY',controller='RULE_HYSTERESIS_V1',
            window_size=10,window_index=i,regime=regime,action_id=action,attempts=10,received=rx,
            complete=True,censored=False,meets_target=rx>=9,outage=rx==0,received_mask='1'*rx+'0'*(10-rx),
            total_theoretical_airtime_s=10*toa,normalized_cost=cost,
            reward=1-cost if rx>=9 else -1-4*((.9-rx/10)/.9)-cost,
            synthetic_duration_s=20,estimated_radio_tx_energy_j_per_attempt=None if action==1 else .2,
            switch_applied_after=i in (2,3),decision_reason={2:'ESCALATE',3:'FALLBACK',4:'FALLBACK_HOLD'}.get(i,'HOLD')))
    return rows


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.rows=fixture();self.events=recovery_events(self.rows);self.m=summarize_session(self.rows,self.events)

    def test_attempts_received_pdr_and_target_counts(self):
        self.assertEqual((self.m['attempted_packets'],self.m['received_packets']),(60,38))
        self.assertAlmostEqual(self.m['simulated_pdr'],38/60)
        self.assertEqual((self.m['target_windows'],self.m['below_target_windows'],self.m['target_window_fraction']),(3,3,.5))

    def test_outage_and_packet_loss_runs(self):
        self.assertEqual((self.m['outage_windows'],self.m['max_consecutive_outage_windows']),(2,2))
        self.assertEqual(self.m['max_consecutive_lost_packets'],22)

    def test_airtime_includes_failed_attempts(self):
        self.assertAlmostEqual(self.m['total_theoretical_airtime_s'],58.21952)
        self.assertAlmostEqual(self.m['mean_theoretical_airtime_ms'],58.21952/60*1000)

    def test_reward_mean_and_total(self):
        expected=.9+(-1-4/9-.1)-5.2-5.8+.2+.2
        self.assertAlmostEqual(self.m['cumulative_reward'],expected)
        self.assertAlmostEqual(self.m['mean_reward'],expected/6)

    def test_cost_is_attempt_weighted(self):
        self.assertAlmostEqual(self.m['normalized_cost_mean'],(2*.1+.2+3*.8)/6)

    def test_switch_escalation_fallback_counts(self):
        self.assertEqual((self.m['switches'],self.m['escalations'],self.m['fallbacks'],self.m['downshifts']),(2,1,1,0))
        self.assertEqual(self.m['fallback_triggers'],2)

    def test_occupancy_conserves_attempts(self):
        self.assertEqual(self.m['occupancy_attempts'],{'1':20,'27':10,'63':30})
        self.assertEqual(sum(self.m['occupancy_attempts'].values()),60)

    def test_high_cost_time_and_attempts(self):
        self.assertEqual(self.m['high_cost_attempt_fraction'],.5)
        self.assertEqual(self.m['high_cost_synthetic_seconds'],60)
        self.assertEqual(self.m['high_cost_synthetic_time_fraction'],.5)

    def test_unknown_energy_keeps_total_unknown(self):
        self.assertEqual(self.m['unknown_energy_attempts'],20)
        self.assertIsNone(self.m['estimated_energy_total_j']);self.assertIsNone(self.m['measured_energy_j'])
        self.assertEqual(self.m['estimated_energy_known_component_j'],8)

    def test_switch_overhead_unknown(self):
        self.assertIsNone(self.m['switching_overhead_s']);self.assertIsNone(self.m['switching_energy_j'])

    def test_recovery_two_windows_and_censored_degradation(self):
        self.assertEqual(self.m['post_outage_recovery_windows_mean'],2)
        self.assertEqual(self.m['post_outage_recovery_attempts_mean'],20)
        self.assertEqual((self.m['degradation_events'],self.m['degradation_recovered'],self.m['degradation_censored']),(2,0,2))
        self.assertIsNone(self.m['degradation_recovery_windows_mean'])

    def test_one_success_at_tail_is_not_recovered(self):
        events=recovery_events(self.rows[:-1])
        last=events[-1];self.assertTrue(last['right_censored']);self.assertIsNone(last['recovery_windows'])

    def test_filtered_regime_gaps_do_not_bridge_losses(self):
        rows=[deepcopy(self.rows[2]),deepcopy(self.rows[3])];rows[1]['window_index']=8
        m=summarize_session(rows)
        self.assertEqual(m['max_consecutive_lost_packets'],10);self.assertEqual(m['max_consecutive_outage_windows'],1)

    def test_historical_metrics_prohibited(self):
        for field,value in [('provenance','OBSERVED_REPLAY'),('censored',True),('complete',False)]:
            rows=deepcopy(self.rows);rows[0][field]=value
            with self.assertRaises(ValueError):summarize_session(rows)

    def test_session_distribution_not_packet_pseudoreplication(self):
        d=distribution([1,2,3,None])
        self.assertEqual((d['n'],d['mean'],d['median'],d['sd'],d['minimum'],d['maximum']),(3,2,2,1,1,3))

    def test_single_session_sd_is_undefined(self):
        self.assertIsNone(distribution([1])['sd']);self.assertIsNone(distribution([])['mean'])

    def test_aggregate_session_counts_and_unknown_energy(self):
        rows=[dict(self.m,controller='x',window_size=10,split='TEST'),dict(self.m,controller='x',window_size=10,split='TEST')]
        a=aggregate(rows,('split','window_size','controller'))[0]
        self.assertEqual(a['independent_sessions'],2);self.assertEqual(a['attempted_packets_total'],120)
        self.assertEqual(a['simulated_pdr_n'],2);self.assertIsNone(a['energy_total_j'])

    def test_pairing_mismatch_rejected(self):
        a=dict(self.m,session_id='same',window_size=10,controller='RULE_HYSTERESIS_V1',channel_sha256='a')
        b=dict(a,controller='FIXED_ID_1',channel_sha256='b')
        with self.assertRaises(ValueError):paired_differences([a,b])

    def test_paired_differences_are_rule_minus_fixed(self):
        base=dict(self.m,session_id='same',window_size=10,split='TEST',scenario='TOY',seed=1,channel_sha256='same')
        a=dict(base,controller='RULE_HYSTERESIS_V1',simulated_pdr=.7)
        b=dict(base,controller='FIXED_ID_1',simulated_pdr=.5)
        rows,stats=paired_differences([a,b])
        self.assertAlmostEqual(rows[0]['simulated_pdr_difference'],.2)
        self.assertEqual(stats[0]['paired_sessions'],1)


class PublicationTests(unittest.TestCase):
    def test_existing_build_verified_without_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            a=save(root,{'data.json':b'{}'},{'seed':1});b=save(root,{'data.json':b'{}'},{'seed':1})
            self.assertEqual(a[0],b[0]);self.assertEqual(b[2],'VERIFIED_EXISTING')

    def test_tamper_and_extra_artifacts_refused(self):
        with tempfile.TemporaryDirectory() as root:
            _,dest,_=save(root,{'data.json':b'{}'},{'seed':1})
            (dest/'data.json').write_bytes(b'TAMPER')
            with self.assertRaises(ValueError):save(root,{'data.json':b'{}'},{'seed':1})
            self.assertEqual((dest/'data.json').read_bytes(),b'TAMPER')

    def test_invalid_artifact_paths_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ('../data','sub/data','sub\\data','manifest.json'):
                with self.assertRaises(ValueError):save(root,{name:b'{}'},{})

    def test_changed_source_metadata_creates_new_build_preserves_pointer(self):
        with tempfile.TemporaryDirectory() as root:
            a=save(root,{'data.json':b'{}'},{'version':'a'});b=save(root,{'data.json':b'{}'},{'version':'b'})
            self.assertNotEqual(a[0],b[0]);self.assertTrue(a[1].is_dir())
            self.assertEqual(json.loads((Path(root)/'Results/Phase5/ACTIVE.json').read_text())['build_id'],a[0])

    def test_build_loader_checks_artifact_hash(self):
        with tempfile.TemporaryDirectory() as root:
            _,dest,_=save(root,{'data.json':b'{}'},{'seed':1})
            self.assertEqual(load_build(root)[0],dest)
            (dest/'data.json').write_bytes(b'changed')
            with self.assertRaises(ValueError):load_build(root)

    def test_demo_build_path_escape_rejected(self):
        with self.assertRaises(ValueError):load_build(ROOT,'../Phase4')

    def test_prior_974_files_unchanged(self):
        self.assertEqual(integrity(ROOT)['prior_files_preserved'],974)

    def test_failed_or_stale_tests_cannot_publish(self):
        with self.assertRaises(ValueError):checked_test_summary({'success':False},ROOT)
        with self.assertRaises(ValueError):checked_test_summary({'success':True,'source_sha256':{}},ROOT)

    def test_demo_renders_saved_paired_results(self):
        settings,_=load_protocol();session=Session('demo','TEST',42,'DEMO',('STRONG','OUTAGE','RECOVERY'),20)
        results=[evaluate_session(session,10,c,settings) for c in [FixedController(1),FixedController(27),FixedController(63),FixedController(66,'BEST_FIXED_TRAIN_SELECTED'),RuleController()]]
        artifacts={'window_results.csv':csv_bytes([w for r in results for w in r['windows']]),'session_summary.csv':csv_bytes([r['summary'] for r in results])}
        with tempfile.TemporaryDirectory() as root:
            save(root,artifacts,{})
            text=render(root,limit=6)
            for phrase in ('SIMULATED','NOT PHYSICAL MEASUREMENT','OUTAGE','RECOVERY','FALLBACK','BEST_FIXED_TRAIN_SELECTED','STOP FOR REVIEW'):
                self.assertIn(phrase,text)

    def test_csv_null_is_blank_not_zero(self):
        data=csv_bytes([{'provenance':'SIMULATED','unknown_energy':None}]).decode('utf-8')
        self.assertIn('SIMULATED,\r\n',data)

    def test_terminal_recommendation_visibly_unapplied(self):
        settings,_=load_protocol();session=Session('tail','TEST',1,'TAIL',('STRONG','OUTAGE'),20)
        results=[evaluate_session(session,20,c,settings) for c in (FixedController(1),RuleController())]
        with tempfile.TemporaryDirectory() as root:
            save(root,{'window_results.csv':csv_bytes([w for r in results for w in r['windows']]),
                       'session_summary.csv':csv_bytes([r['summary'] for r in results])},{})
            self.assertIn('terminal recommendation; NOT APPLIED',render(root,size=20,limit=2))
