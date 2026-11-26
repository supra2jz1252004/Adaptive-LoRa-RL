from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import tempfile
import unittest
from Application.Baselines.protocol import Session, load_protocol, channel_tape, PairedRandom, paired_environment, validate_sessions
from Application.Baselines.evaluation import evaluate_session, select_best_fixed, compare
from Application.Baselines.fixed import FixedController
from Application.Baselines.rule_based import RuleController
from Application.Data_Pipeline.core import digest
from Application.Replay.archive import Phase2Archive
from Application.Replay.environment import ObservedReplay

ROOT=Path(__file__).resolve().parents[2]


class PairingTests(unittest.TestCase):
    def setUp(self):
        self.settings,_=load_protocol()
        self.session=Session('test_pair','TEST',501,'PAIR',('STRONG','WEAK','OUTAGE','RECOVERY'),20)

    def test_split_counts_unique_seeds(self):
        _,sessions=load_protocol()
        self.assertEqual([sum(s.split==split for s in sessions) for split in ('TRAIN','VALIDATION','TEST')],[12,6,12])
        self.assertEqual(len({s.seed for s in sessions}),30)

    def test_same_360_attempts_all_sensitivities(self):
        _,sessions=load_protocol()
        for s in sessions:
            self.assertEqual(s.attempts,360)
            for size in (5,10,20):self.assertEqual(len(s.schedule(size))*size,360)

    def test_regime_alignment_across_sizes(self):
        sequences=[tuple(r for r in self.session.schedule(size) for _ in range(size)) for size in (5,10,20)]
        self.assertEqual(sequences[0],sequences[1]);self.assertEqual(sequences[1],sequences[2])

    def test_duplicate_seed_rejected(self):
        with self.assertRaises(ValueError):validate_sessions([self.session,Session('other','TRAIN',501,'PAIR',('STRONG',),20)])

    def test_tape_deterministic_and_seed_specific(self):
        self.assertEqual(channel_tape(self.session),channel_tape(self.session))
        other=Session('other','TEST',502,'PAIR',self.session.regimes,20)
        self.assertNotEqual(channel_tape(self.session),channel_tape(other))

    def test_conditional_signal_draws_do_not_shift_success_randomness(self):
        tape=channel_tape(self.session);a=PairedRandom(tape);b=PairedRandom(tape)
        for _ in range(20):
            self.assertEqual(a.random(),b.random())
            a.gauss(-70,3);a.gauss(5,1.5)

    def test_standard_normals_shared_with_action_mean_transform(self):
        tape=((.5,1.25,-.5),);a=PairedRandom(tape);b=PairedRandom(tape)
        a.random();b.random()
        self.assertEqual(b.gauss(-70,3)-a.gauss(-77,3),7)
        self.assertEqual(a.gauss(5,1.5),b.gauss(5,1.5))

    def test_tape_exhaustion_and_invalid_draw_order(self):
        r=PairedRandom(((.5,0,0),))
        with self.assertRaises(ValueError):r.gauss(0,1)
        r.random();r.gauss(0,1)
        with self.assertRaises(ValueError):r.random()
        r.gauss(0,1)
        with self.assertRaises(ValueError):r.random()

    def test_actual_simulator_success_coupling(self):
        a,meta_a=paired_environment(self.session,10);b,meta_b=paired_environment(self.session,10)
        self.assertEqual(meta_a,meta_b)
        for _ in a.schedule:
            cheap=a.step(1);robust=b.step(63)
            for x,y in zip(cheap['attempts'],robust['attempts']):
                self.assertEqual(x['packet_id'],y['packet_id'])
                if x['evidence_type']=='DIRECT_RECEIVED':self.assertEqual(y['evidence_type'],'DIRECT_RECEIVED')

    def test_same_fixed_action_outcomes_across_window_sizes(self):
        masks=[]
        for size in (5,10,20):
            r=evaluate_session(self.session,size,FixedController(27),self.settings)
            masks.append(''.join(w['received_mask'] for w in r['windows']))
        self.assertEqual(masks[0],masks[1]);self.assertEqual(masks[1],masks[2])

    def test_future_scenario_does_not_change_prefix_decisions(self):
        a=evaluate_session(self.session,10,RuleController(),self.settings)
        other=Session('test_pair','TEST',501,'PAIR',('STRONG','WEAK','STRONG','MODERATE'),20)
        b=evaluate_session(other,10,RuleController(),self.settings)
        keys=('action_id','pdr','decision_reason','recommended_next_action','controller_input')
        self.assertEqual([{k:w[k] for k in keys} for w in a['windows'][:4]],[{k:w[k] for k in keys} for w in b['windows'][:4]])

    def test_every_result_and_input_provenance(self):
        r=evaluate_session(self.session,10,RuleController(),self.settings)
        for row in [r['summary'],r['pairing'],*r['windows'],*r['recovery']]:
            self.assertEqual(row['provenance'],'SIMULATED');self.assertEqual(row['notice'],'NOT PHYSICAL MEASUREMENT')
        self.assertTrue(all(w['controller_input']['provenance']=='SIMULATED' for w in r['windows']))

    def test_received_signal_lists_only_received_attempts(self):
        r=evaluate_session(self.session,10,FixedController(1),self.settings)
        for row in r['windows']:
            self.assertEqual(len(row['received_rssi_dbm']),row['received'])
            self.assertEqual(len(row['received_snr_db']),row['received'])
            if row['received']==0:self.assertIsNone(row['mean_rssi_dbm'])

    def test_terminal_fallback_is_recommendation_not_switch(self):
        s=Session('tail','TEST',1,'TAIL',('STRONG','OUTAGE'),20)
        r=evaluate_session(s,20,RuleController(),self.settings)
        self.assertTrue(r['windows'][-1]['terminal_recommendation_unapplied'])
        self.assertEqual(r['summary']['switches'],0)

    def test_switch_count_matches_applied_action_transitions(self):
        r=evaluate_session(self.session,10,RuleController(),self.settings)
        ids=[w['action_id'] for w in r['windows']]
        self.assertEqual(r['summary']['switches'],sum(a!=b for a,b in zip(ids,ids[1:])))

    def test_historical_counterfactual_still_unsupported(self):
        archive=Phase2Archive(ROOT);run=archive.windows()[0]['source_run_id'];env=ObservedReplay(archive,run)
        result=env.step_observed(63)
        self.assertEqual(result['status'],'UNSUPPORTED_COUNTERFACTUAL');self.assertIsNone(result['outcome']);self.assertIsNone(result['reward'])
        self.assertIsNone(env.step_observed()['reward']['value'])

    def test_invalid_protocol_options_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'config.json'
            for key,value in [('tuning_performed',True),('primary_window',5),('fixed_ids',[1]),('selection_order',[]),('high_cost_threshold',-1)]:
                settings=deepcopy(self.settings);settings[key]=value;p.write_text(json.dumps(settings),encoding='utf-8')
                with self.assertRaises(ValueError):load_protocol(p)


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings,_=load_protocol()
        cls.training=(Session('train_a','TRAIN',71,'SMALL',('STRONG','MODERATE','WEAK'),20),Session('train_b','TRAIN',72,'SMALL',('OUTAGE','RECOVERY','MODERATE'),20))
        cls.selection,cls.ranking,cls.evidence=select_best_fixed(cls.training,cls.settings)

    def test_all72_candidates_training_only(self):
        self.assertEqual(len(self.ranking),72);self.assertEqual(len(self.evidence),144)
        self.assertTrue(all(r['split']=='TRAIN' for r in self.evidence))
        self.assertEqual(set(self.selection.training_seeds),{71,72})

    def test_selection_rejects_heldout_input(self):
        for split in ('VALIDATION','TEST'):
            with self.assertRaises(ValueError):select_best_fixed([Session('x',split,99,'X',('STRONG',),20)],self.settings)

    def test_selection_frozen(self):
        with self.assertRaises(FrozenInstanceError):self.selection.action_id=1

    def test_selection_matches_predeclared_reliability_order(self):
        scores=[(-r['target_window_fraction'],-r['simulated_pdr'],r['outage_fraction'],r['mean_theoretical_airtime_ms'],r['candidate_id']) for r in self.ranking]
        self.assertEqual(scores,sorted(scores));self.assertEqual(self.selection.action_id,self.ranking[0]['candidate_id'])

    def test_selection_evidence_hash(self):
        self.assertEqual(self.selection.evidence_sha256,digest(self.evidence))

    def test_heldout_evaluation_cannot_update_selection(self):
        before=asdict(self.selection)
        sessions=[Session('heldout','TEST',88,'X',('STRONG','OUTAGE','RECOVERY'),20)]
        result=compare(sessions,self.settings,self.selection)
        self.assertEqual(asdict(self.selection),before)
        self.assertTrue(all(r['action_id']==self.selection.action_id for r in result['window_results'] if r['controller']=='BEST_FIXED_TRAIN_SELECTED'))

    def test_selection_frozen_across_sensitivity_sizes(self):
        c=self.selection.controller()
        for size in (5,10,20):
            s=Session('heldout','TEST',88,'X',('STRONG','WEAK'),20)
            r=evaluate_session(s,size,c,self.settings)
            self.assertTrue(all(w['action_id']==self.selection.action_id for w in r['windows']))

    def test_seed_overlap_with_training_rejected(self):
        with self.assertRaises(ValueError):compare([Session('leak','TEST',71,'X',('STRONG',),20)],self.settings,self.selection)

    def test_changed_protocol_cannot_reuse_selection(self):
        config=deepcopy(self.settings);config['rule']['bad_windows']=3
        with self.assertRaises(ValueError):compare(self.training,config,self.selection)
