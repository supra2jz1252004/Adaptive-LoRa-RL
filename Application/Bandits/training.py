"""Thirty predeclared offline runs; all selections persisted before TEST unlocks."""
import argparse
import json
from pathlib import Path
import random
from . import labels
from .protocol import ROOT,load_config,preservation,training_context
from .thompson import DCTS
from .ucb import DCUCB
from .discounted_beta import coverage
from .evaluation import run_episode,evaluate,selection_key
from .persistence import save_model,load_model,save_selection_receipt,group_key
from .tapes import TapeBank

def train_run(bank,training,validation,config,seed,algorithm,discount,size,context,root,*,epochs=None,selection_epochs=None,diagnostic_epochs=None):
    if not training or not validation or any(s.split!='TRAIN' for s in training) or any(s.split!='VALIDATION' for s in validation):
        raise ValueError('Only nonempty TRAIN/VALIDATION groups admitted')
    if {s.seed for s in training}&{s.seed for s in validation}: raise ValueError('Overlapping split seeds')
    epochs=config['epochs'] if epochs is None else epochs
    eligible=config['selection_epochs'] if selection_epochs is None else selection_epochs
    diagnostic=config['diagnostic_only_epochs'] if diagnostic_epochs is None else diagnostic_epochs
    if not eligible or any(e>epochs or e<1 for e in eligible+diagnostic) or set(eligible)&set(diagnostic):
        raise ValueError('Invalid eligible/diagnostic checkpoint schedule')
    classes={'DCTS_V1':DCTS,'DCUCB_V1':DCUCB}
    if algorithm not in classes: raise ValueError('Unrecognized algorithm')
    learner=classes[algorithm](seed,discount,bank.costs);order=random.Random(seed+100000)
    curve=[];checkpoints=[];previous_policy=None
    for epoch in range(1,epochs+1):
        shuffled=list(training);order.shuffle(shuffled)
        runs=[run_episode(bank,s,size,learner,record=False) for s in shuffled]
        counts={k:sum(r[k] for r in runs) for k in ('windows','attempts','received','target_windows','reward_sum','decisions','switches')}
        frozen=learner.freeze(epoch,size);cov=coverage(frozen)
        curve.append(dict(**labels(),split='TRAIN',algorithm=algorithm,learner_seed=seed,discount=discount,window_size=size,epoch=epoch,
            session_order=[s.session_id for s in shuffled],mean_reward=counts['reward_sum']/counts['windows'],
            cumulative_reward=counts['reward_sum'],simulated_pdr=counts['received']/counts['attempts'],
            target_window_fraction=counts['target_windows']/counts['windows'],switches=counts['switches'],
            bootstrap_windows=len(training),**cov))
        if epoch in eligible or epoch in diagnostic:
            result=evaluate(bank,validation,frozen);policy=tuple(frozen.choose(c) for c in range(12))
            saved=save_model(root,frozen,context,learner.rng.getstate(),order.getstate())
            reloaded,_=load_model(Path(root)/saved['path'],expected_context=context)
            if reloaded!=frozen: raise ValueError('Checkpoint round-trip differs')
            checkpoints.append(dict(result['aggregate'],algorithm=algorithm,learner_seed=seed,discount=discount,epoch=epoch,
                selection_eligible=epoch in eligible,diagnostic_only=epoch in diagnostic,**saved,**cov,
                policy_changes_since_previous_snapshot=None if previous_policy is None else sum(a!=b for a,b in zip(previous_policy,policy))))
            previous_policy=policy
    if learner.tick!=epochs*sum(s.attempts//size-1 for s in training): raise ValueError('Training-update accounting differs')
    return dict(curve=curve,checkpoints=checkpoints,selected=min((c for c in checkpoints if c['selection_eligible']),key=selection_key))

def train(root=ROOT):
    root=Path(root).resolve();config,sessions=load_config(root);preservation(root)
    context=training_context(root);bank=TapeBank(root)
    training=[s for s in sessions if s.split=='TRAIN'];validation=[s for s in sessions if s.split=='VALIDATION']
    curves=[];checkpoints=[];selected=[];representatives=[]
    for group in config['experiment_groups']:
        algorithm,size,discount=group_key(group);group_results=[]
        for seed in config['learner_seeds']:
            print(f'TRAIN only: {algorithm} window={size} lambda={discount} learner={seed}',flush=True)
            result=train_run(bank,training,validation,config,seed,algorithm,discount,size,context,root)
            curves.extend(result['curve']);checkpoints.extend(result['checkpoints']);selected.append(result['selected']);group_results.append(result['selected'])
            print(f"Frozen VALIDATION choice: epoch={result['selected']['epoch']} model={result['selected']['model_id']}",flush=True)
        representatives.append(min(group_results,key=selection_key))
        # Primary group precedes all sensitivity runs and is round-trip/validation tested above.
        print(f'Group frozen: {algorithm} window={size} lambda={discount}; TEST still locked',flush=True)
    primary=next(r for r in representatives if group_key(r)==('DCTS_V1',10,.98))
    payload=dict(**labels(),selection_split='VALIDATION',test_evaluated=False,context=context,selected_models=selected,
        representatives=representatives,checkpoints=checkpoints,training_curve=curves,primary_model_id=primary['model_id'],
        primary_algorithm='DCTS_V1',primary_discount=.98,primary_window=10,all_replicates_retained=True,
        algorithms_not_selected_using_test=True,phase7_started=False)
    path=save_selection_receipt(root,payload)
    print(json.dumps(dict(selection=str(path),selection_id=path.parent.name,primary_model_id=primary['model_id'],test_policy_evaluation_performed=False)),flush=True)
    return path

def main():
    argparse.ArgumentParser(description=__doc__).parse_args();train()

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard(): main()
    except (OSError,ValueError) as error: raise SystemExit('Offline Phase6B training stopped: '+str(error))
