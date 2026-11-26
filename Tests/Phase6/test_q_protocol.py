from dataclasses import replace
import inspect
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from Application.Baselines.protocol import paired_environment,channel_tape
from Application.Environment.reward import RewardModel
from Application.Data_Pipeline.core import digest
from Application.Learning.protocol import ROOT,load_config,preservation,prior_build
from Application.Learning.tapes import TapeBank,CachedEpisode
from Application.Learning.q_learning import QLearner
from Application.Learning.q_state import Observation,encode
from Application.Learning.q_evaluation import run_episode,evaluate,selection_key
from Application.Learning.q_training import train_run

class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,cls.sessions=load_config();cls.bank=TapeBank()
        cls.train=next(s for s in cls.sessions if s.split=='TRAIN');cls.valid=next(s for s in cls.sessions if s.split=='VALIDATION')
    def learner(self):return QLearner(costs=self.bank.costs)
    def test_pinned_phase5_hash(self):
        path,_=prior_build();self.assertEqual(path.name,'f0435d7a6d09ccdf32268391')
    def test_prior1064_files_unchanged(self):self.assertEqual(preservation()['prior_files_unchanged'],1064)
    def test_config_matches_predeclaration(self):
        self.assertEqual(self.config['epochs'],100);self.assertEqual(self.config['learner_seeds'],list(range(6100,6105)))
    def test_unique_whole_session_splits(self):
        self.assertEqual(len({s.seed for s in self.sessions}),30)
        self.assertEqual([s.seed for s in self.sessions if s.split=='TEST'],list(range(3000,3012)))
    def test_test_tapes_locked_before_selection(self):
        with self.assertRaises(ValueError):self.bank.windows(next(s for s in self.sessions if s.split=='TEST'),10)
    def test_fake_selection_cannot_unlock_test(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'selection.json';p.write_text('{}',encoding='utf-8')
            with self.assertRaises((ValueError,KeyError)):TapeBank(test_authorization=p)
    def test_saved_channel_matches_phase5_generator(self):
        self.assertEqual(digest(channel_tape(self.train)),self.bank.tapes[self.train.session_id]['channel_sha256'])
    def test_changed_schedule_rejected(self):
        with self.assertRaises(ValueError):self.bank.windows(replace(self.train,regimes=tuple(reversed(self.train.regimes))),10)
    def test_changed_session_split_rejected(self):
        with self.assertRaises(ValueError):self.bank.windows(replace(self.train,split='VALIDATION'),10)
    def test_cache_matches_uncached_mixed_action_trace(self):
        for size in (5,10,20):
            cached=CachedEpisode(self.bank,self.train,size);env,_=paired_environment(self.train,size)
            for index in range(360//size):
                action=(1,66,27,9,63,42)[index%6]
                sample,obs=cached.step(action);original=env.step(action)
                expected=''.join('1' if a['evidence_type']=='DIRECT_RECEIVED' else '0' for a in original['attempts'])
                self.assertEqual(sample.mask,expected);self.assertEqual(obs.trailing_loss_burst,original['state_after']['current_loss_burst'])
                self.assertEqual(sample.reward,original['reward']['value']);self.assertEqual(sample.cost,original['cost']['normalized_cost'])
                self.assertAlmostEqual(cached.elapsed,env.time_s,places=8)
                self.assertEqual(sample.rssi,tuple(a['rssi_dbm'] for a in original['attempts'] if a['evidence_type']=='DIRECT_RECEIVED'))
                self.assertEqual(obs.state(),encode(original['state_after']['recent_pdr'],original['state_after']['current_loss_burst'],action))
    def test_cache_does_not_change_physics_source(self):
        _,manifest=prior_build();name='Application/Simulation/environment.py'
        self.assertEqual(digest((ROOT/name).read_bytes()),manifest['metadata']['source_sha256'][name])
    def test_episode_rejects_action_outside_mask(self):
        with self.assertRaises(ValueError):CachedEpisode(self.bank,self.train,10).step(4)
    def test_episode_terminal_no_wraparound(self):
        e=CachedEpisode(self.bank,self.train,20)
        for _ in range(18):e.step(1)
        with self.assertRaises(ValueError):e.step(1)
    def test_bootstrap_no_fake_state_or_update(self):
        learner=self.learner();run=run_episode(self.bank,self.train,10,learner,total_decisions=35)
        self.assertIsNone(run['windows'][0]['state_used_for_this_action']);self.assertEqual(run['windows'][0]['action_id'],1)
        self.assertFalse(run['windows'][0]['q_updated']);self.assertEqual(sum(sum(r) for r in learner.visits),35)
    def test_reward_belongs_to_next_window(self):
        learner=self.learner();calls=[];update=learner.update
        def capture(*args,**kwargs):calls.append((args,kwargs));return update(*args,**kwargs)
        with patch.object(learner,'update',side_effect=capture):r=run_episode(self.bank,self.train,10,learner,total_decisions=35)
        for i,(args,kw) in enumerate(calls,1):
            self.assertEqual(args[:4],(r['windows'][i-1]['state_after'],r['windows'][i]['action_id'],r['windows'][i]['reward'],r['windows'][i]['state_after']))
    def test_only_last_window_terminal_update(self):
        learner=self.learner();flags=[];update=learner.update
        def capture(*args,**kwargs):flags.append(kwargs['terminal']);return update(*args,**kwargs)
        with patch.object(learner,'update',side_effect=capture):run_episode(self.bank,self.train,10,learner,total_decisions=35)
        self.assertEqual(flags,[False]*34+[True])
    def test_chronology_and_switch_counts(self):
        r=run_episode(self.bank,self.valid,10,self.learner().freeze(0,10))
        self.assertEqual([w['first_attempt'] for w in r['windows']],list(range(1,361,10)))
        self.assertEqual(r['summary']['switches'],sum(a['action_id']!=b['action_id'] for a,b in zip(r['windows'],r['windows'][1:])))
        self.assertFalse(r['windows'][-1]['switch_applied_after'])
    def test_validation_no_model_or_visit_change(self):
        model=self.learner().freeze(0,10);before=digest(dict(q=model.q,visits=model.visits))
        result=evaluate(self.bank,[self.valid],model)
        self.assertTrue(result['model_unchanged']);self.assertEqual(before,digest(dict(q=model.q,visits=model.visits)))
        self.assertTrue(all(not w['q_updated'] and w['epsilon_for_next_action']==0 for w in result['windows']))
    def test_mutable_learner_cannot_run_validation(self):
        with self.assertRaises(ValueError):run_episode(self.bank,self.valid,10,self.learner(),total_decisions=35)
    def test_wrong_window_policy_rejected(self):
        with self.assertRaises(ValueError):run_episode(self.bank,self.valid,5,self.learner().freeze(0,10))
    def test_bootstrap_counts_in_comparative_metrics(self):
        result=evaluate(self.bank,[self.valid],self.learner().freeze(0,10))
        self.assertEqual(result['sessions'][0]['attempted_packets'],360);self.assertEqual(len(result['windows']),36)
    def test_missing_signals_never_fabricated(self):
        r=run_episode(self.bank,self.valid,10,self.learner().freeze(0,10))
        for w in r['windows']:
            self.assertEqual(len(w['received_rssi_dbm']),w['received'])
            if w['outage']:self.assertIsNone(w['mean_rssi_dbm']);self.assertIsNone(w['mean_snr_db'])
    def test_same_reward4_cost(self):
        reward=RewardModel();sample=self.bank.windows(self.train,10)[0][27]
        cost=reward.cost(27,'SIMULATED');self.assertEqual(cost['normalized_cost'],sample.cost)
        self.assertEqual(reward.evaluate(sample.pdr,sample.cost,'SIMULATED',censored=False,complete=True)['value'],sample.reward)
    def test_selection_rejects_test(self):
        with self.assertRaises(ValueError):selection_key(dict(split='TEST'))
    def test_selection_reliability_precedes_reward(self):
        a=dict(split='VALIDATION',target_window_fraction_mean=.5,simulated_pdr_mean=.6,outage_fraction_mean=.1,mean_theoretical_airtime_ms_mean=10,mean_reward_mean=-3,epoch=20,learner_seed=1)
        b=dict(a,target_window_fraction_mean=.4,mean_reward_mean=1)
        self.assertLess(selection_key(a),selection_key(b))
        self.assertLess(selection_key(dict(a,epoch=10)),selection_key(a))
    def test_seeded_training_reproducible_with_checkpoints(self):
        with tempfile.TemporaryDirectory() as d:
            kwargs=dict(bank=self.bank,training=[self.train],validation=[self.valid],config=self.config,seed=6100,gamma=.5,size=10,context={},root=d,epochs=2,checkpoint_every=1)
            a=train_run(**kwargs);b=train_run(**kwargs)
            self.assertEqual(a,b);self.assertEqual(a['curve'][-1]['total_updates'],70)
            self.assertAlmostEqual(a['curve'][-1]['epsilon_last'],.03)
    def test_training_rejects_heldout_sessions(self):
        with self.assertRaises(ValueError):train_run(self.bank,[self.valid],[self.train],self.config,6100,.5,10,{},ROOT,epochs=1,checkpoint_every=1)
    def test_train_and_validation_states_never_receive_regime(self):
        self.assertNotIn('regime',inspect.getsource(QLearner));self.assertNotIn('regime',Observation.__dataclass_fields__)

if __name__=='__main__':unittest.main()
