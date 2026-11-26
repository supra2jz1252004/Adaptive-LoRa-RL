"""Content-addressed Phase 4 artifacts. Exclusive creation; existing bytes verified."""
import argparse
from collections import Counter
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
from Application.Data_Pipeline.core import canonical, digest
from Application.Replay.archive import Phase2Archive
from Application.Replay.environment import ObservedReplay, RecordedReplay
from Application.Simulation.environment import SimulatedEnvironment
from Application.Simulation import SIMULATOR_VERSION
from . import VERSION, STATE_VERSION, REWARD_VERSION, ACTION_VERSION, PHASE2_BUILD, PHASE3_BUILD
from .actions import action_set
from .reward import RewardConfig, RewardModel
from .demo import display

ROOT=Path(__file__).resolve().parents[2]


def source_hashes(root):
    root=Path(root)
    paths=list((root/'Application').rglob('*.py'))+list((root/'Tests').rglob('*.py'))
    paths += [root/'Tools/Diagnostics/run_phase4_tests.py',root/'Configuration/phase4.json',
              root/'Run_Phase4_Replay_Demo.bat',root/'Run_Phase4_Simulated_Demo.bat']
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(paths)}


def environment_details():
    return dict(python=platform.python_version(),implementation=platform.python_implementation(),
                platform=platform.platform(),dependencies={p:importlib.metadata.version(p) for p in ('pip','pyserial')},
                isolated_environment=sys.prefix!=sys.base_prefix,added_dependencies=[])


def prior_integrity(root):
    root=Path(root)
    baseline=json.loads((root/'Documentation/Phase4_Baseline_Manifest.json').read_text(encoding='utf-8'))
    allowed=set(baseline['allowed_living_edits'])
    mismatches=[name for name,sha in baseline['hashes'].items() if name not in allowed and
                (not (root/name).is_file() or digest((root/name).read_bytes())!=sha)]
    if mismatches:raise ValueError('Protected prior content changed: '+repr(mismatches))
    return dict(status='PASS',protected_files_verified=len(baseline['hashes'])-len(allowed),
                allowed_living_edits=sorted(allowed),baseline_sha256=digest((root/'Documentation/Phase4_Baseline_Manifest.json').read_bytes()))


def test_summary(report, root):
    if not report['success'] or report['source_sha256']!=source_hashes(root):
        raise ValueError('A successful test report for the exact current sources is required')
    if report['prior_passed']!=180 or len(report['expected_legacy_failures'])!=3:
        raise ValueError('Prior regression suite is incomplete')
    if report['blocked_hardware_attempts'] or report['hardware_io_performed']:
        raise ValueError('Offline gate failed')
    keys=('tests_run','passed','phase4_passed','prior_passed','passed_tests','expected_legacy_failures',
          'failures','errors','unexpected_successes','skipped','success','blocked_hardware_attempts')
    return {k:report[k] for k in keys}


def json_bytes(value):
    return (canonical(value)+'\n').encode('utf-8')


def jsonl_bytes(rows):
    return ''.join(canonical(row)+'\n' for row in rows).encode('utf-8')


