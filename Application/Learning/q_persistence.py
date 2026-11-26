"""Content-addressed atomic checkpoints; frozen schema and lineage validation."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import tempfile
from Application.Data_Pipeline.core import digest,canonical
from . import ACTION_IDS,PHASE5_BUILD,labels
from .q_state import state_definition,action_mask
from .q_learning import FrozenQ,modeled_costs
from .protocol import ROOT,source_hashes

def atomic_versioned(path,raw):
    path=Path(path)
    if path.resolve()!=path.absolute():raise ValueError('Redirected output path prohibited')
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Immutable file differs; refusing overwrite')
        return 'VERIFIED_EXISTING'
    name=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.phase6_',suffix='.tmp',delete=False) as handle:
            name=Path(handle.name);handle.write(raw);handle.flush();os.fsync(handle.fileno())
        try:os.link(name,path)  # Atomic exclusive name creation; never replaces an existing artifact.
        except FileExistsError:
            if path.read_bytes()!=raw:raise ValueError('Concurrent immutable file differs')
        return 'CREATED'
    finally:
        if name is not None and name.exists():name.unlink()  # Only this exact owned temporary file.

def json_bytes(value):return (canonical(value)+'\n').encode('utf-8')

def model_document(model,context,rng_state=None,order_rng_state=None):
    if not isinstance(model,FrozenQ):raise ValueError('Only frozen checkpoints can be persisted')
    payload=dict(**labels(),model=asdict(model),state_definition=state_definition(),action_mask=action_mask(),context=context,
        learner_rng_state=rng_state,order_rng_state=order_rng_state,
        training_split='TRAIN',validation_split='VALIDATION',test_role='REPORT_ONLY_NEVER_UPDATE_OR_SELECT',
        phase4_build_id='908ddd4dc0c315fa6734c059',phase3_phy_build_id='95d8560778d151706a53d106',
        dataset_sha256='414699cf70f1c7cdad62ce29a42cc427ee7c3dc077dc108786efafc698590718',historical_training=False)
    return dict(model_id=digest(payload)[:24],payload_sha256=digest(payload),payload=payload)

def save_model(root,model,context,rng_state=None,order_rng_state=None):
    document=model_document(model,context,rng_state,order_rng_state)
    path=Path(root).resolve()/'Learned_Models/Phase6'/(document['model_id']+'.json')
    atomic_versioned(path,json_bytes(document))
    return dict(model_id=document['model_id'],path=path.relative_to(Path(root).resolve()).as_posix(),sha256=digest(path.read_bytes()))

def load_model(path,*,expected_context=None):
    doc=json.loads(Path(path).read_text(encoding='utf-8'));p=doc['payload']
    if doc['payload_sha256']!=digest(p) or doc['model_id']!=digest(p)[:24]:raise ValueError('Checkpoint integrity mismatch')
    if p['state_definition']!=state_definition() or p['action_mask']!=action_mask():raise ValueError('Incompatible state/action schema')
    if any(p.get(k)!=v for k,v in labels().items()) or p['training_split']!='TRAIN' or p['test_role']!='REPORT_ONLY_NEVER_UPDATE_OR_SELECT' or p['historical_training']:
        raise ValueError('Incompatible model provenance/version')
    if expected_context is not None and p['context']!=expected_context:raise ValueError('Model source/config context differs')
    m=p['model'];model=FrozenQ(tuple(map(tuple,m['q'])),tuple(map(tuple,m['visits'])),tuple(m['costs']),m['alpha'],m['gamma'],m['learner_seed'],m['epoch'],m['window_size'])
    if model.costs!=modeled_costs():raise ValueError('Checkpoint cost model differs')
    return model,doc

def save_selection_receipt(root,payload):
    if payload['selection_split']!='VALIDATION' or payload['test_evaluated']:raise ValueError('Selection must precede TEST')
    doc=dict(selection_id=digest(payload)[:24],payload_sha256=digest(payload),payload=payload)
    path=Path(root).resolve()/'Results/Phase6_Training'/doc['selection_id']/'selection.json'
    atomic_versioned(path,json_bytes(doc))
    return path

def validate_selection_receipt(path,root=ROOT):
    path=Path(path);doc=json.loads(path.read_text(encoding='utf-8'));p=doc['payload']
    if doc['payload_sha256']!=digest(p) or doc['selection_id']!=digest(p)[:24]:raise ValueError('Selection integrity mismatch')
    if p['selection_split']!='VALIDATION' or p['test_evaluated'] or p['context']['source_sha256']!=source_hashes(root):raise ValueError('Stale or TEST-contaminated model selection')
    if p['context']['configuration_sha256']!=digest((Path(root)/'Configuration/phase6.json').read_bytes()):raise ValueError('Selection/config mismatch')
    if len(p['selected_models'])!=25 or len(p['representatives'])!=5:raise ValueError('All predeclared learner runs must be frozen before TEST')
    expected={(size,gamma,seed) for size,gammas in [(10,(.5,0.,.9)),(5,(.5,)),(20,(.5,))] for gamma in gammas for seed in range(6100,6105)}
    if {(r['window_size'],r['gamma'],r['learner_seed']) for r in p['selected_models']}!=expected:raise ValueError('Missing/extra experiment group')
    from .q_evaluation import selection_key
    checkpoint_ids={r['model_id'] for r in p['checkpoints']}
    if len(p['checkpoints'])!=250 or len(checkpoint_ids)!=250:raise ValueError('Every checkpoint must be retained')
    for row in p['selected_models']:
        model_path=Path(root)/row['path']
        if digest(model_path.read_bytes())!=row['sha256']:raise ValueError('Selected model changed')
        model,_=load_model(model_path,expected_context=p['context'])
        if (model.epoch,model.learner_seed,model.gamma,model.window_size)!=(row['epoch'],row['learner_seed'],row['gamma'],row['window_size']):raise ValueError('Model selection identity mismatch')
        candidates=[c for c in p['checkpoints'] if (c['learner_seed'],c['gamma'],c['window_size'])==(model.learner_seed,model.gamma,model.window_size)]
        if len(candidates)!=10 or min(candidates,key=selection_key)['model_id']!=row['model_id']:raise ValueError('Checkpoint is not validation-selected')
    for group in p['representatives']:
        candidates=[r for r in p['selected_models'] if (r['gamma'],r['window_size'])==(group['gamma'],group['window_size'])]
        if min(candidates,key=selection_key)['model_id']!=group['model_id']:raise ValueError('Replicate is not validation-selected')
    return doc
