"""Frozen-data regression and failure-path tests; no benchmark retraining or RF."""
import ast,copy,csv,io,json,math,tempfile,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from Application.Comparison import CONTROLLERS,BUILDS,Q_MODEL,DCTS_MODEL,UCB_MODEL,NOTICE
from Application.Comparison.integrity import ROOT,digest,json_bytes,read_json,checked_file,verify_document,load_config,source_hashes
from Application.Comparison.load_frozen import decode_row,evidence
from Application.Comparison.metrics import verify_window,distribution,switching_sensitivity
from Application.Comparison.paired_analysis import paired
from Application.Comparison.pareto import dominates
from Application.Comparison.publication import analysis,csv_bytes,atomic
from Application.Comparison.demo import render_summary,load_build
from Application.Comparison.guards import offline_guard


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Fail if analysis ever tries to regenerate results through prior training/evaluation.
        with ExitStack() as stack:
            for name in ['Application.Learning.q_training.train','Application.Learning.q_training.train_run',
                         'Application.Bandits.training.train','Application.Bandits.training.train_run',
                         'Application.Learning.q_evaluation.run_episode','Application.Bandits.evaluation.run_episode',
                         'Application.Learning.tapes.CachedEpisode.step']:
                stack.enter_context(patch(name,side_effect=AssertionError('Frozen analysis must not execute policies')))
            with offline_guard():cls.data,cls.tables,cls.docs=analysis()
        cls.primary=cls.tables['primary_comparison'];cls.by={r['controller']:r for r in cls.primary}
        cls.records=cls.tables['all_representative_sessions']

    def test_01_five_exact_builds(self):
        self.assertEqual(self.docs['input_integrity']['input_builds'],BUILDS)
        self.assertEqual(len(BUILDS),5)
    def test_02_selection_ids_unchanged(self):
        r=self.docs['input_integrity']
        self.assertEqual(r['q_selection_id'],'362f6fa061a6043b66d2377a')
        self.assertEqual(r['bandit_selection_id'],'45fb131886418df66e1bc5f7')
    def test_03_primary_models_unchanged(self):
        self.assertEqual([self.by[c]['source_model_id'] for c in CONTROLLERS[5:]],[Q_MODEL,DCTS_MODEL,UCB_MODEL])
    def test_04_preservation_all_previous_files(self):
        self.assertEqual(self.docs['preservation_check']['protected_prior_files_unchanged'],1868)
        self.assertEqual(self.docs['preservation_check']['archived_living_files'],9)
    def test_05_source_hash_set(self):
        h=source_hashes();self.assertIn('Application/Comparison/metrics.py',h)
        self.assertIn('Tests/Phase7/test_comparison.py',h)
        self.assertTrue(all(len(v)==64 for v in h.values()))
    def test_06_hash_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'f';p.write_bytes(b'original');checked_file(d,'f',digest(b'original'))
            p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'SHA256'):checked_file(d,'f',digest(b'original'))
    def test_07_missing_and_unsafe_paths_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ['missing','../outside']:
                with self.subTest(name=name),self.assertRaises(ValueError):checked_file(d,name,'0'*64)
    def test_08_model_identity_tampering_rejected(self):
        p={'value':1};doc={'payload':p,'payload_sha256':digest(p),'model_id':digest(p)[:24]}
        self.assertEqual(verify_document(doc,'model_id'),p);doc['payload']['value']=2
        with self.assertRaises(ValueError):verify_document(doc,'model_id')
    def test_09_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.json';p.write_text('{"a":1,"a":2}')
            with self.assertRaises(ValueError):read_json(p)
    def test_10_configuration_change_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'Configuration').mkdir();(root/'Documentation').mkdir()
            c=copy.deepcopy(self.data['config']);c['target']=.8
            (root/'Configuration/phase7.json').write_bytes(json_bytes(c))
            (root/'Documentation/Phase7_Predeclared_Analysis.json').write_bytes(json_bytes(self.data['declaration']))
            with self.assertRaises(ValueError):load_config(root)
    def test_11_exact_eight_controllers(self):self.assertEqual([r['controller'] for r in self.primary],list(CONTROLLERS))
    def test_12_exact_test_seeds(self):self.assertEqual(sorted(r['seed'] for r in self.data['sessions'].values()),list(range(3000,3012)))
    def test_13_primary_denominators(self):
        self.assertTrue(all((r['attempts'],r['windows'],r['independent_sessions'])==(4320,432,12) for r in self.primary))
    def test_14_exact_received_counts(self):self.assertEqual([r['received'] for r in self.primary],[2454,2773,2952,3009,2835,2772,2772,2502])
    def test_15_exact_target_counts(self):self.assertEqual([r['target_windows'] for r in self.primary],[155,215,240,244,213,215,209,159])
    def test_16_exact_zero_rx_counts(self):self.assertEqual([r['zero_rx_windows'] for r in self.primary],[90,81,77,74,77,82,81,86])
    def test_17_exact_applied_switches(self):self.assertEqual([r['switches'] for r in self.primary],[0,0,0,0,60,382,207,114])
    def test_18_pdr_and_target_are_ratios(self):
        for r in self.primary:self.assertEqual(r['pdr'],r['received']/4320);self.assertEqual(r['target_fraction'],r['target_windows']/432)
    def test_19_airtime_matches_frozen_reference(self):
        for r,v in zip(self.primary,[71.936,246.784,1810.432,2269.184,998.183111111,656.716444444,450.349925926,64.462814815]):self.assertAlmostEqual(r['mean_airtime_ms'],v,places=6)
    def test_20_reward_and_cost_summaries(self):
        for r in self.primary:
            self.assertAlmostEqual(r['cumulative_reward'],432*r['mean_reward'])
            self.assertAlmostEqual(r['normalized_cost'],r['mean_airtime_ms']/2269.184)
        self.assertAlmostEqual(self.by['PRIMARY_DCTS']['mean_reward'],-1.5570024744,places=8)
    def test_21_sessions_share_exact_tapes(self):
        for sid,h in self.data['tape_identities'].items():
            rows=[r for r in self.tables['per_session_comparison'] if r['session_id']==sid]
            self.assertEqual(len(rows),8);self.assertEqual({r['channel_sha256'] for r in rows},{h})
    def test_22_leading_zero_masks_preserved(self):
        self.assertEqual(decode_row({'received_mask':'0000010010','reward_version':'4.0'})['received_mask'],'0000010010')
        self.assertIsInstance(decode_row({'reward_version':'4.0'})['reward_version'],str)
    def test_23_historical_evidence_rejected(self):
        row=copy.deepcopy(self.data['primary'][0]['windows'][0]);row['provenance']='OBSERVED_HISTORICAL'
        with self.assertRaises(ValueError):evidence(row)
        with self.assertRaises(ValueError):verify_window(row)
    def test_24_training_split_rejected(self):
        row=copy.deepcopy(self.data['primary'][0]['windows'][0]);row['split']='TRAIN'
        with self.assertRaises(ValueError):evidence(row)
    def test_25_censored_window_rejected(self):
        row=copy.deepcopy(self.data['primary'][0]['windows'][0]);row['censored']=True
        with self.assertRaises(ValueError):verify_window(row)
    def test_26_window_metric_tamper_rejected(self):
        for key,value in [('pdr',-.1),('received',-1),('reward',999),('normalized_cost',999)]:
            row=copy.deepcopy(self.data['primary'][0]['windows'][0]);row[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):verify_window(row)
    def test_27_unknown_energy_remains_null(self):
        rows=[r for b in self.data['primary'] for r in b['windows'] if r['action']['tx_power_dbm'] in [10,14]]
        self.assertTrue(rows);self.assertTrue(all(r['estimated_radio_tx_energy_j_per_attempt'] is None for r in rows))
        self.assertTrue(all(r['measured_energy_j'] is None for r in self.primary))
    def test_28_fabricated_energy_rejected(self):
        row=copy.deepcopy(next(r for b in self.data['primary'] for r in b['windows'] if r['action']['tx_power_dbm']==10));row['estimated_radio_tx_energy_j_per_attempt']=1
        with self.assertRaises(ValueError):verify_window(row)
    def test_29_all_pairs_session_unit(self):
        self.assertEqual(len(self.tables['paired_differences']),28*12);self.assertEqual(len(self.tables['paired_summary']),28*6)
        self.assertTrue(all(r['n']==12 and not r['bootstrap'] for r in self.tables['paired_summary']))
    def test_30_paired_direction(self):
        r=next(r for r in self.tables['paired_summary'] if r['left']=='FIXED_ID_27' and r['right']=='PRIMARY_Q' and r['metric']=='pdr')
        self.assertAlmostEqual(r['mean'],1/4320);self.assertEqual(r['direction'],'LEFT_MINUS_RIGHT')
    def test_31_paired_missing_rejected(self):
        rows=[r for r in self.records if not (r['primary'] and r['controller']==CONTROLLERS[0] and r['seed']==3000)]
        with self.assertRaises(ValueError):paired(rows)
    def test_32_paired_duplicate_rejected(self):
        with self.assertRaises(ValueError):paired(self.records+[next(r for r in self.records if r['primary'])])
    def test_33_paired_identity_mismatch_rejected(self):
        for k,v in [('channel_sha256','wrong'),('seed',999),('attempts',359),('window_size',5)]:
            rows=copy.deepcopy(self.tables['per_session_comparison']);rows[0][k]=v
            with self.subTest(key=k),self.assertRaises(ValueError):paired(rows)
    def test_34_sample_sd_and_null_statistics(self):
        self.assertEqual(distribution([1,2,3])['sd'],1);self.assertIsNone(distribution([None])['mean'])
        with self.assertRaises(ValueError):distribution([float('nan')])
    def test_35_pareto_direction(self):self.assertTrue(dominates({'a':2,'b':1},{'a':1,'b':2},{'a':'max','b':'min'}))
    def test_36_pareto_ties(self):self.assertFalse(dominates({'a':1},{'a':1},{'a':'max'}))
    def test_37_pareto_mixed_tradeoff(self):self.assertFalse(dominates({'a':2,'b':2},{'a':1,'b':1},{'a':'max','b':'min'}))
    def test_38_pareto_tolerance(self):self.assertFalse(dominates({'a':1+1e-13},{'a':1},{'a':'max'}))
    def test_39_pareto_invalid_objectives(self):
        for obj in [{},{'a':'other'}]:
            with self.assertRaises(ValueError):dominates({'a':1},{'a':2},obj)
        for v in [None,float('nan'),float('inf')]:
            with self.assertRaises(ValueError):dominates({'a':v},{'a':2},{'a':'min'})
    def test_40_named_frontiers(self):
        f=self.docs['summary']['pareto_frontiers']
        self.assertEqual(set(f['PDR_AIRTIME']),{'DCUCB','FIXED_ID_27','RULE_HYSTERESIS_V1','FIXED_ID_63','BEST_FIXED_TRAIN_SELECTED_66'})
        self.assertEqual(f['PDR_SWITCHING'],['BEST_FIXED_TRAIN_SELECTED_66'])
        self.assertNotIn('RULE_HYSTERESIS_V1',f['TARGET_AIRTIME'])
    def test_41_dcts_visited_vs_supported(self):
        d=self.docs['dcts_feasibility_audit'];self.assertEqual((d['contexts_ever_updated'],d['cells_ever_updated'],d['feasible_cells']),(9,198,0))
    def test_42_dcts_global_mass(self):
        d=self.docs['dcts_feasibility_audit'];self.assertAlmostEqual(d['effective_evidence_total'],50)
        self.assertEqual(d['lifetime_updates'],16800);self.assertLess(d['effective_evidence']['median'],.001)
    def test_43_dcts_exact_fallback_counts(self):
        self.assertEqual(self.docs['dcts_feasibility_audit']['decision_counts'],{'CHEAPEST_RELIABILITY_FEASIBLE':0,'NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN':417,'NO_LEARNED_EVIDENCE_CHEAPEST':3})
    def test_44_discount_age_algebra(self):
        d=self.docs['dcts_feasibility_audit'];self.assertAlmostEqual(d['evidence_survival_by_age']['100'],.98**100)
        self.assertAlmostEqual(.98**d['evidence_half_life_train_decisions'],.5)
    def test_45_posterior_gate_not_confidence(self):
        d=self.docs['dcts_feasibility_audit'];self.assertFalse(d['gate_is_statistical_lower_confidence_bound'])
        self.assertLess(d['posterior_mean']['maximum'],.9);self.assertEqual((1+8)/(2+8),.9)
    def test_46_ucb_narrow_coverage(self):
        d=self.docs['ucb_diagnosis'];self.assertEqual((d['contexts_ever_updated'],d['cells_ever_updated'],d['feasible_cells']),(9,15,0))
        self.assertEqual(self.docs['summary']['lowest_airtime'],'DCUCB')
    def test_47_q_sparse_coverage(self):
        q=self.docs['q_diagnosis'];self.assertEqual((q['states_visited'],q['state_action_cells_visited'],q['unvisited_cells']),(198,3937,2975))
        self.assertAlmostEqual(q['unvisited_fraction'],2975/6912)
    def test_48_q_zero_preferences(self):
        q=self.docs['q_diagnosis'];self.assertEqual((q['decisions'],q['chosen_unvisited_cells'],q['chosen_unvisited_zero_over_negative']),(420,4,3))
        self.assertFalse(q['hysteresis_or_switch_penalty'])
    def test_49_q_switches_exceed_rule(self):
        self.assertEqual(self.by['PRIMARY_Q']['switches'],382);self.assertEqual(self.by['RULE_HYSTERESIS_V1']['switches'],60)
        self.assertEqual(sum(r['decision_count'] for r in self.tables['per_session_comparison'] if r['controller']=='PRIMARY_Q'),420)
    def test_50_primary_gamma_not_reselected(self):self.assertEqual((self.by['PRIMARY_Q']['gamma'],self.by['PRIMARY_Q']['epoch'],self.by['PRIMARY_Q']['learner_seed']),(.5,80,6103))
    def test_51_primary_lambda_not_promoted(self):
        self.assertEqual(self.by['PRIMARY_DCTS']['discount'],.98)
        self.assertEqual({r['discount'] for r in self.tables['lambda_sensitivity']},{.95,.98,1.0})
        self.assertEqual(sum(r['primary'] for r in self.tables['lambda_sensitivity']),1)
    def test_52_gamma_sensitivities_preserved(self):self.assertEqual({r['gamma'] for r in self.tables['gamma_sensitivity']},{0,.5,.9})
    def test_53_window_denominators(self):
        for r in self.tables['window_sensitivity']:self.assertEqual(r['windows'],4320//r['window_size'])
        self.assertEqual(len(self.records),312)
    def test_54_missing_ucb_windows_explicit(self):
        self.assertEqual([r['window_size'] for r in self.tables['sensitivity_availability']],[5,20])
        self.assertTrue(all(r['replacement'] is None for r in self.tables['sensitivity_availability']))
    def test_55_hypothetical_switch_arithmetic(self):
        for r in self.tables['switching_sensitivity']:
            self.assertAlmostEqual(r['hypothetical_overhead_per_attempt_ms'],r['penalty_per_switch_ms']*r['applied_switches']/4320)
            self.assertTrue(r['original_reward_unchanged']);self.assertIsNone(r['measured_overhead_ms'])
    def test_56_zero_switch_penalty_preserves_toa(self):
        for r in self.tables['switching_sensitivity']:
            if r['penalty_per_switch_ms']==0:self.assertEqual(r['original_mean_airtime_ms'],r['airtime_plus_hypothetical_overhead_ms_per_attempt'])
    def test_57_outages_retained(self):
        rows=[r for r in self.tables['regime_comparison'] if r['regime']=='OUTAGE']
        self.assertEqual(len(rows),8);self.assertTrue(all(r['attempts']==720 and r['received']==0 and r['zero_rx_windows']==72 for r in rows))
    def test_58_nonoutage_is_separate_diagnostic(self):
        rows=[r for r in self.tables['regime_comparison'] if r['regime']=='NON_OUTAGE_DIAGNOSTIC']
        self.assertTrue(all(r['attempts']==3600 and r['diagnostic_only'] and r['primary_outages_retained'] for r in rows))
        self.assertTrue(all(r['attempts']==4320 for r in self.primary))
    def test_59_regime_pooled_counts_reconcile(self):
        for c,p in self.by.items():
            rows=[r for r in self.tables['regime_comparison'] if r['controller']==c and r['regime']!='NON_OUTAGE_DIAGNOSTIC']
            self.assertEqual(sum(r['received'] for r in rows),p['received']);self.assertEqual(sum(r['target_windows'] for r in rows),p['target_windows'])
    def test_60_recovery_censoring_preserved(self):
        self.assertEqual([r['post_outage_censored'] for r in self.primary],[2,0,0,0,0,0,0,1])
        for r in self.primary:self.assertEqual(r['post_outage_recovered']+r['post_outage_censored'],12)
    def test_61_recovery_attempts_scale_with_window(self):
        for r in self.tables['window_sensitivity']:self.assertAlmostEqual(r['post_outage_recovery_attempts_conditional_mean'],r['window_size']*r['post_outage_recovery_windows_conditional_mean'])
    def test_62_no_universal_or_physical_winner(self):
        r=self.docs['preliminary_recommendation'];self.assertEqual(r['conclusion'],'NO RELIABILITY-QUALIFIED WINNER')
        self.assertIsNone(r['universal_algorithm_winner']);self.assertIsNone(r['physical_winner'])
    def test_63_all_twelve_physical_blockers_open(self):
        r=self.docs['algorithm_readiness'];self.assertEqual(len(r['physical_blockers']),12)
        self.assertTrue(all(b['status']=='OPEN' for b in r['physical_blockers']))
    def test_64_readiness_levels_separate(self):
        for r in self.docs['algorithm_readiness']['controllers']:
            self.assertTrue(r['ready_for_offline_demo']);self.assertFalse(r['ready_for_real_receiver_data']);self.assertFalse(r['autonomous_switching_approved']);self.assertFalse(r['reliability_qualified'])
    def test_65_demo_discloses_evidence_and_limits(self):
        s=render_summary(self.docs['summary'],'test')
        for v in [*CONTROLLERS,NOTICE,'NO PHYSICALLY VALIDATED ALGORITHM WINNER','NO RELIABILITY-QUALIFIED WINNER','STOP FOR REVIEW','TEST was examined']:self.assertIn(v,s)
    def test_66_demo_rejects_missing_controller(self):
        s=copy.deepcopy(self.docs['summary']);s['primary'].pop()
        with self.assertRaises(ValueError):render_summary(s,'test')
    def test_67_all_tables_label_simulated(self):
        for rows in self.tables.values():
            for r in rows:self.assertEqual(r['notice'],NOTICE);self.assertFalse(r['physical_reliability_guarantee'])
    def test_68_analysis_imports_no_execution_modules(self):
        for p in (ROOT/'Application/Comparison').glob('*.py'):
            tree=ast.parse(p.read_text(encoding='utf-8'))
            for n in ast.walk(tree):
                if isinstance(n,ast.ImportFrom):self.assertFalse((n.module or '').startswith(('Application.Learning','Application.Bandits','Application.Simulation','subprocess')))
                if isinstance(n,ast.Import):self.assertFalse(any(a.name in ('subprocess','esptool') for a in n.names))
    def test_69_guard_blocks_open_and_enumeration_before_device_access(self):
        import serial,serial.tools.list_ports
        for action in [lambda:serial.Serial.open(None),lambda:serial.tools.list_ports.comports(),lambda:serial.tools.list_ports.grep('anything')]:
            with self.subTest(action=action),self.assertRaises(AssertionError):
                with offline_guard():action()
    def test_70_guard_records_swallowed_violation(self):
        import serial.tools.list_ports
        with self.assertRaisesRegex(AssertionError,'recorded'):
            with offline_guard():
                try:serial.tools.list_ports.comports()
                except AssertionError:pass
    def test_71_atomic_immutable_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'result.json';atomic(p,b'original');atomic(p,b'original')
            with self.assertRaises(ValueError):atomic(p,b'new')
            self.assertEqual(p.read_bytes(),b'original');self.assertEqual(len(list(Path(d).iterdir())),1)
    def test_72_csv_roundtrip_preserves_null_and_labels(self):
        rows=list(csv.DictReader(io.StringIO(csv_bytes(self.primary).decode())))
        self.assertEqual(len(rows),8);self.assertEqual(rows[0]['measured_energy_j'],'');self.assertEqual(rows[0]['notice'],NOTICE)
    def test_73_no_new_benchmark_or_historical_scoring(self):
        for k in ['training','new_simulations','hardware_access','historical_counterfactual_scoring','autonomous_switching','phase8_started']:self.assertFalse(self.docs['summary'][k])
        self.assertTrue(self.docs['simulation_limitations']['test_reused_across_phases'])
    def test_74_demo_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'Results/Phase7';p.mkdir(parents=True);(p/'ACTIVE.json').write_text('{"build_id":"000000000000000000000000"}')
            with self.assertRaisesRegex(ValueError,'Invalid build ID'):load_build(d,'../../../outside')

if __name__=='__main__':unittest.main()