def save_immutable(root, artifacts, metadata):
    root=Path(root).resolve()
    if 'manifest.json' in artifacts or any(Path(name).name!=name or '/' in name or '\\' in name for name in artifacts):
        raise ValueError('Artifact must be an unreserved leaf filename')
    artifact_sha256={name:digest(raw) for name,raw in sorted(artifacts.items())}
    identity=dict(metadata=metadata,artifact_sha256=artifact_sha256)
    identifier=digest(identity)[:24]
    base=root/'Results/Phase4'
    if base.resolve()!=base or base.parent.resolve()!=base.parent:
        raise ValueError('Redirected Phase 4 output directory prohibited')
    dest=base/identifier
    if dest.resolve()!=dest:
        raise ValueError('Redirected build directory prohibited')
    manifest=json_bytes(dict(build_id=identifier,**identity))
    complete=dict(artifacts,**{'manifest.json':manifest})
    if dest.exists():
        actual={p.name for p in dest.iterdir()}
        if actual!=set(complete) or any(not (dest/k).is_file() or (dest/k).read_bytes()!=v for k,v in complete.items()):
            raise ValueError('Existing immutable build differs; refusing overwrite')
        return identifier, dest, 'VERIFIED_EXISTING'
    base.mkdir(parents=True,exist_ok=True)
    dest.mkdir()
    # Manifest is written last. Interrupted publications remain visible and are never overwritten.
    for name,raw in complete.items():
        if Path(name).name!=name:raise ValueError('Artifact must be a leaf filename')
        with (dest/name).open('xb') as f:f.write(raw)
    return identifier,dest,'CREATED'


