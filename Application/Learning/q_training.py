"""Predeclared 25 runs; freeze every validation selection before TEST is enabled."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import random
from Application.Data_Pipeline.core import digest
from . import labels
from .protocol import ROOT,load_config,source_hashes,preservation
from .q_learning import QLearner,coverage
from .q_evaluation import run_episode,evaluate,selection_key
from .q_persistence import save_model,save_selection_receipt,atomic_versioned,json_bytes
from .tapes import TapeBank

def train_run(bank,training,validation,config,seed,gamma,size,context,root,*,epochs=None,checkpoint_every=None):
    if any(s.split!='TRAIN' for s in training) or any(s.split!='VALIDATION' for s in validation):raise ValueError('Strict TRAIN/VALIDATION split required')
    if not training or not validation or set(s.seed for s in training)&set(s.seed for s in validation):raise ValueError('Nonempty disjoint splits required')
    epochs=config['epochs'] if epochs is None else epochs
    checkpoint_every=config['checkpoint_every'] if checkpoint_every is None else checkpoint_every
    learner=QLearner(seed,config['alpha'],gamma,bank.costs);order=random.Random(seed+100000)
    total=epochs*sum(s.attempts//size-1 for s in training);decision=0;curve=[];checkpoints=[];previous_policy=None
    for epoch in range(1,epochs+1):
        shuffled=list(training);order.shuffle(shuffled)
        runs=[]
        for session in shuffled:
            stats=run_episode(bank,session,size,learner,decision_offset=decision,total_decisions=total,record=False)
            decision+=stats['decisions'];runs.append(stats)
        counts={k:sum(r[k] for r in runs) for k in ('windows','attempts','received','target_windows','reward_sum','decisions','td_sum','td_abs_sum','switches')}
        frozen=learner.freeze(epoch,size);cov=coverage(frozen)
        curve.append(dict(**labels(),split='TRAIN',learner_seed=seed,gamma=gamma,window_size=size,epoch=epoch,
            session_order=[s.session_id for s in shuffled],decisions_total=decision,epsilon_first=runs[0]['epsilon_first'],epsilon_last=runs[-1]['epsilon_last'],
            mean_td_error=counts['td_sum']/counts['decisions'],mean_absolute_td_error=counts['td_abs_sum']/counts['decisions'],
            mean_reward=counts['reward_sum']/counts['windows'],cumulative_reward=counts['reward_sum'],
            simulated_pdr=counts['received']/counts['attempts'],target_window_fraction=counts['target_windows']/counts['windows'],
            bootstrap_windows=len(training),**cov))
        if epoch%checkpoint_every==0:
            result=evaluate(bank,validation,frozen);policy=tuple(frozen.choose(s) for s in range(288))
            saved=save_model(root,frozen,context,learner.rng.getstate(),order.getstate())
            row=dict(result['aggregate'],learner_seed=seed,gamma=gamma,epoch=epoch,**saved,
                policy_changes_since_previous_checkpoint=None if previous_policy is None else sum(a!=b for a,b in zip(previous_policy,policy)),
                policy_comparison_state_count=288,**cov)
            checkpoints.append(row);previous_policy=policy
    if decision!=total or sum(sum(row) for row in learner.visits)!=total:raise ValueError('Training decision/visit accounting mismatch')
    return dict(curve=curve,checkpoints=checkpoints,selected=min(checkpoints,key=selection_key))

def train(root=ROOT):
    root=Path(root).resolve();config,sessions=load_config(root);preservation(root)
    training=[s for s in sessions if s.split=='TRAIN'];validation=[s for s in sessions if s.split=='VALIDATION']
    context=dict(configuration_sha256=digest((root/'Configuration/phase6.json').read_bytes()),source_sha256=source_hashes(root),
        predeclaration_sha256=digest((root/'Documentation/Phase6_Predeclared_Protocol.json').read_bytes()),
        configuration=config,training_sessions=[s.metadata() for s in training],validation_sessions=[s.metadata() for s in validation],
        test_prohibition='TEST NEVER UPDATES, SELECTS, TUNES OR CHANGES TRAINING LENGTH',cache='EXACT_MEMOIZED_PHASE4_STEP_WITH_SAVED_PHASE5_TAPES')
    bank=TapeBank(root);curves=[];checkpoints=[];selected=[]
    for size,gammas in [(10,[.5,0.,.9]),(5,[.5]),(20,[.5])]:
        for gamma in gammas:
            for seed in config['learner_seeds']:
                print(f'TRAIN only: window={size} gamma={gamma} learner={seed}',flush=True)
                result=train_run(bank,training,validation,config,seed,gamma,size,context,root)
                curves.extend(result['curve']);checkpoints.extend(result['checkpoints']);selected.append(result['selected'])
                print(f"Frozen validation choice: epoch={result['selected']['epoch']} model={result['selected']['model_id']}",flush=True)
    representatives=[min([r for r in selected if (r['window_size'],r['gamma'])==(size,gamma)],key=selection_key)
                     for size,gamma in [(10,.5),(10,0.),(10,.9),(5,.5),(20,.5)]]
    payload=dict(**labels(),selection_split='VALIDATION',test_evaluated=False,context=context,selected_models=selected,
        representatives=representatives,checkpoints=checkpoints,training_curve=curves,
        primary_gamma=.5,primary_window=10,primary_model_id=representatives[0]['model_id'],
        no_gamma_selection=True,all_replicates_retained=True,no_contextual_bandit=True)
    path=save_selection_receipt(root,payload)
    print(json.dumps(dict(selection=str(path),selection_id=path.parent.name,primary_model_id=representatives[0]['model_id'],test_policy_evaluation_performed=False)),flush=True)
    return path

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args();train()

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard():main()
    except (OSError,ValueError) as error:raise SystemExit('Offline training stopped: '+str(error))
