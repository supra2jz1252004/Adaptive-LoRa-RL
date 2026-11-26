"""Pinned prior evidence, strict experiment configuration and preservation."""
import json
from pathlib import Path
from Application.Baselines.demo import load_build
from Application.Baselines.protocol import load_protocol as phase5_protocol
from Application.Data_Pipeline.core import digest
from . import ACTION_IDS,PHASE5_BUILD,PHASE5_MANIFEST_SHA
from .q_state import state_definition

ROOT=Path(__file__).resolve().parents[2]

def source_hashes(root):
    root=Path(root)
    paths=list((root/'Application').rglob('*.py'))+list((root/'Tests').rglob('*.py'))
    paths+=list((root/'Tools/Diagnostics').glob('*phase6*.py'))
    paths+=[root/'Configuration/phase6.json',root/'Run_Phase6_Q_Demo.bat',root/'Run_Phase6_Q_Training_Summary.bat']
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(paths)}

def load_config(root=ROOT):
    root=Path(root)
    raw=(root/'Configuration/phase6.json').read_bytes();config=json.loads(raw)
    declaration=json.loads((root/'Documentation/Phase6_Predeclared_Protocol.json').read_text(encoding='utf-8'))
    if digest(raw)!=declaration['configuration_sha256'] or config!=declaration['configuration']:
        raise ValueError('Phase6 config no longer matches predeclaration')
    if config['action_ids']!=list(ACTION_IDS) or config['state_definition']['pdr_bins']!=state_definition()['pdr_bins']:
        raise ValueError('Unexpected primary action/state definition')
    if (config['alpha'],config['primary_gamma'],config['gamma_ablations'],config['epochs'],config['checkpoint_every'])!=(.1,.5,[0.,.9],100,10):
        raise ValueError('Primary experiment design mismatch')
    if config['learner_seeds']!=list(range(6100,6105)) or config['hardware_access'] or config['contextual_bandit']:
        raise ValueError('Seed/scope mismatch')
    phase5,sessions=phase5_protocol(root/'Configuration/phase5.json')
    for split,key in [('TRAIN','train_seeds'),('VALIDATION','validation_seeds'),('TEST','test_seeds')]:
        if config[key]!=[s.seed for s in sessions if s.split==split]:raise ValueError('Frozen split changed')
    if phase5['reward']!=config['reward']:raise ValueError('Frozen reward changed')
    return config,sessions

def prior_build(root=ROOT):
    path,manifest=load_build(root,PHASE5_BUILD)
    if digest((path/'manifest.json').read_bytes())!=PHASE5_MANIFEST_SHA:raise ValueError('Frozen Phase5 manifest differs')
    for name,sha in manifest['metadata']['source_sha256'].items():
        if digest((Path(root)/name).read_bytes())!=sha:raise ValueError('Frozen Phase5 source differs: '+name)
    return path,manifest

def preservation(root=ROOT):
    root=Path(root);baseline=json.loads((root/'Documentation/Phase6_Baseline_Manifest.json').read_text(encoding='utf-8'))
    protected={k:v for k,v in baseline['hashes'].items() if k not in baseline['allowed_living_edits']}
    changed=[k for k,v in protected.items() if not (root/k).is_file() or digest((root/k).read_bytes())!=v]
    if changed:raise ValueError('Prior evidence changed: '+repr(changed))
    for name in baseline['allowed_living_edits']:
        if digest((root/'Documentation/History/Phase5'/name).read_bytes())!=baseline['hashes'][name]:raise ValueError('Missing pre-edit archive')
    prior_build(root)
    return dict(status='PASS',prior_files_unchanged=len(protected),archived_living_files=9,
                phase5_build_id=PHASE5_BUILD,phase5_manifest_sha256=PHASE5_MANIFEST_SHA,hardware_access=False)