def publish(root, test_report):
    root=Path(root)
    report=json.loads(Path(test_report).read_text(encoding='utf-8'))
    tests=test_summary(report,root)
    integrity=prior_integrity(root)
    archive=Phase2Archive(root)
    settings=json.loads((root/'Configuration/phase4.json').read_text(encoding='utf-8'))
    reward=RewardModel(RewardConfig(**settings['reward']))
    artifacts={}
    runs=archive.table('run','HISTORICAL')
    records=archive.table('attempt_evidence','HISTORICAL')
    attempts=[r for r in records if r['is_attempt']]
    received=sum(r['evidence_type']=='DIRECT_RECEIVED' for r in attempts)
    historical=dict(runs_replayed=len(runs),runs_with_windows=0,
                    quarantined_runs=sum(r['status']=='QUARANTINE_PILOT' for r in archive.table('run_quality','HISTORICAL')),
                    raw_attempts=len(attempts),received=received,recorded_missed=len(attempts)-received,
                    admitted_attempts_per_size=sum(r['window_admissible'] for r in records),
                    unknown_interval_markers=sum(r['evidence_type']=='UNKNOWN_CENSORED' for r in records),
                    unknown_packet_cardinality=None,windows={})
    first_replay=None
    for size in (5,10,20):
        results=[]
        for run in runs:
            env=ObservedReplay(archive,run['source_run_id'],session_id=run['source_session_id'],size=size,reward=reward)
            while not env.done:
                if env.boundary_pending:env.advance_boundary()
                result=env.step_observed()
                results.append(result)
        if size==10:first_replay=results[0]
        windows=[r['outcome'] for r in results]
        historical['windows'][str(size)]=dict(total=len(results),complete=sum(w['complete'] for w in windows),
            partial=sum(not w['complete'] for w in windows),represented_attempts=sum(w['attempts'] for w in windows),
            censored=sum(w['censored'] for w in windows),scalar_rewards_issued=sum(r['reward']['value'] is not None for r in results),
            action_coverage=sorted({r['action']['catalog_id'] for r in results}),
            zero_reception_complete=sum(w['complete'] and w['received']==0 for w in windows))
        artifacts[f'observed_replay_windows_{size}.jsonl']=jsonl_bytes(results)
    historical['runs_with_windows']=len({w['source_run_id'] for w in archive.windows(10)})
    evidence=[dict(provenance='OBSERVED_REPLAY',record=r) for r in archive.table('attempt_evidence','HISTORICAL')]
    artifacts['observed_evidence.jsonl']=jsonl_bytes(evidence)
    artifacts['observed_provenance.json']=json_bytes([
        ObservedReplay(archive,r['source_run_id']).get_provenance() for r in runs])
    # Phase 1 mock capture remains separate, including no-attempt segments and transport events.
    mock_run=archive.table('run','SIMULATED')[0]
    mock=RecordedReplay(archive,mock_run['source_run_id'],domain='SIMULATED')
    artifacts['phase1_mock_evidence_SIMULATED.jsonl']=jsonl_bytes(mock.iter_evidence())
    artifacts['phase1_mock_provenance_SIMULATED.json']=json_bytes(dict(
        provenance='SIMULATED',metadata=mock.get_provenance(),transport_events=archive.table('transport_event','SIMULATED')))
    simulated={}
    first_sim=None
    for size in (5,10,20):
        env=SimulatedEnvironment(seed=settings['seed'],size=size,reward=reward)
        tape=settings['simulation_demo_action_tape']
        results=[env.step(tape[i%len(tape)]) for i in range(len(env.schedule))]
        simulated[str(size)]=dict(provenance='SIMULATED',windows=len(results),attempts=sum(len(r['attempts']) for r in results),
                                  metadata=env.metadata(),action_tape=tape,policy_benchmark=False)
        artifacts[f'scenario_SIMULATED_windows_{size}.jsonl']=jsonl_bytes(results)
        if size==10:first_sim=results[0]
    splits=dict(fitting_performed=False,random_row_split=False,assignments=archive.table('split_metadata'),
                interpretation='Original grouped metadata preserved as UNASSIGNED. Demonstration only; no training/test outcomes claimed.')
    artifacts['split_manifest.json']=json_bytes(splits)
    artifacts['action_interfaces.json']=json_bytes([action_set(n) for n in ('full72','provisional_original24','provisional_bw_cr24')])
    artifacts['reward_configuration.json']=json_bytes(reward.metadata())
    artifacts['test_summary.json']=json_bytes(tests)
    artifacts['preservation_check.json']=json_bytes(integrity)
    artifacts['demo_observed.txt']=display(first_replay).encode('utf-8')
    artifacts['demo_SIMULATED.txt']=display(first_sim).encode('utf-8')
    summary=dict(status='PASS',phase='PHASE_4_ONLY_STOP_FOR_REVIEW',historical=historical,
                 simulated=simulated,hardware_access=False,training_performed=False,algorithm_winner=None,
                 limitations=['Historical exploratory/censored, five actions only, no historical reward admitted.',
                              '32-byte payload cost is an explicit assumption; no measured RF airtime or electrical energy.',
                              'Simulator is heuristic, uncalibrated; no long-range reliability or policy comparison.',
                              'Legacy recovery unsafe; durable physical attempt accounting remains incomplete.'])
    artifacts['summary.json']=json_bytes(summary)
    metadata=dict(software_version=VERSION,phase2_build_id=PHASE2_BUILD,phase3_phy_build_id=PHASE3_BUILD,
                  state_version=STATE_VERSION,action_catalog_version=ACTION_VERSION,reward_version=REWARD_VERSION,
                  simulator_version=SIMULATOR_VERSION,source_sha256=source_hashes(root),input_sha256=archive.inputs,
                  settings=settings,reward_configuration=reward.metadata(),environment=environment_details(),
                  test_summary=tests,hardware_access=False,training_performed=False,
                  reproduction_commands=[r'.venv\Scripts\python.exe -B Tools\Diagnostics\run_phase4_tests.py --environment workspace',
                    r'.venv\Scripts\python.exe -B -m Application.Environment.publication --test-report <successful-report.json>',
                    r'.venv\Scripts\python.exe -B -m Application.Environment.demo --mode observed --window 10 --limit 6',
                    r'.venv\Scripts\python.exe -B -m Application.Environment.demo --mode simulated --window 10 --seed 42 --limit 18'],
                  command_context='Run from project root in its existing isolated .venv; actual test argv/cwd recorded in timestamped report.')
    identifier,dest,status=save_immutable(root,artifacts,metadata)
    return dict(build_id=identifier,path=str(dest),publication=status,summary=summary)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test-report',required=True)
    args=parser.parse_args(argv)
    result=publish(ROOT,args.test_report)
    print(json.dumps({k:result[k] for k in ('build_id','path','publication')},indent=2))
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError) as error:raise SystemExit('Phase 4 publication stopped: '+str(error))
