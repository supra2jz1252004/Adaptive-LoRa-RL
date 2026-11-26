import ast
import io
from pathlib import Path
import unittest
from unittest.mock import patch
from Application.Configuration_Control.catalog import CATALOG, by_id
from Application.Environment.actions import action, action_set
from Application.Environment.reward import RewardConfig, RewardModel
from Application.Environment.state import StateBuilder
from Application.Environment.demo import main
from Application.PHY.airtime import calculate, Phy
from Application.Simulation.environment import SimulatedEnvironment, REGIMES, SimAssumptions

ROOT=Path(__file__).resolve().parents[2]


def rows(kinds):
    return [dict(evidence_type='DIRECT_RECEIVED' if received else 'EXPLICIT_ATTEMPT_MISSED',
                 is_attempt=True,rssi_dbm=-80 if received else None,snr_db=4 if received else None,
                 time_s=i*2) for i,received in enumerate(kinds)]


class StateTests(unittest.TestCase):
    def test_initial_missingness(self):
        s=StateBuilder('OBSERVED_REPLAY').snapshot(1)
        self.assertIsNone(s['recent_pdr']); self.assertTrue(s['rssi']['missing'])
        self.assertIsNone(s['rssi']['missing_fraction'])

    def test_pdr_counts_signals_and_missingness(self):
        builder=StateBuilder('SIMULATED'); builder.observe(rows([1,0,1,0,0]),'a',end_time_s=8)
        s=builder.snapshot(3)
        self.assertEqual((s['recent_pdr'],s['received_count'],s['attempted_count']),(.4,2,5))
        self.assertEqual(s['rssi']['mean'],-80); self.assertEqual(s['snr']['mean'],4)
        self.assertAlmostEqual(s['rssi']['missing_fraction'],.6)
        self.assertEqual(s['current_loss_burst'],2); self.assertEqual(s['age_since_last_reception_s'],4)

    def test_loss_burst_crosses_adjacent_windows(self):
        b=StateBuilder('SIMULATED'); b.observe(rows([1,0,0]),'a'); b.observe(rows([0,0]),'b')
        self.assertEqual(b.snapshot(1)['current_loss_burst'],4)
        self.assertEqual(b.snapshot(1)['recent_maximum_loss_burst'],2)

    def test_zero_reception_has_no_signals(self):
        b=StateBuilder('SIMULATED'); b.observe(rows([0]*5),'a')
        s=b.snapshot(1); self.assertEqual(s['recent_pdr'],0)
        self.assertIsNone(s['rssi']['mean']); self.assertIsNone(s['snr']['median'])
        self.assertEqual(s['rssi']['missing_fraction'],1)

    def test_trend_uses_two_past_windows(self):
        b=StateBuilder('SIMULATED'); b.observe(rows([1,0]),'a')
        self.assertIsNone(b.snapshot(1)['trends']['recent_pdr_delta'])
        b.observe(rows([1,1]),'b'); self.assertEqual(b.snapshot(1)['trends']['recent_pdr_delta'],.5)

    def test_reset_clears_burst_trend_and_age(self):
        b=StateBuilder('SIMULATED'); b.observe(rows([1,0]),'a',end_time_s=2); b.reset()
        self.assertEqual(b.snapshot(1)['current_loss_burst'],0)
        self.assertIsNone(b.snapshot(1)['source_window_id'])

    def test_censored_marker_not_accepted_as_attempt(self):
        with self.assertRaises(ValueError): StateBuilder('SIMULATED').observe([{'is_attempt':False}],'a')

    def test_quarantine_not_admitted(self):
        r=rows([1]);r[0]['quarantined']=True
        with self.assertRaises(ValueError): StateBuilder('SIMULATED').observe(r,'a')

    def test_missing_signals_not_fabricated_on_received(self):
        r=rows([1]);r[0]['rssi_dbm']=r[0]['snr_db']=None
        b=StateBuilder('SIMULATED');b.observe(r,'a');self.assertTrue(b.snapshot(1)['rssi']['missing'])

    def test_signals_on_loss_rejected(self):
        r=rows([0]);r[0]['rssi_dbm']=-80
        with self.assertRaises(ValueError): StateBuilder('SIMULATED').observe(r,'a')


