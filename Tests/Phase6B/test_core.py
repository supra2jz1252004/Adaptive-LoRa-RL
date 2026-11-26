from dataclasses import replace,asdict,FrozenInstanceError
import math
import random
import unittest
from unittest.mock import Mock
from Application.Bandits import ACTION_IDS
from Application.Bandits.context import encode,decode,from_observation,context_definition,action_mask
from Application.Bandits.discounted_beta import FrozenBandit,coverage,train_choice
from Application.Bandits.thompson import DCTS
from Application.Bandits.ucb import DCUCB
from Application.Learning.q_state import Observation,pdr_bin,burst_bin
from Application.Learning.q_learning import modeled_costs
from Application.Environment.actions import action

def observation(p=1.,identifier=1):
    return Observation(round(p*10),10,0 if p else 10,identifier)

def posterior(cells,algorithm='DCTS_V1',context=0,costs=None):
    s=[[0.]*24 for _ in range(12)];f=[[0.]*24 for _ in range(12)];visits=[[0]*24 for _ in range(12)]
    for identifier,success,failure in cells:
        col=ACTION_IDS.index(identifier);s[context][col]=success;f[context][col]=failure;visits[context][col]=math.ceil(success+failure)
    return FrozenBandit(algorithm,tuple(map(tuple,s)),tuple(map(tuple,f)),tuple(map(tuple,visits)),
        tuple(modeled_costs() if costs is None else costs),.98,7100,1,10,sum(map(sum,visits)))

