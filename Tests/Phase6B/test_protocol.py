from dataclasses import asdict,replace
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from Application.Data_Pipeline.core import digest
from Application.Baselines.protocol import PairedRandom
from Application.Simulation.environment import SimulatedEnvironment
from Application.Bandits import ACTION_IDS
from Application.Bandits.protocol import ROOT,load_config,prior_builds,preservation
from Application.Bandits.tapes import TapeBank,CachedEpisode
from Application.Bandits.context import from_observation
from Application.Bandits.evaluation import run_episode,evaluate,selection_key,switching_statistics
from Application.Bandits.training import train_run
from Application.Bandits.thompson import DCTS
from Application.Bandits.ucb import DCUCB
from Application.Bandits.publication import sample_efficiency,table

class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,cls.sessions=load_config();cls.bank=TapeBank()
        cls.train=next(s for s in cls.sessions if s.split=='TRAIN')
        cls.val=next(s for s in cls.sessions if s.split=='VALIDATION')
        cls.test=next(s for s in cls.sessions if s.split=='TEST')
    def test_exact_disjoint_session_splits(self):
        self.assertEqual([s.seed for s in self.sessions if s.split=='TRAIN'],list(range(1000,1012)))
        self.assertEqual([s.seed for s in self.sessions if s.split=='VALIDATION'],list(range(2000,2006)))
        self.assertEqual([s.seed for s in self.sessions if s.split=='TEST'],list(range(3000,3012)))
    def test_predeclared_schedule_and_group_count(self):
        self.assertEqual(len(self.config['experiment_groups']),6);self.assertEqual(self.config['learner_seeds'],list(range(7100,7105)))
        self.assertEqual(self.config['epochs'],100);self.assertEqual(self.config['diagnostic_only_epochs'],[25,75])
    def test_test_tapes_locked_before_bandit_selection(self):
        with self.assertRaises(ValueError): self.bank.windows(self.test,10)
    def test_fake_receipt_cannot_unlock_test(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'selection.json';p.write_text('{}')
            with self.assertRaises((ValueError,KeyError)): TapeBank(test_authorization=p)
    def test_frozen_prior_artifact_integrity(self):
        p5,m5,p6,m6=prior_builds();self.assertEqual(p5.name,'f0435d7a6d09ccdf32268391');self.assertEqual(p6.name,'b893b9679aa9eba3a6e79438')
    def test_all_protected_files_and_archives_preserved(self):
        result=preservation();self.assertEqual(result['protected_prior_files_unchanged'],1402)
    def test_cache_matches_original_simulator_mixed_actions_all_sizes(self):
        for size in (5,10,20):
            cached=CachedEpisode(self.bank,self.val,size)
            direct=SimulatedEnvironment(seed=self.val.seed,size=size,schedule=self.val.schedule(size),reward=self.bank.reward)
            direct.rng=PairedRandom(tuple(tuple(x) for x in self.bank.tapes[self.val.session_id]['variates']))
            for index in range(self.val.attempts//size):
                identifier=ACTION_IDS[index%24];sample,obs=cached.step(identifier);result=direct.step(identifier)
                self.assertEqual(sample.pdr,result['outcome']['pdr_observed']);self.assertEqual(sample.reward,result['reward']['value'])
                self.assertEqual(sample.cost,result['cost']['normalized_cost'])
                self.assertEqual(sample.mask,''.join('1' if a['evidence_type']=='DIRECT_RECEIVED' else '0' for a in result['attempts']))
                self.assertEqual(sample.rssi,tuple(a['rssi_dbm'] for a in result['attempts'] if a['evidence_type']=='DIRECT_RECEIVED'))
                self.assertEqual(sample.snr,tuple(a['snr_db'] for a in result['attempts'] if a['evidence_type']=='DIRECT_RECEIVED'))
                self.assertEqual(obs.trailing_loss_burst,result['state_after']['current_loss_burst'])
    def test_bootstrap_is_counted_but_not_updated(self):
        learner=DCTS();result=run_episode(self.bank,self.train,10,learner)
        first=result['windows'][0];self.assertTrue(first['bootstrap_window']);self.assertEqual(first['action_id'],1)
        self.assertIsNone(first['context_used_for_this_action']);self.assertFalse(first['statistics_updated'])
        self.assertEqual(learner.tick,35);self.assertEqual(result['summary']['attempted_packets'],360)
    def test_context_comes_from_previous_window(self):
        result=run_episode(self.bank,self.train,10,DCTS())
        for previous,row in zip(result['windows'],result['windows'][1:]):
            self.assertEqual(row['context_used_for_this_action'],previous['context_after'])
            self.assertEqual(row['action_id'],previous['recommended_next_action'])
            self.assertEqual(row['first_attempt'],previous['last_attempt']+1)
    def test_update_is_assigned_to_previous_context_and_next_outcome(self):
        learner=DCTS();calls=[];original=learner.update
        def capture(context,identifier,outcome,*,split):
            calls.append((context,identifier,outcome.received));return original(context,identifier,outcome,split=split)
        learner.update=capture;result=run_episode(self.bank,self.train,10,learner)
        self.assertEqual(calls,[(a['context_after'],b['action_id'],b['received']) for a,b in zip(result['windows'],result['windows'][1:])])
    def test_next_outcome_is_not_generated_before_action_choice(self):
        events=[];learner=DCTS();original_choose=learner.choose
        def choose(c,*,split): events.append('choose');return original_choose(c,split=split)
        learner.choose=choose
        class SpyEpisode(CachedEpisode):
            def step(self,identifier): events.append('step');return super().step(identifier)
        with patch('Application.Bandits.evaluation.CachedEpisode',SpyEpisode): run_episode(self.bank,self.train,10,learner,record=False)
        self.assertEqual(events,['step']+['choose','step']*35)
    def test_regime_transitions_do_not_clear_learned_evidence(self):
        learner=DCTS(discount=1.);result=run_episode(self.bank,self.train,10,learner)
        self.assertEqual(len({r['regime'] for r in result['windows']}),6);self.assertEqual(learner.tick,35)
        self.assertAlmostEqual(sum(sum(s+f for s,f in (learner.evidence(c,a) for a in range(24))) for c in range(12)),35)
    def test_new_episode_bootstraps_without_erasing_training_model(self):
        learner=DCTS();a=run_episode(self.bank,self.train,10,learner);b=run_episode(self.bank,self.train,10,learner)
        self.assertEqual(learner.tick,70);self.assertIsNone(b['windows'][0]['context_used_for_this_action'])
    def test_no_terminal_unapplied_switch_count(self):
        result=run_episode(self.bank,self.val,10,DCTS().freeze(0,10));rows=result['windows']
        self.assertTrue(rows[-1]['terminal']);self.assertIsNone(rows[-1]['next_decision']);self.assertFalse(rows[-1]['switch_applied_after'])
        self.assertEqual(result['summary']['switches'],sum(a['action_id']!=b['action_id'] for a,b in zip(rows,rows[1:])))
    def test_training_prohibited_on_validation_and_test(self):
        for session in (self.val,self.test):
            with self.assertRaises(ValueError): run_episode(self.bank,session,10,DCTS())
    def test_frozen_evaluation_deterministic_and_unchanged(self):
        learner=DCTS();run_episode(self.bank,self.train,10,learner,record=False);model=learner.freeze(1,10);before=asdict(model)
        a=evaluate(self.bank,[self.val],model);b=evaluate(self.bank,[self.val],model)
        self.assertEqual(a,b);self.assertEqual(asdict(model),before);self.assertTrue(a['model_unchanged'])
    def test_evaluation_rejects_mutable_model(self):
        with self.assertRaises(ValueError): evaluate(self.bank,[self.val],DCTS())
    def test_evaluation_rejects_train_or_mixed_splits(self):
        for sessions in ([self.train],[self.val,self.test],[]):
            with self.assertRaises(ValueError): evaluate(self.bank,sessions,DCTS().freeze(0,10))
    def test_window_specific_frozen_model_required(self):
        with self.assertRaises(ValueError): run_episode(self.bank,self.val,5,DCTS().freeze(0,10))
    def test_all_output_windows_are_labeled_and_have_received_only_signals(self):
        result=evaluate(self.bank,[self.val],DCTS().freeze(0,10))
        for r in result['windows']:
            self.assertEqual(r['provenance'],'SIMULATED');self.assertEqual(r['notice'],'NOT PHYSICAL MEASUREMENT')
            self.assertEqual(len(r['received_rssi_dbm']),r['received']);self.assertEqual(len(r['received_snr_db']),r['received'])
            if not r['received']: self.assertIsNone(r['mean_rssi_dbm'])
    def test_discount_applies_only_to_training_decisions(self):
        learner=DCUCB();run_episode(self.bank,self.train,10,learner,record=False);before=repr(learner.__dict__)
        evaluate(self.bank,[self.val],learner.freeze(1,10));self.assertEqual(repr(learner.__dict__),before)
    def test_selection_rejects_test_and_diagnostic_snapshots(self):
        for row in (dict(split='TEST'),dict(split='VALIDATION',selection_eligible=False)):
            with self.assertRaises(ValueError): selection_key(row)
    def test_selection_reliability_before_reward_and_switches_then_epoch(self):
        row=dict(split='VALIDATION',target_window_fraction_mean=.5,simulated_pdr_mean=.6,outage_fraction_mean=.2,
            mean_theoretical_airtime_ms_mean=100,mean_reward_mean=-1,switches_mean=5,epoch=20,learner_seed=7100)
        self.assertLess(selection_key(dict(row,target_window_fraction_mean=.6,mean_reward_mean=-4)),selection_key(row))
        self.assertLess(selection_key(dict(row,switches_mean=4,epoch=100)),selection_key(row))
        self.assertLess(selection_key(dict(row,epoch=10)),selection_key(row))
    def test_small_training_reproduces_snapshots_and_order(self):
        with tempfile.TemporaryDirectory() as d:
            kwargs=dict(epochs=2,selection_epochs=[2],diagnostic_epochs=[1])
            a=train_run(self.bank,[self.train],[self.val],self.config,7100,'DCTS_V1',.98,10,{'fixture':True},d,**kwargs)
            b=train_run(self.bank,[self.train],[self.val],self.config,7100,'DCTS_V1',.98,10,{'fixture':True},d,**kwargs)
            self.assertEqual(a,b);self.assertEqual(a['selected']['epoch'],2)
            self.assertEqual(a['selected']['lifetime_updates'],70)
    def test_small_training_does_not_admit_test_as_validation(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): train_run(self.bank,[self.train],[self.test],self.config,7100,'DCTS_V1',.98,10,{},d)
    def test_switch_dwell_counts_include_holds_and_bootstrap(self):
        rows=[dict(action_id=a) for a in (1,1,27,27,27,1)]
        sw=switching_statistics(rows);self.assertEqual(sw['repeated_same_action_decisions'],3)
        self.assertEqual(sw['action_persistence_fraction'],3/5);self.assertEqual(sw['dwell_run_count'],3)
        self.assertEqual(sw['dwell_windows_distribution']['mean'],2)
    def test_sample_efficiency_marks_missing_q_epochs_without_fabrication(self):
        p6=ROOT/'Results/Phase6/b893b9679aa9eba3a6e79438'
        rows=sample_efficiency([],table(p6/'checkpoint_summary.csv'))
        missing=[r for r in rows if r['availability']=='EXACT_CHECKPOINT_NOT_SAVED']
        self.assertEqual([r['requested_budget_percent'] for r in missing],[25,75])
        self.assertTrue(all(r['simulated_pdr_mean'] is None for r in missing))
        self.assertEqual({r['actual_epoch'] for r in rows if r['requested_budget_percent']==25 and r['actual_epoch'] is not None},{20,30})

if __name__=='__main__': unittest.main()