class CostRewardTests(unittest.TestCase):
    def evaluate(self,pdr,cost,**kw):
        return RewardModel().evaluate(pdr,cost,'SIMULATED',censored=False,complete=True,**kw)['value']

    def test_all72_identity_roundtrips(self):
        for c in CATALOG:
            a=action(c.config_id)
            self.assertEqual((a['sf'],a['bandwidth_khz'],a['coding_rate_denominator'],a['tx_power_dbm']),c.as_tuple())

    def test_subsets_are_provisional(self):
        self.assertEqual(len(action_set()['actions']),72)
        for name in ('provisional_original24','provisional_bw_cr24'):
            subset=action_set(name);self.assertEqual(len(subset['actions']),24)
            self.assertEqual(subset['status'],'PROVISIONAL');self.assertFalse(subset['final_rl_selection'])

    def test_phase3_airtime_reused_all72(self):
        model=RewardModel()
        for c in CATALOG:
            cost=model.cost(c.config_id,'SIMULATED')
            self.assertEqual(cost['airtime'],calculate(Phy.catalog(c),32).as_dict())
            self.assertGreaterEqual(cost['normalized_cost'],0);self.assertLessEqual(cost['normalized_cost'],1)

    def test_payload_dependent_bounds(self):
        a=RewardModel();b=RewardModel(RewardConfig(payload_bytes=64))
        self.assertGreater(b.cost(1,'SIMULATED')['airtime']['airtime_ms'],a.cost(1,'SIMULATED')['airtime']['airtime_ms'])

    def test_10_and_14_dbm_energy_unknown(self):
        for identifier in (1,2):
            cost=RewardModel().cost(identifier,'OBSERVED_REPLAY')
            self.assertIsNone(cost['estimated_radio_tx_energy_j']);self.assertEqual(cost['energy_classification'],'UNKNOWN')

    def test_17_dbm_energy_estimated_only(self):
        c=RewardModel().cost(3,'SIMULATED')
        self.assertEqual(c['energy_classification'],'DATASHEET_TYPICAL_ESTIMATE')
        self.assertAlmostEqual(c['estimated_radio_tx_energy_j'],.071936*.09*3.3)

    def test_positive_weight_unknown_not_renormalized(self):
        m=RewardModel(RewardConfig(airtime_weight=.45,energy_weight=.45,switching_weight=.1))
        c=m.cost(1,'OBSERVED_REPLAY');self.assertIsNone(c['normalized_cost'])
        self.assertEqual(c['unknown_required_components'],['energy','switching'])

    def test_switching_placeholder_and_explicit_hypothesis(self):
        m=RewardModel(RewardConfig(airtime_weight=0,switching_weight=1))
        self.assertIsNone(m.cost(3,'SIMULATED')['normalized_cost'])
        self.assertEqual(m.cost(3,'SIMULATED',switching_normalized=.7)['normalized_cost'],.7)

    def test_reliable_always_outranks_unreliable_at_extreme_costs(self):
        self.assertGreater(self.evaluate(.9,1),self.evaluate(.89,0))
        self.assertGreater(self.evaluate(1,1),self.evaluate(0,0))

    def test_cheaper_reliable_preferred(self):
        self.assertGreater(self.evaluate(.9,.1),self.evaluate(.9,.8))

    def test_exact_formula_below_target(self):
        self.assertAlmostEqual(self.evaluate(.45,.3),-3.3)

    def test_configurable_target(self):
        m=RewardModel(RewardConfig(target=.7))
        self.assertEqual(m.evaluate(.7,.2,'SIMULATED',censored=False,complete=True)['value'],.8)

    def test_censored_unknown_and_partial_no_reward(self):
        m=RewardModel()
        for pdr,cost,censored,complete,unknown in [(1,.1,True,True,0),(None,.1,False,True,0),(1,None,False,True,0),(1,.1,False,False,0),(1,.1,False,True,1)]:
            self.assertIsNone(m.evaluate(pdr,cost,'OBSERVED_REPLAY',censored=censored,complete=complete,unknown_intervals=unknown)['value'])

    def test_reward_provenance_and_confidence(self):
        r=RewardModel().evaluate(1,.1,'SIMULATED',censored=False,complete=True)
        self.assertEqual(r['provenance'],'SIMULATED');self.assertEqual(r['reliability_confidence'],'NOT_ESTABLISHED')

    def test_invalid_config_rejected(self):
        for kw in ({'target':0},{'target':float('nan')},{'payload_bytes':True},{'energy_weight':.1},{'airtime_weight':-1}):
            with self.assertRaises(ValueError):RewardConfig(**kw)

    def test_invalid_reward_inputs_rejected(self):
        for pdr,cost in [(float('nan'),.1),(1,1.1),(True,.2),(-.1,.1)]:
            with self.assertRaises(ValueError):self.evaluate(pdr,cost)


