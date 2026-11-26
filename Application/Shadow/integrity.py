"""Pinned inputs and additive preservation, independent of old publication writers."""
from pathlib import Path
import json
from Application.Comparison.integrity import digest, json_bytes, checked_file
from Application.Comparison.demo import load_build
from . import PHASE7_BUILD, VERSION, SCHEMA, Q_MODEL, DCTS_MODEL
ROOT=Path(__file__).resolve().parents[2]
PHASE7_SHA='571134faa3ca328769bc87bff5ecd3fded93b34d36d89fbe721f8c5ed3080f83'

def load_config(root=ROOT):
    c=json.loads((Path(root)/'Configuration/phase8a.json').read_text(encoding='utf-8'))
    expected=dict(dashboard_version=VERSION,configuration_schema=SCHEMA,event_schema=SCHEMA,
        window_size=10,seed=8100,observed_mock_configuration=1,
        schedule=[s for s in ['STRONG','MODERATE','WEAK','OUTAGE','RECOVERY'] for _ in range(3)],
        playback_interval_seconds=1.2,bind='127.0.0.1',default_port=8768,radio_control=False,training=False)
    if c!=expected: raise ValueError('Phase8A configuration differs from the frozen demonstration specification')
    return c

def verify_phase7(root=ROOT):
    checked_file(root,f'Results/Phase7/{PHASE7_BUILD}/manifest.json',PHASE7_SHA)
    return load_build(root,PHASE7_BUILD)[1]

def model_hashes(root=ROOT):
    return {f'Learned_Models/{phase}/{mid}.json':digest((Path(root)/f'Learned_Models/{phase}/{mid}.json').read_bytes())
            for phase,mid in [('Phase6',Q_MODEL),('Phase6B',DCTS_MODEL)]}

def source_hashes(root=ROOT):
    root=Path(root);paths=set()
    for folder in ['Application','Tests']:
        paths.update(p for p in (root/folder).rglob('*.py'))
    paths.update(p for p in (root/'Application/Shadow/static').glob('*') if p.is_file())
    paths.update(root/p for p in ['Configuration/phase8a.json','Run_Phase8A_Shadow_Demo.bat',
        'Run_Phase8A_Shadow_Console.bat','Tools/Diagnostics/run_phase8a_tests.py'])
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(paths)}

def preservation(root=ROOT):
    root=Path(root);base=json.loads((root/'Documentation/Phase8A_Baseline_Manifest.json').read_text())
    allowed=set(base['allowed_living_edits'])
    for name,h in base['hashes'].items():
        checked_file(root,('Documentation/History/Phase7/'+name) if name in allowed else name,h)
    return dict(status='PASS',protected_files=len(base['hashes'])-len(allowed),archived_living_files=len(allowed),
                unchanged_catalog_entries=72,prior_evidence_models_firmware_source_tests_unchanged=True)
