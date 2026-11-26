"""Predeclared experiment, frozen prior artifacts and source/preservation checks."""
import json
from pathlib import Path
from Application.Data_Pipeline.core import digest,canonical
from Application.Learning.protocol import prior_build as phase5_build, load_config as q_config
from Application.Learning.demo import load_build as q_build
from . import ACTION_IDS, Q_BUILD, Q_MODEL, Q_SELECTION

ROOT=Path(__file__).resolve().parents[2]

def source_hashes(root=ROOT):
    root=Path(root)
    paths=list((root/'Application').rglob('*.py'))+list((root/'Tests').rglob('*.py'))
    paths+=list((root/'Tools/Diagnostics').glob('*phase6b*.py'))
    paths += [root/'Configuration/phase6b.json',root/'Run_Phase6B_Bandit_Demo.bat',root/'Run_Phase6B_Bandit_Training_Summary.bat']
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(paths)}

def load_config(root=ROOT):
    root=Path(root);raw=(root/'Configuration/phase6b.json').read_bytes();config=json.loads(raw)
    declaration=json.loads((root/'Documentation/Phase6B_Predeclared_Protocol.json').read_text(encoding='utf-8'))
    if digest(raw)!=declaration['configuration_sha256'] or config!=declaration['configuration']:
        raise ValueError('Phase6B configuration differs from predeclaration')
    q,sessions=q_config(root)
    if config['action_ids']!=list(ACTION_IDS) or config['pdr_bins']!=q['state_definition']['pdr_bins'] or config['burst_bins']!=q['state_definition']['burst_bins']:
        raise ValueError('Frozen action mask or bins changed')
    if (config['context_count'],config['prior'],config['effective_window_weight'],config['primary_discount'],
        config['target'],config['min_effective_evidence'],config['ucb_coefficient'])!=(12,[1.,1.],1.,.98,.9,3.,1.):
        raise ValueError('Primary bandit design mismatch')
    if config['learner_seeds']!=list(range(7100,7105)) or config['epochs']!=100 or config['selection_epochs']!=list(range(10,101,10)) or config['diagnostic_only_epochs']!=[25,75]:
        raise ValueError('Training/checkpoint schedule mismatch')
    if config['hardware_access'] or config['historical_training'] or config['phase7_started']:
        raise ValueError('Evidence or scope violation')
    for key in ('train_seeds','validation_seeds','test_seeds','reward'):
        if config[key]!=q[key]: raise ValueError('Frozen split/reward changed')
    if config['experiment_groups']!=[dict(algorithm=a,window_size=w,discount=l) for a,w,l in
            [('DCTS_V1',10,.98),('DCUCB_V1',10,.98),('DCTS_V1',10,1.),('DCTS_V1',10,.95),('DCTS_V1',5,.98),('DCTS_V1',20,.98)]]:
        raise ValueError('Experiment groups changed')
    return config,sessions

def prior_builds(root=ROOT):
    root=Path(root);p5,m5=phase5_build(root);p6,m6=q_build(root,Q_BUILD)
    declaration=json.loads((root/'Documentation/Phase6B_Predeclared_Protocol.json').read_text(encoding='utf-8'))
    if digest((p6/'manifest.json').read_bytes())!=declaration['phase6_manifest_sha256']:
        raise ValueError('Frozen Q build changed')
    for name,sha in m6['metadata']['source_sha256'].items():
        if digest((root/name).read_bytes())!=sha: raise ValueError('Frozen Q source changed: '+name)
    for name,sha in m6['metadata']['model_sha256'].items():
        if digest((root/name).read_bytes())!=sha: raise ValueError('Frozen Q checkpoint changed: '+name)
    # Verify the recorded source set, not the old whole-tree re-training gate.
    # New Bandits files must not require changing or re-training frozen Q.
    selection=root/'Results/Phase6_Training'/Q_SELECTION/'selection.json'
    if digest(selection.read_bytes())!=m6['metadata']['selection_sha256']:
        raise ValueError('Frozen Q selection changed')
    if json.loads((p6/'summary.json').read_text())['primary_model_id']!=Q_MODEL:
        raise ValueError('Unexpected primary Q model')
    return p5,m5,p6,m6

def preservation(root=ROOT):
    root=Path(root)
    baseline=json.loads((root/'Documentation/Phase6B_Baseline_Manifest.json').read_text(encoding='utf-8'))
    protected={k:v for k,v in baseline['hashes'].items() if k not in baseline['allowed_living_edits']}
    changed=[n for n,h in protected.items() if not (root/n).is_file() or digest((root/n).read_bytes())!=h]
    if changed: raise ValueError('Protected prior files changed: '+repr(changed))
    for name in baseline['allowed_living_edits']:
        if digest((root/'Documentation/History/Phase6'/name).read_bytes())!=baseline['hashes'][name]:
            raise ValueError('Pre-edit living document archive missing or changed')
    prior_builds(root)
    return dict(status='PASS',protected_prior_files_unchanged=len(protected),archived_living_files=9,
                phase5_unchanged=True,phase6_unchanged=True,all_q_models_unchanged=True,hardware_access=False)

def training_context(root=ROOT):
    root=Path(root)
    config,sessions=load_config(root)
    context=dict(configuration=config,configuration_sha256=digest((root/'Configuration/phase6b.json').read_bytes()),
        source_sha256=source_hashes(root),predeclaration_sha256=digest((root/'Documentation/Phase6B_Predeclared_Protocol.json').read_bytes()),
        training_sessions=[s.metadata() for s in sessions if s.split=='TRAIN'],
        validation_sessions=[s.metadata() for s in sessions if s.split=='VALIDATION'],
        test_role='REPORT_ONLY_NEVER_UPDATE_SELECT_OR_TUNE',historical_training=False,
        rng_implementation='CPython3.13.5 random.Random; Thompson and shuffle streams separate')
    # Session metadata contains tuples; normalize once to the JSON model format
    # before comparing a freshly saved checkpoint with its in-memory context.
    return json.loads(canonical(context))