class SimulationTests(unittest.TestCase):
    def test_seed_reproducibility_and_reset(self):
        a=SimulatedEnvironment(seed=123);b=SimulatedEnvironment(seed=123)
        first=a.step(1);self.assertEqual(first,b.step(1));a.reset();self.assertEqual(first,a.step(1))

    def test_different_seed_changes_output(self):
        self.assertNotEqual(SimulatedEnvironment(seed=1).step(1)['attempts'],SimulatedEnvironment(seed=2).step(1)['attempts'])

    def test_all_regimes_and_transitions(self):
        env=SimulatedEnvironment(schedule=tuple(REGIMES))
        results=[env.step(1) for _ in REGIMES]
        self.assertEqual([r['outcome']['regime'] for r in results],list(REGIMES))
        probs=[r['outcome']['success_probability_assumption'] for r in results]
        self.assertEqual(probs[:5],sorted(probs[:5],reverse=True));self.assertGreater(probs[-1],probs[-2])

    def test_outage_no_signals_or_invented_receptions(self):
        result=SimulatedEnvironment(schedule=('OUTAGE',)).step(72)
        self.assertEqual(result['outcome']['received'],0)
        self.assertTrue(all(r['rssi_dbm'] is None and r['snr_db'] is None for r in result['attempts']))

    def test_every_output_layer_simulated(self):
        r=SimulatedEnvironment().step(1)
        for obj in [r,r['outcome'],r['state_before'],r['state_after'],r['reward'],r['cost'],*r['attempts']]:
            self.assertEqual(obj['provenance'],'SIMULATED')

    def test_any_canonical_action_allowed(self):
        for c in CATALOG:
            r=SimulatedEnvironment().step(c.config_id)
            self.assertEqual(r['action']['catalog_id'],c.config_id)

    def test_failed_packets_have_no_signal_values(self):
        r=SimulatedEnvironment(schedule=('WEAK',),size=20).step(1)
        self.assertTrue(any(a['evidence_type']=='EXPLICIT_ATTEMPT_MISSED' for a in r['attempts']))
        for a in r['attempts']:
            if a['evidence_type']!='DIRECT_RECEIVED':self.assertIsNone(a['snr_db']);self.assertIsNone(a['rssi_dbm'])

    def test_all_window_sizes(self):
        for size in (5,10,20):
            r=SimulatedEnvironment(size=size).step(1)
            self.assertEqual(len(r['attempts']),size);self.assertTrue(r['outcome']['complete'])

    def test_no_future_regime_in_state(self):
        a=SimulatedEnvironment(schedule=('STRONG','OUTAGE'));b=SimulatedEnvironment(schedule=('STRONG','WEAK'))
        self.assertEqual(a.current_state(),b.current_state())
        self.assertEqual(a.step(1)['state_after'],b.step(1)['state_after'])
        self.assertNotIn('regime',a.current_state())

    def test_end_of_scenario(self):
        e=SimulatedEnvironment(schedule=('STRONG',));e.step(1)
        self.assertEqual(e.step(1)['status'],'END_OF_SCENARIO')

    def test_invalid_simulator_configuration(self):
        for kw in ({'seed':True},{'size':12},{'schedule':()},{'schedule':('BOGUS',)}):
            with self.assertRaises(ValueError):SimulatedEnvironment(**kw)
        with self.assertRaises(ValueError):SimAssumptions(rssi_sigma_db=-1)

    def test_aging_in_simulated_clock(self):
        e=SimulatedEnvironment(seed=42,schedule=('STRONG','OUTAGE'))
        first=e.step(1);last=e.step(1)
        self.assertGreater(last['state_after']['age_since_last_reception_s'],first['state_after']['age_since_last_reception_s'])

    def test_demo_explicit_warning(self):
        out=io.StringIO()
        with patch('sys.stdout',out):self.assertEqual(main(['--mode','simulated','--limit','1']),0)
        self.assertIn('SIMULATED - NOT PHYSICAL MEASUREMENT',out.getvalue())

    def test_phase4_source_has_no_hardware_imports(self):
        forbidden={'serial','ctypes','socket','subprocess','Application.Communication'}
        for directory in ('Environment','Replay','Simulation'):
            for source in (ROOT/'Application'/directory).glob('*.py'):
                tree=ast.parse(source.read_text(encoding='utf-8'))
                modules=[]
                for node in ast.walk(tree):
                    if isinstance(node,ast.Import):modules.extend(n.name for n in node.names)
                    elif isinstance(node,ast.ImportFrom) and node.module:modules.append(node.module)
                self.assertFalse(any(m==f or m.startswith(f+'.') for m in modules for f in forbidden),source)
