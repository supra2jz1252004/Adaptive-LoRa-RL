import inspect
import math
import unittest
from dataclasses import FrozenInstanceError,replace
from Application.Configuration_Control.catalog import by_id,CATALOG,PROVISIONAL_CORE_IDS,PROVISIONAL_CONTRAST_IDS
from Application.Learning import ACTION_IDS
from Application.Learning.q_state import encode,decode,pdr_bin,burst_bin,Observation,action_index,state_definition,action_mask
from Application.Learning.q_learning import QLearner,FrozenQ,epsilon_at,coverage,modeled_costs

class StateTests(unittest.TestCase):
    def test_existing_exact_pdr_boundaries(self):
        for value,expected in [(0,0),(.499999,0),(.5,1),(.8,1),(.899999,1),(.9,2),(.999999,2),(1,3)]:
            with self.subTest(value=value):self.assertEqual(pdr_bin(value),expected)
    def test_invalid_pdr(self):
        for value in [None,True,-.1,1.1,float('nan'),float('inf'),'0.9']:
            with self.subTest(value=value),self.assertRaises(ValueError):pdr_bin(value)
    def test_burst_boundaries(self):
        for value,expected in [(0,0),(1,1),(2,1),(3,2),(1000,2)]:self.assertEqual(burst_bin(value),expected)
    def test_invalid_bursts(self):
        for value in [-1,True,1.,None]:
            with self.assertRaises(ValueError):burst_bin(value)
    def test_exactly288_states(self):
        ids={encode(p,b,a) for p in (0,.5,.9,1) for b in (0,1,3) for a in ACTION_IDS}
        self.assertEqual(ids,set(range(288)))
    def test_state_roundtrip_current_action(self):
        for p in range(4):
            for b in range(3):
                for j,a in enumerate(ACTION_IDS):self.assertEqual(decode((p*3+b)*24+j),dict(pdr_bin=p,burst_bin=b,current_action=a))
    def test_invalid_state_index(self):
        for value in [-1,288,True,1.]:
            with self.assertRaises(ValueError):decode(value)
    def test_exact24_canonical_ids(self):
        self.assertEqual(ACTION_IDS,(1,2,3,9,13,14,15,18,25,26,27,33,37,38,39,42,49,50,51,61,62,63,66,69))
        self.assertEqual(set(ACTION_IDS),set(PROVISIONAL_CORE_IDS+PROVISIONAL_CONTRAST_IDS))
        self.assertEqual(len(CATALOG),72)
    def test_every_action_tuple_matches_catalog(self):
        for row in action_mask()['actions']:
            cfg=by_id(row['catalog_id'])
            self.assertEqual((row['sf'],row['bandwidth_khz'],row['coding_rate_denominator'],row['tx_power_dbm']),cfg.as_tuple())
    def test_invalid_mask_actions(self):
        for value in [0,4,72,73,True,1.]:
            with self.assertRaises(ValueError):action_index(value)
    def test_action_and_state_status_provisional(self):
        self.assertFalse(action_mask()['final_physical_action_mask']);self.assertFalse(action_mask()['empirical_pareto'])
        self.assertEqual(state_definition()['q_entries'],6912)
    def test_first_empty_observation_has_no_state(self):
        with self.assertRaises(ValueError):Observation(0,0,0,1).state()
    def test_observation_counts_define_state(self):
        self.assertEqual(Observation(9,10,2,27).state(),encode(.9,2,27))
    def test_observation_evidence_guard(self):
        for kw in [dict(provenance='OBSERVED_REPLAY'),dict(censored=True),dict(complete=False),dict(received=11)]:
            with self.assertRaises(ValueError):replace(Observation(9,10,0,1),**kw).state()
    def test_future_regime_absent(self):
        self.assertFalse(set(Observation.__dataclass_fields__)&{'regime','seed','scenario','time','next_outcome'})
    def test_observation_immutable(self):
        with self.assertRaises(FrozenInstanceError):Observation(9,10,0,1).received=10

class LearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.costs=modeled_costs()
    def learner(self,**kwargs):return QLearner(costs=self.costs,**kwargs)
    def test_zero_initialization_6912(self):
        q=self.learner();self.assertEqual(sum(len(r) for r in q.q),6912)
        self.assertEqual(sum(sum(r) for r in q.q),0);self.assertEqual(sum(sum(r) for r in q.visits),0)
    def test_update_equation(self):
        q=self.learner();q.q[0][0]=2;q.q[1][3]=4
        td=q.update(0,1,1,1,terminal=False,split='TRAIN',provenance='SIMULATED')
        self.assertEqual(td,1);self.assertAlmostEqual(q.q[0][0],2.1)
    def test_alpha_applied(self):
        q=self.learner(alpha=.25,gamma=0);q.update(0,1,4,1,terminal=False,split='TRAIN',provenance='SIMULATED')
        self.assertEqual(q.q[0][0],1)
    def test_gamma_zero_no_future_value(self):
        q=self.learner(gamma=0);q.q[1][0]=100
        q.update(0,1,2,1,terminal=False,split='TRAIN',provenance='SIMULATED');self.assertEqual(q.q[0][0],.2)
    def test_gamma_ninety(self):
        q=self.learner(gamma=.9);q.q[1][0]=10
        q.update(0,1,1,1,terminal=False,split='TRAIN',provenance='SIMULATED');self.assertEqual(q.q[0][0],1)
    def test_terminal_no_bootstrap(self):
        q=self.learner();q.q[1][0]=100
        q.update(0,1,-2,1,terminal=True,split='TRAIN',provenance='SIMULATED');self.assertEqual(q.q[0][0],-.2)
    def test_terminal_accepts_no_next_state(self):
        q=self.learner();q.update(0,1,1,None,terminal=True,split='TRAIN',provenance='SIMULATED');self.assertEqual(q.visits[0][0],1)
    def test_nonterminal_requires_next_state(self):
        with self.assertRaises(ValueError):self.learner().update(0,1,1,None,terminal=False,split='TRAIN',provenance='SIMULATED')
    def test_update_only_selected_entry_and_visit(self):
        q=self.learner();q.update(2,69,1,3,terminal=False,split='TRAIN',provenance='SIMULATED')
        self.assertEqual(q.visits[2][23],1);self.assertEqual(sum(sum(r) for r in q.visits),1)
        self.assertEqual(sum(x!=0 for r in q.q for x in r),1)
    def test_max_domain_is_only24(self):
        q=self.learner();self.assertEqual(len(q.q[1]),24)
        q.q[1].extend([10000]*48)
        q.update(0,1,1,1,terminal=False,split='TRAIN',provenance='SIMULATED')
        self.assertEqual(q.q[0][0],.1)
        with self.assertRaises(ValueError):q.update(0,4,0,1,terminal=False,split='TRAIN',provenance='SIMULATED')
    def test_validation_cannot_update(self):
        with self.assertRaises(ValueError):self.learner().update(0,1,1,1,terminal=False,split='VALIDATION',provenance='SIMULATED')
    def test_test_cannot_update(self):
        with self.assertRaises(ValueError):self.learner().update(0,1,1,1,terminal=False,split='TEST',provenance='SIMULATED')
    def test_historical_cannot_update(self):
        with self.assertRaises(ValueError):self.learner().update(0,1,1,1,terminal=False,split='TRAIN',provenance='OBSERVED_REPLAY')
    def test_undefined_reward_rejected(self):
        for value in [None,float('nan'),True]:
            with self.assertRaises(ValueError):self.learner().update(0,1,value,1,terminal=False,split='TRAIN',provenance='SIMULATED')
    def test_epsilon_endpoints_and_monotonic(self):
        values=[epsilon_at(i,42000) for i in range(42000)]
        self.assertEqual(values[0],.2);self.assertAlmostEqual(values[-1],.03)
        self.assertTrue(all(a>=b for a,b in zip(values,values[1:])))
    def test_epsilon_invalid_positions(self):
        for args in [(-1,20),(20,20),(0,1),(True,20)]:
            with self.assertRaises(ValueError):epsilon_at(*args)
    def test_seeded_exploration_reproducible(self):
        a=self.learner();b=self.learner()
        self.assertEqual([a.choose(0,.2) for _ in range(100)],[b.choose(0,.2) for _ in range(100)])
    def test_different_exploration_seed(self):
        a=self.learner(seed=1);b=self.learner(seed=2)
        self.assertNotEqual([a.choose(0,1) for _ in range(50)],[b.choose(0,1) for _ in range(50)])
    def test_training_ties_sample_allowed_actions(self):
        q=self.learner();seen={q.choose(0,0) for _ in range(300)};self.assertEqual(seen,set(ACTION_IDS))
    def test_evaluation_no_rng_and_cost_id_tie_break(self):
        q=self.learner();f=q.freeze(0,10)
        expected=min(ACTION_IDS,key=lambda a:(self.costs[action_index(a)],a))
        self.assertEqual({f.choose(0) for _ in range(100)},{expected});self.assertFalse(hasattr(f,'rng'))
    def test_equal_cost_tie_uses_id(self):
        q=self.learner();q.q[0][0]=q.q[0][1]=10
        self.assertEqual(q.freeze(0,10).choose(0),1)
    def test_highest_q_precedes_cost(self):
        q=self.learner();q.q[0][22]=2;self.assertEqual(q.freeze(0,10).choose(0),66)
    def test_mutable_choose_heldout_rejected(self):
        for split in ('VALIDATION','TEST'):
            with self.assertRaises(ValueError):self.learner().choose(0,0,split=split)
    def test_frozen_copy_cannot_change_training_table(self):
        q=self.learner();f=q.freeze(0,10);q.q[0][0]=5;self.assertEqual(f.q[0][0],0)
        with self.assertRaises(TypeError):f.q[0][0]=1
    def test_frozen_has_no_update(self):self.assertFalse(hasattr(self.learner().freeze(0,10),'update'))
    def test_coverage_counts_unvisited_entries(self):
        q=self.learner();q.update(0,1,0,1,terminal=False,split='TRAIN',provenance='SIMULATED');c=coverage(q.freeze(0,10))
        self.assertEqual(c['states_visited'],1);self.assertEqual(c['state_action_pairs_visited'],1);self.assertEqual(c['zero_q_fraction'],1)
    def test_malformed_q_arrays_rejected(self):
        f=self.learner().freeze(0,10)
        with self.assertRaises(ValueError):replace(f,q=f.q[:-1])
        with self.assertRaises(ValueError):replace(f,visits=tuple(tuple([-1]*24) for _ in range(288)))
    def test_no_rule_fallback_or_bandit(self):
        source=inspect.getsource(QLearner)
        self.assertNotIn('63',source);self.assertNotIn('regime',source);self.assertNotIn('bandit',source)

if __name__=='__main__':unittest.main()
