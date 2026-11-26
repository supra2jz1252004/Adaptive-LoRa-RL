import ast
from dataclasses import FrozenInstanceError, fields
from pathlib import Path
import unittest
from Application.Baselines.fixed import FixedController
from Application.Baselines.rule_based import ClosedWindow, RuleController, RuleParameters, ladder_definition
from Application.Configuration_Control.catalog import by_id

ROOT=Path(__file__).resolve().parents[2]


class FixedTests(unittest.TestCase):
    def test_reference_catalog_tuples(self):
        self.assertEqual(by_id(1).as_tuple(),(7,125,5,10))
        self.assertEqual(by_id(27).as_tuple(),(9,125,5,17))
        self.assertEqual(by_id(63).as_tuple(),(12,125,5,17))

    def test_always_same_action(self):
        for action in (1,27,63):
            c=FixedController(action)
            for _ in range(12):c.observe(None);self.assertEqual(c.choose(),action)

    def test_invalid_id_rejected(self):
        for value in (True,0,73,'1'):
            with self.assertRaises(ValueError):FixedController(value)

    def test_fixed_has_no_mutable_learning_state(self):
        c=FixedController(27);before=repr(c);c.observe({'reward':-100});c.reset()
        self.assertEqual(before,repr(c))
        with self.assertRaises(FrozenInstanceError):c.action_id=63

    def test_deterministic_fixed_decision(self):
        self.assertEqual(FixedController(63).observe(None),FixedController(63).observe(None))


class RuleTests(unittest.TestCase):
    def setUp(self):self.c=RuleController();self.index=0

    def feed(self,received=8,attempts=10,**kw):
        self.index+=1
        return self.c.observe(ClosedWindow(str(self.index),self.c.choose(),attempts,received,**kw))

    def test_first_bad_holds(self):
        self.assertFalse(self.feed().changed);self.assertEqual(self.c.choose(),1)

    def test_second_bad_escalates(self):
        self.feed();d=self.feed()
        self.assertEqual((d.reason,d.next_action),('ESCALATE',27))

    def test_good_breaks_bad_streak(self):
        self.feed();self.feed(9);self.assertFalse(self.feed().changed)

    def test_exact_90_percent_is_not_bad(self):
        for _ in range(8):self.feed(9)
        self.assertEqual(self.c.choose(),1);self.assertEqual(self.c.bad,0)

    def test_three_good_windows_downshift(self):
        self.c.reset(63)
        self.feed(10);self.feed(10);d=self.feed(10)
        self.assertEqual((d.reason,d.next_action),('DOWNSHIFT',27))

    def test_exact_95_percent_is_good(self):
        self.c.reset(63)
        self.feed(19,20);self.feed(19,20);self.assertEqual(self.feed(19,20).reason,'DOWNSHIFT')

    def test_adequate_attempt_evidence_before_downshift(self):
        self.c.reset(63)
        for _ in range(5):self.assertFalse(self.feed(5,5).changed)
        self.assertEqual(self.feed(5,5).reason,'DOWNSHIFT')

    def test_bad_breaks_good_streak(self):
        self.c.reset(63);self.feed(10);self.feed(10);self.feed(9);self.feed(10)
        self.assertEqual(self.c.good,1);self.assertEqual(self.c.choose(),63)

    def test_dwell_prevents_normal_change(self):
        self.c=RuleController(RuleParameters(bad_windows=1,good_windows=1,minimum_downshift_attempts=10))
        self.assertEqual(self.feed().reason,'DWELL')
        self.assertEqual(self.feed().reason,'ESCALATE')
        self.assertEqual(self.feed(10).reason,'DWELL')

    def test_outage_bypasses_dwell(self):
        d=self.feed(0)
        self.assertEqual((d.reason,d.next_action),('FALLBACK',63))

    def test_repeated_outage_is_hold_not_switch(self):
        self.feed(0);d=self.feed(0)
        self.assertEqual(d.reason,'FALLBACK_HOLD');self.assertFalse(d.changed)

    def test_top_and_bottom_stay_in_ladder(self):
        self.c.reset(63);self.feed();self.assertEqual(self.feed().reason,'AT_LADDER_TOP')
        self.c.reset(1)
        for _ in range(3):d=self.feed(10)
        self.assertEqual(d.reason,'AT_LADDER_BOTTOM')

    def test_boundary_reset_clears_streak_dwell_seen(self):
        self.feed();self.c.reset();self.assertEqual((self.c.bad,self.c.good,self.c.dwell),(0,0,0))
        self.assertFalse(self.feed().changed)

    def test_change_clears_counters(self):
        self.feed();self.feed();self.assertEqual((self.c.bad,self.c.good,self.c.dwell,self.c.good_attempts),(0,0,0,0))

    def test_censored_window_cannot_trigger_fallback(self):
        self.assertEqual(self.feed(0,censored=True).reason,'INSUFFICIENT_DEFINED_SIMULATED_EVIDENCE')
        self.assertEqual(self.c.choose(),1)

    def test_partial_breaks_streak_without_dwell_increment(self):
        self.feed();self.feed(4,5,complete=False)
        self.assertEqual(self.c.dwell,1);self.assertEqual(self.c.bad,0)

    def test_historical_evidence_cannot_trigger_control(self):
        self.assertFalse(self.feed(0,provenance='OBSERVED_REPLAY',censored=True).changed)

    def test_empty_window_not_an_outage(self):
        self.assertFalse(self.feed(0,0).changed)

    def test_duplicate_feedback_rejected(self):
        w=ClosedWindow('unique',1,10,8);self.c.observe(w)
        with self.assertRaises(ValueError):self.c.observe(w)

    def test_feedback_from_unapplied_action_rejected(self):
        with self.assertRaises(ValueError):self.c.observe(ClosedWindow('a',63,10,10))

    def test_future_fields_not_in_controller_contract(self):
        self.assertEqual({f.name for f in fields(ClosedWindow)}, {'window_id','action_id','attempts','received','complete','censored','provenance'})
        with self.assertRaises(TypeError):self.c.observe({'regime':'OUTAGE','future_pdr':0})

    def test_deterministic_recovery_trajectory(self):
        def run():
            c=RuleController();result=[]
            for i,rx in enumerate([8,8,0,10,10,10,10,10,10]):
                result.append(c.observe(ClosedWindow(str(i),c.choose(),10,rx)))
            return result
        self.assertEqual(run(),run())

    def test_invalid_parameters_and_feedback(self):
        for kw in ({'target':float('nan')},{'good_windows':True},{'bad_windows':0},{'downshift_target':.8}):
            with self.assertRaises(ValueError):RuleParameters(**kw)
        for rx,n in ((11,10),(-1,10),(True,10),(0,-1)):
            with self.assertRaises(ValueError):ClosedWindow('a',1,n,rx)

    def test_rule_has_no_rng_or_simulator_import(self):
        tree=ast.parse((ROOT/'Application/Baselines/rule_based.py').read_text(encoding='utf-8'))
        modules=[]
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):modules.extend(n.name for n in node.names)
            elif isinstance(node,ast.ImportFrom):modules.append(node.module or '')
        self.assertFalse(any('random' in m or 'Simulation' in m or 'protocol' in m for m in modules))

    def test_ladder_provisional_model_costs(self):
        d=ladder_definition();self.assertFalse(d['physically_validated_order'])
        self.assertEqual([e['action']['catalog_id'] for e in d['entries']],[1,27,63])
        costs=[e['cost']['normalized_cost'] for e in d['entries']]
        self.assertEqual(costs,sorted(costs));self.assertFalse(d['canonical_catalog_pruned'])