class ContextTests(unittest.TestCase):
    def test_exact_twelve_indices(self):
        self.assertEqual({encode(p,b) for p in (0,.5,.9,1) for b in (0,1,3)},set(range(12)))
    def test_every_pdr_boundary_matches_frozen_q(self):
        for p in (0,.499999999,.5,.899999999,.9,.999999999,1):
            self.assertEqual(encode(p,0)//3,pdr_bin(p))
        self.assertEqual([encode(p,0)//3 for p in (0,.5,.9,1)],[0,1,2,3])
    def test_every_burst_boundary_matches_frozen_q(self):
        for b in (0,1,2,3,999): self.assertEqual(encode(.9,b)%3,burst_bin(b))
    def test_context_does_not_depend_on_current_action(self):
        self.assertEqual({from_observation(Observation(7,10,1,i)) for i in ACTION_IDS},{4})
    def test_context_has_no_hidden_features(self):
        self.assertEqual(set(decode(0)),{'pdr_bin','burst_bin'})
        self.assertNotIn('regime',Observation.__dataclass_fields__)
        self.assertNotIn('seed',Observation.__dataclass_fields__)
    def test_rejects_empty_history(self):
        with self.assertRaises(ValueError): from_observation(Observation(0,0,0,1))
    def test_rejects_historical_evidence(self):
        with self.assertRaises(ValueError): from_observation(replace(observation(),provenance='OBSERVED_REPLAY'))
    def test_rejects_partial_and_censored(self):
        for kw in ({'complete':False},{'censored':True}):
            with self.assertRaises(ValueError): from_observation(replace(observation(),**kw))
    def test_rejects_invalid_pdr(self):
        for p in (None,True,-.1,1.1,float('nan'),float('inf')):
            with self.assertRaises((ValueError,TypeError)): encode(p,0)
    def test_rejects_invalid_burst(self):
        for b in (-1,1.0,True,None):
            with self.assertRaises((ValueError,TypeError)): encode(.5,b)
    def test_rejects_invalid_context_indices(self):
        for c in (-1,12,True,1.0):
            with self.assertRaises(ValueError): decode(c)
    def test_exact_twenty_four_ids(self):
        self.assertEqual(ACTION_IDS,(1,2,3,9,13,14,15,18,25,26,27,33,37,38,39,42,49,50,51,61,62,63,66,69))
        self.assertEqual(len(set(ACTION_IDS)),24)
    def test_canonical_tuple_identity(self):
        mask=action_mask();self.assertEqual(mask['actions'],[action(i) for i in ACTION_IDS])
        self.assertEqual(mask['canonical_catalog_size'],72);self.assertFalse(mask['final_physical_action_mask'])
    def test_context_definition_counts_and_bins(self):
        d=context_definition();self.assertEqual((d['contexts'],d['cells']),(12,288))
        self.assertEqual(d['pdr_bins'],['[0,0.5)','[0.5,0.9)','[0.9,1)','{1}'])

class EvidenceTests(unittest.TestCase):
    def test_independent_beta_one_priors(self):
        learner=DCTS();model=learner.freeze(0,10)
        for c in range(12):
            for r in model.candidates(c): self.assertEqual((r['alpha'],r['beta'],r['effective_evidence']),(1,1,0))
        self.assertEqual(coverage(model)['context_action_cells_updated'],0)
    def test_pdr_one_adds_one_zero(self):
        l=DCTS();l.update(0,1,observation(1),split='TRAIN');self.assertEqual(l.evidence(0,0),(1,0))
    def test_pdr_zero_adds_zero_one(self):
        l=DCTS();l.update(0,1,observation(0),split='TRAIN');self.assertEqual(l.evidence(0,0),(0,1))
    def test_pdr_point_seven_adds_fractional_counts(self):
        l=DCTS();l.update(0,1,observation(.7),split='TRAIN')
        self.assertAlmostEqual(l.evidence(0,0)[0],.7);self.assertAlmostEqual(l.evidence(0,0)[1],.3)
        self.assertAlmostEqual(sum(l.evidence(0,0)),1)
    def test_selected_arm_ages_before_new_evidence(self):
        l=DCTS();l.update(0,1,observation(.7),split='TRAIN');l.update(0,1,observation(1),split='TRAIN')
        self.assertAlmostEqual(l.evidence(0,0)[0],.98*.7+1);self.assertAlmostEqual(l.evidence(0,0)[1],.98*.3)
    def test_unselected_action_ages(self):
        l=DCTS();l.update(0,1,observation(1),split='TRAIN');l.update(0,2,observation(0,2),split='TRAIN')
        self.assertEqual(l.evidence(0,0),(.98,0))
    def test_unselected_context_ages(self):
        l=DCTS();l.update(0,1,observation(0),split='TRAIN');l.update(9,1,observation(1),split='TRAIN')
        self.assertEqual(l.evidence(0,0),(0,.98))
    def test_other_cells_receive_no_new_evidence(self):
        l=DCTS();l.update(4,27,observation(.7,27),split='TRAIN')
        self.assertEqual(sum(v>0 for r in l.visits for v in r),1)
        self.assertEqual(sum(sum(s+f for s,f in (l.evidence(c,a) for a in range(24))) for c in range(12)),1)
    def test_lazy_age_matches_independent_eager_reference(self):
        l=DCTS();s=[[0.]*24 for _ in range(12)];f=[[0.]*24 for _ in range(12)];rng=random.Random(123)
        for _ in range(500):
            c=rng.randrange(12);a=rng.randrange(24);p=rng.randrange(11)/10
            for row in range(12):
                for col in range(24): s[row][col]*=.98;f[row][col]*=.98
            s[c][a]+=p;f[c][a]+=1-p;l.update(c,ACTION_IDS[a],observation(p,ACTION_IDS[a]),split='TRAIN')
        for c in range(12):
            for a in range(24):
                actual=l.evidence(c,a);self.assertAlmostEqual(actual[0],s[c][a],places=12);self.assertAlmostEqual(actual[1],f[c][a],places=12)
    def test_prior_floor_survives_long_age(self):
        l=DCTS();l.update(0,1,observation(.7),split='TRAIN')
        for _ in range(2000): l.update(1,2,observation(1,2),split='TRAIN')
        r=l.freeze(1,10).candidates(0)[0];self.assertGreaterEqual(r['alpha'],1);self.assertGreaterEqual(r['beta'],1)
    def test_lambda_one_retains_all_evidence(self):
        l=DCTS(discount=1.)
        for _ in range(100): l.update(0,1,observation(.7),split='TRAIN')
        self.assertAlmostEqual(sum(l.evidence(0,0)),100)
    def test_total_effective_mass_matches_geometric_sum(self):
        l=DCTS()
        for i in range(400): l.update(i%12,ACTION_IDS[i%24],observation(.7,ACTION_IDS[i%24]),split='TRAIN')
        self.assertAlmostEqual(coverage(l.freeze(1,10))['effective_evidence_total'],(1-.98**400)/(1-.98),places=10)
    def test_update_validation_and_test_rejected_before_mutation(self):
        l=DCTS();before=asdict(l.freeze(0,10))
        for split in ('VALIDATION','TEST','HISTORICAL'):
            with self.assertRaises(ValueError): l.update(0,1,observation(),split=split)
        self.assertEqual(asdict(l.freeze(0,10)),before)
    def test_update_rejects_historical_outcome(self):
        l=DCTS()
        with self.assertRaises(ValueError): l.update(0,1,replace(observation(),provenance='OBSERVED_REPLAY'),split='TRAIN')
        self.assertEqual(l.tick,0)
    def test_update_rejects_mismatched_action(self):
        l=DCTS()
        with self.assertRaises(ValueError): l.update(0,27,observation(1,1),split='TRAIN')
        self.assertEqual(l.tick,0)
    def test_action_outside_mask_rejected(self):
        l=DCTS()
        for a in (4,72,0,True):
            with self.assertRaises(ValueError): l.update(0,a,observation(),split='TRAIN')
    def test_freeze_does_not_mutate_age_counts_or_rng(self):
        l=DCTS();l.update(0,1,observation(.7),split='TRAIN');before=repr(l.__dict__);rng=l.rng.getstate()
        l.freeze(1,10);self.assertEqual(repr(l.__dict__),before);self.assertEqual(l.rng.getstate(),rng)
    def test_coverage_uses_lifetime_updates_not_discounted_threshold(self):
        l=DCTS();l.update(0,1,observation(),split='TRAIN');l.update(1,2,observation(0,2),split='TRAIN')
        c=coverage(l.freeze(1,10));self.assertEqual((c['contexts_visited'],c['context_action_cells_updated'],c['lifetime_updates']),(2,2,2))
    def test_invalid_discount_rejected(self):
        for value in (0,-1,1.1,float('nan'),True):
            with self.assertRaises((ValueError,TypeError)): DCTS(discount=value)

class PolicyTests(unittest.TestCase):
    def test_train_feasible_prefers_cheapest(self):
        scores=[.1]*24;scores[0]=.91;scores[-1]=.99
        self.assertEqual(train_choice(scores,modeled_costs()),1)
    def test_train_equal_cost_prefers_higher_sample(self):
        scores=[.1]*24;scores[0]=.91;scores[1]=.92
        self.assertEqual(train_choice(scores,modeled_costs()),2)
    def test_train_exact_tie_prefers_lower_id(self):
        self.assertEqual(train_choice([.95]*24,[.1]*24),1)
    def test_train_infeasible_prefers_highest_sample(self):
        scores=[.1]*24;scores[-1]=.89
        self.assertEqual(train_choice(scores,modeled_costs()),69)
    def test_train_infeasible_tie_prefers_cost(self):
        self.assertEqual(train_choice([.8]*24,modeled_costs()),9)
    def test_thompson_seeded_sequence_reproduces(self):
        a=DCTS();b=DCTS();self.assertEqual([a.choose(0,split='TRAIN') for _ in range(100)],[b.choose(0,split='TRAIN') for _ in range(100)])
    def test_thompson_draws_once_per_allowed_arm_without_epsilon(self):
        l=DCTS();l.rng=Mock();l.rng.betavariate.side_effect=[.91]+[.1]*23
        self.assertEqual(l.choose(0,split='TRAIN'),1);self.assertEqual(l.rng.betavariate.call_count,24)
        self.assertEqual(len(l.rng.mock_calls),24)
    def test_thompson_disallows_heldout_selection(self):
        l=DCTS();before=l.rng.getstate()
        for split in ('VALIDATION','TEST'):
            with self.assertRaises(ValueError): l.choose(0,split=split)
        self.assertEqual(l.rng.getstate(),before)
    def test_all_empty_frozen_policy_chooses_cheapest(self):
        m=DCTS().freeze(0,10)
        self.assertEqual(m.choose(0),9);self.assertEqual(m.decision(0)['reason'],'NO_LEARNED_EVIDENCE_CHEAPEST')
    def test_frozen_feasible_cost_before_mean(self):
        m=posterior([(1,8,0),(66,40,0)])
        self.assertEqual(m.choose(0),1)
    def test_frozen_feasible_equal_cost_mean_tie(self):
        m=posterior([(1,8,0),(2,18,0)]);self.assertEqual(m.choose(0),2)
    def test_frozen_feasible_equal_mean_evidence_tie(self):
        m=posterior([(1,8,0),(2,17,1)]);self.assertEqual(m.choose(0),2)
    def test_frozen_feasible_exact_tie_lower_id(self):
        m=posterior([(1,8,0),(2,8,0)]);self.assertEqual(m.choose(0),1)
    def test_frozen_no_feasible_uses_highest_mean(self):
        m=posterior([(1,1,0),(63,5,0)]);self.assertEqual(m.choose(0),63)
        self.assertEqual(m.decision(0)['reason'],'NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN')
    def test_frozen_no_feasible_tie_more_evidence(self):
        m=posterior([(1,3,0),(2,7,1)]);self.assertEqual(m.choose(0),2)
    def test_frozen_no_feasible_tie_lower_cost_then_id(self):
        m=posterior([(1,3,0),(2,3,0),(63,3,0)]);self.assertEqual(m.choose(0),1)
    def test_minimum_evidence_gate_recorded_and_enforced(self):
        m=posterior([(1,2.999,0)]);self.assertEqual(m.min_evidence,3.)
        self.assertFalse(m.candidates(0)[0]['feasible'])
        for r in m.candidates(0): self.assertEqual(r['feasible'],r['posterior_mean']>=.9 and r['effective_evidence']>=3)
    def test_posterior_prior_requires_eight_perfect_effective_counts(self):
        self.assertFalse(posterior([(1,7.999,0)]).candidates(0)[0]['feasible'])
        self.assertTrue(posterior([(1,8,0)]).candidates(0)[0]['feasible'])
    def test_frozen_model_is_immutable(self):
        m=DCTS().freeze(0,10)
        with self.assertRaises(FrozenInstanceError): m.updates=1
        with self.assertRaises(TypeError): m.successes[0][0]=1
    def test_frozen_calls_have_no_rng_or_updates(self):
        m=posterior([(27,3,0)]);before=asdict(m)
        for _ in range(20): m.choose(0)
        self.assertEqual(asdict(m),before);self.assertFalse(hasattr(m,'rng'));self.assertFalse(hasattr(m,'update'))
    def test_bad_array_shape_rejected(self):
        with self.assertRaises(ValueError): replace(DCTS().freeze(0,10),successes=((0.,),))
    def test_negative_nan_evidence_rejected(self):
        for v in (-1,float('nan')):
            with self.assertRaises(ValueError): posterior([(1,v,0)])
    def test_ucb_unvisited_is_maximally_uncertain(self):
        l=DCUCB();self.assertEqual(l.scores(0,split='TRAIN'),(1.,)*24);self.assertEqual(l.choose(0,split='TRAIN'),9)
    def test_ucb_score_formula(self):
        l=DCUCB(discount=1.)
        for _ in range(10): l.update(0,1,observation(0),split='TRAIN')
        self.assertAlmostEqual(l.scores(0,split='TRAIN')[0],math.sqrt(math.log(11)/10))
        self.assertEqual(l.scores(0,split='TRAIN')[1],1.)
    def test_ucb_ages_same_discounted_counts(self):
        l=DCUCB();l.update(0,1,observation(.7),split='TRAIN');l.update(1,2,observation(1,2),split='TRAIN')
        self.assertAlmostEqual(sum(l.evidence(0,0)),.98)
    def test_ucb_training_uses_no_rng(self):
        l=DCUCB();before=l.rng.getstate();l.choose(0,split='TRAIN');self.assertEqual(l.rng.getstate(),before)
    def test_ucb_bonus_prohibited_on_test(self):
        with self.assertRaises(ValueError): DCUCB().scores(0,split='TEST')
    def test_ucb_frozen_policy_uses_same_mean_gate(self):
        a=posterior([(27,5,0)]);b=replace(a,algorithm='DCUCB_V1')
        self.assertEqual(a.decision(0),b.decision(0));self.assertEqual(b.choose(0),27)

if __name__=='__main__': unittest.main()
