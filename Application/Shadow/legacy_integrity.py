"""Preserve Stage A and capture evidence while binding the compatibility patch."""
import json
from .integrity import ROOT, digest, checked_file
from .receiver_integrity import source_hashes as previous_sources


def source_hashes(root=ROOT):
    result=previous_sources(root)
    for name in ['Run_Phase8B_Recorded_Capture_Demo.bat','Tools/Diagnostics/run_phase8b_legacy_tests.py']:
        result[name]=digest((root/name).read_bytes())
    for path in (root/'Tests/Phase8B/fixtures/receiver_com11_20261013').iterdir():
        if path.is_file():result[path.relative_to(root).as_posix()]=digest(path.read_bytes())
    return dict(sorted(result.items()))


def preservation(root=ROOT):
    baseline=json.loads((root/'Documentation/Phase8B_Legacy_Baseline_Manifest.json').read_text(encoding='utf-8'))
    allowed=set(baseline['allowed_living_edits'])
    for name,sha in baseline['hashes'].items():
        path='Documentation/History/Phase8B_StageA/'+name if name in allowed else name
        checked_file(root,path,sha)
    for name,sha in baseline['capture_files'].items():
        checked_file(root,'Tests/Phase8B/fixtures/receiver_com11_20261013/'+name,sha)
    return dict(status='PASS',protected_prior_files=len(baseline['hashes'])-len(allowed),
        archived_living_originals=len(allowed),original_capture_files=len(baseline['capture_files']),
        prior_phase8b_stage_a_build='d22f013f204cb7b9fa2b96f8',catalog_entries=72,
        historical_rows=1752,quarantined_runs=7)
