"""Atomic content-addressed posterior snapshots and validation-only selection gate."""
from dataclasses import asdict
import json
from pathlib import Path
import re
from Application.Data_Pipeline.core import digest
from Application.Learning.q_persistence import atomic_versioned,json_bytes
from Application.Learning.q_learning import modeled_costs
from . import labels
from .context import context_definition,action_mask
from .discounted_beta import FrozenBandit
from .protocol import ROOT,training_context,load_config

def model_document(model,context,thompson_rng_state,order_rng_state):
    if not isinstance(model,FrozenBandit): raise ValueError('Only frozen snapshots can be saved')
    payload=dict(**labels(),model=asdict(model),context_definition=context_definition(),action_mask=action_mask(),
        prior=[1.,1.],context=context,thompson_rng_state=thompson_rng_state,order_rng_state=order_rng_state,
        rng_note='DCUCB records an unused Thompson RNG; only session order varies by seed.',
        training_split='TRAIN',validation_split='VALIDATION',test_role='REPORT_ONLY_NEVER_UPDATE_OR_SELECT',
        phase4_build_id='908ddd4dc0c315fa6734c059',phase3_phy_build_id='95d8560778d151706a53d106',
        dataset_sha256='414699cf70f1c7cdad62ce29a42cc427ee7c3dc077dc108786efafc698590718',historical_training=False,
        discount_storage='Snapshot materializes every cell at global update tick; frozen evaluation never ages evidence')
    return dict(model_id=digest(payload)[:24],payload_sha256=digest(payload),payload=payload)

def save_model(root,model,context,thompson_rng_state=None,order_rng_state=None):
    doc=model_document(model,context,thompson_rng_state,order_rng_state)
    root=Path(root).resolve();path=root/'Learned_Models/Phase6B'/(doc['model_id']+'.json')
    atomic_versioned(path,json_bytes(doc))
    return dict(model_id=doc['model_id'],path=path.relative_to(root).as_posix(),sha256=digest(path.read_bytes()))

def load_model(path,*,expected_context=None):
    doc=json.loads(Path(path).read_text(encoding='utf-8'));p=doc['payload']
    if doc['payload_sha256']!=digest(p) or doc['model_id']!=digest(p)[:24]: raise ValueError('Bandit checkpoint hash mismatch')
    if p['context_definition']!=context_definition() or p['action_mask']!=action_mask() or p['prior']!=[1.,1.]:
        raise ValueError('Incompatible bandit context/action/prior schema')
    if any(p.get(k)!=v for k,v in labels().items()) or p['training_split']!='TRAIN' or p['test_role']!='REPORT_ONLY_NEVER_UPDATE_OR_SELECT' or p['historical_training']:
        raise ValueError('Incompatible model version or provenance')
    if expected_context is not None and p['context']!=expected_context: raise ValueError('Model source/config differs')
    m=dict(p['model'])
    for name in ('successes','failures','visits'): m[name]=tuple(map(tuple,m[name]))
    m['costs']=tuple(m['costs']);model=FrozenBandit(**m)
    if model.costs!=modeled_costs(): raise ValueError('Frozen cost model changed')
    return model,doc

def save_selection_receipt(root,payload):
    if payload['selection_split']!='VALIDATION' or payload['test_evaluated']:
        raise ValueError('Selection must precede TEST and use only VALIDATION')
    doc=dict(selection_id=digest(payload)[:24],payload_sha256=digest(payload),payload=payload)
    path=Path(root).resolve()/'Results/Phase6B_Training'/doc['selection_id']/'selection.json'
    atomic_versioned(path,json_bytes(doc));return path

def group_key(row): return row['algorithm'],row['window_size'],row['discount']

def validate_selection_receipt(path,root=ROOT):
    root=Path(root);doc=json.loads(Path(path).read_text(encoding='utf-8'));p=doc['payload']
    if doc['payload_sha256']!=digest(p) or doc['selection_id']!=digest(p)[:24]: raise ValueError('Selection hash mismatch')
    if p['selection_split']!='VALIDATION' or p['test_evaluated'] or p['context']!=training_context(root):
        raise ValueError('Stale source/config or TEST-contaminated selection')
    config,_=load_config(root);groups={group_key(g) for g in config['experiment_groups']}
    expected={(g,seed) for g in groups for seed in config['learner_seeds']}
    selected=p['selected_models'];checkpoints=p['checkpoints'];reps=p['representatives']
    if len(selected)!=30 or {(group_key(r),r['learner_seed']) for r in selected}!=expected:
        raise ValueError('All 30 predeclared learners must be frozen before TEST')
    epochs=set(config['selection_epochs']+config['diagnostic_only_epochs'])
    if len(checkpoints)!=360 or len({r['model_id'] for r in checkpoints})!=360:
        raise ValueError('All 360 eligible/diagnostic snapshots must be retained')
    from .evaluation import selection_key
    by_run={}
    for row in checkpoints:
        identity=(group_key(row),row['learner_seed']);by_run.setdefault(identity,[]).append(row)
        if row['split']!='VALIDATION' or row['selection_eligible']!=(row['epoch'] in config['selection_epochs']):
            raise ValueError('Invalid checkpoint eligibility')
        if not re.fullmatch(r'Learned_Models/Phase6B/[0-9a-f]{24}\.json',row['path']) or Path(row['path']).stem!=row['model_id']:
            raise ValueError('Invalid checkpoint path')
        model_path=root/row['path']
        if digest(model_path.read_bytes())!=row['sha256']: raise ValueError('Checkpoint changed')
        model,_=load_model(model_path,expected_context=p['context'])
        if (model.algorithm,model.window_size,model.discount,model.learner_seed,model.epoch)!=(
            row['algorithm'],row['window_size'],row['discount'],row['learner_seed'],row['epoch']):
            raise ValueError('Checkpoint identity mismatch')
        if model.updates!=model.epoch*12*(360//model.window_size-1): raise ValueError('Checkpoint training-budget mismatch')
    if set(by_run)!=expected or any(len(r)!=12 or {x['epoch'] for x in r}!=epochs for r in by_run.values()):
        raise ValueError('Incomplete checkpoint schedule')
    for r in selected:
        best=min((c for c in by_run[(group_key(r),r['learner_seed'])] if c['selection_eligible']),key=selection_key)
        if r!=best: raise ValueError('Selected checkpoint is not the VALIDATION winner')
    if len(reps)!=6 or {group_key(r) for r in reps}!=groups: raise ValueError('Missing representative group')
    for r in reps:
        if r!=min((c for c in selected if group_key(c)==group_key(r)),key=selection_key):
            raise ValueError('Representative seed was not VALIDATION-selected')
    primary=next(r for r in reps if group_key(r)==('DCTS_V1',10,.98))
    if p['primary_model_id']!=primary['model_id']: raise ValueError('Primary algorithm/discount/window changed')
    return doc
