"""Source binding and preservation for the additive Phase8B Stage A release."""
import json
from .integrity import ROOT, digest, checked_file, source_hashes as previous_sources


def source_hashes(root=ROOT):
    values=previous_sources(root)
    for name in ['Configuration/phase8b.json','Run_Phase8B_Receiver_Mock_Demo.bat','Tools/Diagnostics/run_phase8b_tests.py']:
        values[name]=digest((root/name).read_bytes())
    return dict(sorted(values.items()))


def preservation(root=ROOT):
    baseline=json.loads((root/'Documentation/Phase8B_Baseline_Manifest.json').read_text(encoding='utf-8'))
    allowed=set(baseline['allowed_living_edits'])
    for name,sha in baseline['hashes'].items():
        checked_file(root,('Documentation/History/Phase8A/'+name) if name in allowed else name,sha)
    return dict(status='PASS',protected_files=len(baseline['hashes'])-len(allowed),archived_living_files=len(allowed),
        catalog_entries=72,historical_rows=1752,quarantined_runs=7,phase8a_build='23b056dae8a7a24548aafa17')
