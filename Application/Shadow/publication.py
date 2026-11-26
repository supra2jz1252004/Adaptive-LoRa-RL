"""Immutable, reproducible offline SHADOW evidence; never republishes earlier phases."""
import argparse,json
from pathlib import Path
from Application.Comparison.publication import atomic
from Application.Environment.publication import environment_details
from . import VERSION,SCHEMA,PHASE7_BUILD,Q_MODEL,DCTS_MODEL,MOCK,HISTORICAL
from .integrity import ROOT,json_bytes,digest,source_hashes,load_config,preservation,verify_phase7
from .engine import create
from .export import trace_files

def publish(root,test_report):
    root=Path(root);tests=json.loads(Path(test_report).read_text(encoding='utf-8'));sources=source_hashes(root)
    if not tests['success'] or tests['source_sha256']!=sources or tests['blocked_hardware_attempts'] or tests['prior_passed']!=629 or len(tests['expected_legacy_failures'])!=3:
        raise ValueError('Passing full exact-source suite with all prior regressions required')
    verify_phase7(root);config=load_config(root);preserved=preservation(root)
    testsummary={k:tests[k] for k in ['tests_run','passed','phase8a_passed','prior_passed','passed_tests','expected_legacy_failures','failures','errors','skipped','unexpected_successes','blocked_hardware_attempts','success']}
    files={};summaries={}
    for mode in [MOCK,HISTORICAL]:
        engine=create(mode,root);summaries[mode]=engine.run()
        for name,raw in trace_files(engine,root).items():files[mode+'/'+name]=raw
    if (summaries[MOCK]['attempts'],summaries[HISTORICAL]['attempts'],summaries[HISTORICAL]['window_count'])!=(150,1752,194):raise ValueError('Accepted source coverage differs')
    files['test_summary.json']=json_bytes(testsummary);files['preservation_check.json']=json_bytes(preserved)
    files['summary.json']=json_bytes(dict(status='PASS',phase='PHASE8A_ONLY_STOP_FOR_REVIEW',sources=summaries,
        radio_control=False,hardware_access=False,training=False,model_updates=False,phase8b_started=False,
        physical_winner=None,ui_technology='Python standard-library loopback HTTP + local HTML/CSS/JavaScript'))
    metadata=dict(dashboard_version=VERSION,event_schema=SCHEMA,configuration_schema=SCHEMA,
        phase7_build_id=PHASE7_BUILD,q_model_id=Q_MODEL,dcts_model_id=DCTS_MODEL,configuration=config,
        source_sha256=sources,environment=environment_details(),test_summary=testsummary,
        commands=[r'Run_Phase8A_Shadow_Demo.bat',r'Run_Phase8A_Shadow_Console.bat --export',
            r'Run_Phase8A_Shadow_Console.bat --mode HISTORICAL_REPLAY --export',
            r'.venv\Scripts\python.exe -B Tools\Diagnostics\run_phase8a_tests.py --environment desktop',
            r'.venv\Scripts\python.exe -B -m Application.Shadow.publication --test-report <passing-exact-source-report.json>'],
        training=False,model_updates=False,radio_control=False)
    identity=dict(metadata=metadata,artifact_sha256={n:digest(b) for n,b in sorted(files.items())});bid=digest(identity)[:24]
    folder=root/'Results/Phase8A'/bid;files['manifest.json']=json_bytes(dict(build_id=bid,**identity));existed=folder.exists()
    if existed and {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}!=set(files):raise ValueError('Immutable publication differs')
    for name,raw in files.items():atomic(folder/name,raw)
    atomic(root/'Results/Phase8A/ACTIVE.json',json_bytes(dict(build_id=bid,manifest_sha256=digest(files['manifest.json']))))
    result=dict(status='VERIFIED_EXISTING' if existed else 'CREATED',build_id=bid,path=str(folder));print(json.dumps(result));return result

if __name__=='__main__':
    from .guards import offline_guard
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--test-report',required=True);args=parser.parse_args()
    try:
        with offline_guard():publish(ROOT,args.test_report)
    except (OSError,ValueError,KeyError,AssertionError) as error:raise SystemExit('Phase8A publication stopped: '+str(error))
