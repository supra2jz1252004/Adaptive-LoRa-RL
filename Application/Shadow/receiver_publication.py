"""Reproducible Stage A mock evidence; no previous publication is regenerated."""
import argparse
import json
from pathlib import Path
from Application.Environment.publication import environment_details
from Application.Learning.q_persistence import atomic_versioned
from .integrity import ROOT, digest, json_bytes, model_hashes
from .receiver_integrity import source_hashes, preservation
from .receiver_safety import load_settings
from .receiver_session import LiveShadowSession
from .receiver_fixtures import demonstration
from .receiver_export import documents


def publish(root, report):
    root=Path(root);tests=json.loads(Path(report).read_text(encoding='utf-8'))
    sources=source_hashes(root)
    if (not tests['success'] or tests['source_sha256']!=sources or tests['prior_passed']!=713
            or len(tests['expected_legacy_failures'])!=3 or tests['blocked_hardware_attempts']
            or tests['failures'] or tests['errors'] or tests['skipped'] or tests['unexpected_successes']):
        raise ValueError('Passing exact-source full offline tests required')
    session=LiveShadowSession(root);session.start_mock(demonstration());session.run()
    files=documents(session)
    kept=preservation(root)
    summary={key:tests[key] for key in ['tests_run','passed','phase8b_passed','prior_passed','passed_tests',
        'expected_legacy_failures','failures','errors','skipped','unexpected_successes','blocked_hardware_attempts','success']}
    files['test_summary.json']=json_bytes(summary)
    files['preservation.json']=json_bytes(kept)
    metadata=dict(phase='PHASE8B_STAGE_A',status='PASS',stage_b='NOT AUTHORIZED',schema='8B.0',software='0.8b.0',
        source_sha256=sources,models=model_hashes(root),configuration=load_settings(root),environment=environment_details(),
        hardware_access=False,serial_writes=0,firmware_operations=0,training=False,
        reproduction='.venv\\Scripts\\python.exe -B -m Application.Shadow.receiver_publication --test-report <passing-report.json>')
    identity=dict(metadata=metadata,artifact_sha256={name:digest(raw) for name,raw in sorted(files.items())})
    bid=digest(identity)[:24];folder=root/'Results/Phase8B_StageA'/bid;existed=folder.exists()
    files['manifest.json']=json_bytes(dict(build_id=bid,**identity))
    if existed and {p.name for p in folder.iterdir()}!=set(files): raise ValueError('Existing publication has different file set')
    for name,raw in files.items(): atomic_versioned(folder/name,raw)
    atomic_versioned(root/'Results/Phase8B_StageA/ACTIVE.json',json_bytes(dict(build_id=bid,manifest_sha256=digest(files['manifest.json']))))
    result=dict(status='VERIFIED_EXISTING' if existed else 'CREATED',build_id=bid)
    print(json.dumps(result));return result


if __name__=='__main__':
    from .guards import offline_guard
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--test-report',required=True);args=parser.parse_args()
    with offline_guard():publish(ROOT,args.test_report)
