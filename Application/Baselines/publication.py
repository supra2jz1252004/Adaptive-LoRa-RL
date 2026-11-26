"""Immutable, reproducible SIMULATED baseline comparison; no physical I/O."""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from Application.Data_Pipeline.core import canonical, digest
from Application.Environment.publication import environment_details
from Application.Environment.reward import RewardConfig, RewardModel
from Application.Replay.archive import Phase2Archive
from . import VERSION, PHASE4_BUILD, labels
from .rule_based import RuleController, RuleParameters, ladder_definition
from .protocol import ROOT, load_protocol, channel_tape
from .evaluation import select_best_fixed, compare

PHASE4_MANIFEST_SHA='6e0662f1c2d55d9b37b782925a1fa12b7c651adcfd2f11d781ecdb79e8f69a81'


def source_hashes(root):
    root=Path(root)
    paths=list((root/'Application').rglob('*.py'))+list((root/'Tests').rglob('*.py'))
    paths+=list((root/'Tools/Diagnostics').glob('*phase5*.py'))
    paths+=[root/'Configuration/phase5.json',root/'Run_Phase5_Baseline_Demo.bat']
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(paths)}


def integrity(root):
    root=Path(root)
    baseline=json.loads((root/'Documentation/Phase5_Baseline_Manifest.json').read_text(encoding='utf-8'))
    protected={k:v for k,v in baseline['hashes'].items() if k not in baseline['allowed_living_edits']}
    altered=[k for k,v in protected.items() if not (root/k).is_file() or digest((root/k).read_bytes())!=v]
    if altered:raise ValueError('Prior evidence changed: '+repr(altered))
    path=root/'Results/Phase4'/PHASE4_BUILD/'manifest.json'
    if digest(path.read_bytes())!=PHASE4_MANIFEST_SHA:raise ValueError('Phase 4 manifest hash mismatch')
    manifest=json.loads(path.read_text(encoding='utf-8'))
    for name,sha in manifest['artifact_sha256'].items():
        if digest((path.parent/name).read_bytes())!=sha:raise ValueError('Phase 4 artifact changed: '+name)
    for name,sha in manifest['metadata']['source_sha256'].items():
        if digest((root/name).read_bytes())!=sha:raise ValueError('Reused Phase 4 source changed: '+name)
    return dict(status='PASS',prior_files_preserved=len(protected),baseline_sha256=digest((root/'Documentation/Phase5_Baseline_Manifest.json').read_bytes()),
                phase4_build_id=PHASE4_BUILD,phase4_manifest_sha256=PHASE4_MANIFEST_SHA)


def checked_test_summary(report,root):
    if not report['success'] or report['source_sha256']!=source_hashes(root):
        raise ValueError('Successful tests for exact current Phase 5 sources required')
    if report['prior_passed']!=256 or len(report['expected_legacy_failures'])!=3 or report['blocked_hardware_attempts']:
        raise ValueError('Regression/offline gate incomplete')
    fields=('tests_run','passed','phase5_passed','prior_passed','passed_tests','expected_legacy_failures',
            'failures','errors','skipped','unexpected_successes','blocked_hardware_attempts','success')
    return {k:report[k] for k in fields}


def json_bytes(value):
    return (canonical(value)+'\n').encode('utf-8')


def csv_bytes(rows):
    if not rows:raise ValueError('Expected nonempty publication table')
    fields=list(dict.fromkeys(key for row in rows for key in row))
    buffer=io.StringIO(newline='')
    writer=csv.DictWriter(buffer,fieldnames=fields);writer.writeheader()
    for row in rows:
        writer.writerow({k:'' if v is None else canonical(v) if isinstance(v,(dict,list,tuple,bool)) else v for k,v in row.items()})
    return buffer.getvalue().encode('utf-8')


def save(root,artifacts,metadata):
    root=Path(root).resolve()
    if any(Path(n).name!=n or '/' in n or '\\' in n or n=='manifest.json' for n in artifacts):
        raise ValueError('Only unreserved leaf artifact names allowed')
    hashes={n:digest(b) for n,b in sorted(artifacts.items())}
    identity=dict(metadata=metadata,artifact_sha256=hashes)
    identifier=digest(identity)[:24]
    base=root/'Results/Phase5';dest=base/identifier
    if base.resolve()!=base or dest.resolve()!=dest:raise ValueError('Redirected output directory prohibited')
    files=dict(artifacts,**{'manifest.json':json_bytes(dict(build_id=identifier,**identity))})
    if dest.exists():
        if {p.name for p in dest.iterdir()}!=set(files) or any(not (dest/n).is_file() or (dest/n).read_bytes()!=b for n,b in files.items()):
            raise ValueError('Immutable Phase 5 build differs; no overwrite')
        status='VERIFIED_EXISTING'
    else:
        base.mkdir(parents=True,exist_ok=True);dest.mkdir()
        for name,raw in files.items():
            with (dest/name).open('xb') as f:f.write(raw)
        status='CREATED'
    pointer=base/'ACTIVE.json'
    raw=json_bytes(dict(**labels(),build_id=identifier,manifest_sha256=digest(files['manifest.json']),mutable_pointer_only=True))
    if pointer.exists() and pointer.read_bytes()!=raw:
        # Never silently replace an existing release pointer; explicit --build still works.
        status+='_ACTIVE_POINTER_UNCHANGED'
    elif not pointer.exists():
        with pointer.open('xb') as f:f.write(raw)
    return identifier,dest,status


def publish(root,test_report):
    root=Path(root)
    report=json.loads(Path(test_report).read_text(encoding='utf-8'))
    tests=checked_test_summary(report,root)
    preserved=integrity(root)
    archive=Phase2Archive(root)
    settings,sessions=load_protocol(root/'Configuration/phase5.json')
    declaration=json.loads((root/'Documentation/Phase5_Predeclared_Protocol.json').read_text(encoding='utf-8'))
    if declaration['configuration_sha256']!=digest((root/'Configuration/phase5.json').read_bytes()):
        raise ValueError('Configuration differs from predeclared design')
    # The selection function cannot receive held-out sessions.
    selection,ranking,selection_evidence=select_best_fixed(tuple(s for s in sessions if s.split=='TRAIN'),settings)
    tables=compare(sessions,settings,selection)
    tables['fixed_selection']=ranking
    tables['fixed_selection_training_sessions']=selection_evidence
    tables['sensitivity_windows']=[r for r in tables['controller_summary'] if r['split']=='TEST']
    artifacts={name+'.csv':csv_bytes(rows) for name,rows in tables.items()}
    tapes=[dict(**labels(),session_id=s.session_id,split=s.split,seed=s.seed,scenario=s.scenario,
                channel_sha256=digest(channel_tape(s)),variates=channel_tape(s)) for s in sessions]
    artifacts['common_random_tapes.jsonl']=''.join(canonical(t)+'\n' for t in tapes).encode('utf-8')
    splits=dict(**labels(),unit='WHOLE_SESSION_AND_UNIQUE_SEED',no_packet_row_split=True,
                sessions=[s.metadata() for s in sessions],selection_split='TRAIN',
                thresholds_tuned=False,selection_frozen_before_validation_test=True,
                window_sensitivity_reuses_same_attempt_tapes=True)
    artifacts['split_manifest.json']=json_bytes(splits)
    artifacts['frozen_best_fixed.json']=json_bytes(selection.metadata())
    artifacts['benchmark_action_ladder.json']=json_bytes(ladder_definition())
    artifacts['rule_definition.json']=json_bytes(dict(**labels(),**RuleController(RuleParameters(**settings['rule'])).metadata()))
    artifacts['reward_configuration.json']=json_bytes(dict(**labels(),configuration=RewardModel(RewardConfig(**settings['reward'])).metadata()))
    artifacts['test_summary.json']=json_bytes(tests)
    artifacts['preservation_check.json']=json_bytes(preserved)
    historical=dict(provenance='OBSERVED_REPLAY',status='DESCRIPTIVE_ONLY_NO_POLICY_EVALUATION',
                    historical_runs=len(archive.table('run','HISTORICAL')),
                    unknown_markers=sum(r['evidence_type']=='UNKNOWN_CENSORED' for r in archive.table('attempt_evidence','HISTORICAL')),
                    window_counts={str(size):len(archive.windows(size)) for size in (5,10,20)},
                    counterfactuals='UNSUPPORTED_COUNTERFACTUAL',scalar_rewards='ALL_NULL_CENSORED',
                    shadow_recommendation_mode_implemented=False)
    artifacts['historical_boundary.json']=json_bytes(historical)
    summary=dict(**labels(),status='PASS',phase='PHASE_5_ONLY_STOP_FOR_REVIEW',phase4_build_id=PHASE4_BUILD,
                 best_fixed=selection.metadata(),session_count=len(sessions),independent_seeds=len(sessions),
                 session_splits={split:sum(s.split==split for s in sessions) for split in ('TRAIN','VALIDATION','TEST')},
                 attempts_per_session=sorted({s.attempts for s in sessions}),primary_window=10,
                 evaluated_controller_sessions=len(tables['session_summary']),evaluated_windows=len(tables['window_results']),
                 all_benchmark_attempts=sum(r['attempts'] for r in tables['window_results']),
                 selection_candidate_session_evaluations=len(selection_evidence),
                 test_primary=[r for r in tables['controller_summary'] if r['split']=='TEST' and r['window_size']==10],
                 test_sensitivity=tables['sensitivity_windows'],
                 hierarchy=['reliability target behavior','outage and recovery including censoring','airtime and cost','switch counts; overhead unknown','scalar reward'],
                 hardware_access=False,rl_training=False,algorithm_winner=None,
                 physical_reliability_claim=False,historical_policy_evaluation=False,
                 recovery_definition='Two consecutive >=90% simulated windows; within-regime degradation horizon and separately after-outage horizon; censored failures retained.',
                 switching_assumption='Immediate modeled action effect at next window; real delay/energy unknown and not charged. Initial configuration not a switch.')
    artifacts['summary.json']=json_bytes(summary)
    metadata=dict(**labels(),source_sha256=source_hashes(root),input_sha256={**archive.inputs,
        f'Results/Phase4/{PHASE4_BUILD}/manifest.json':PHASE4_MANIFEST_SHA,
        'Documentation/Phase5_Predeclared_Protocol.json':digest((root/'Documentation/Phase5_Predeclared_Protocol.json').read_bytes())},
        phase4_build_id=PHASE4_BUILD,phase3_phy_build_id='95d8560778d151706a53d106',
        dataset_sha256='414699cf70f1c7cdad62ce29a42cc427ee7c3dc077dc108786efafc698590718',
        settings=settings,session_split=splits,selection=selection.metadata(),environment=environment_details(),
        test_summary=tests,hardware_access=False,rl_training=False,
        command=r'.venv\Scripts\python.exe -B -m Application.Baselines.publication --test-report <successful-phase5-report.json>',
        exact_test_command_location='Timestamped Results/Reports/phase5_tests_*.json contains actual argv/cwd/interpreter.',
        pairing='PREGENERATED_ATTEMPT_INDEXED_UNIFORM_AND_TWO_NORMALS; unchanged Phase4 step/probability/signal/cost equations')
    identifier,dest,status=save(root,artifacts,metadata)
    return dict(build_id=identifier,path=str(dest),publication=status,best_fixed_id=selection.action_id)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--test-report',required=True);args=parser.parse_args()
    print(json.dumps(publish(ROOT,args.test_report),indent=2))


if __name__=='__main__':
    try:main()
    except (OSError,ValueError) as error:raise SystemExit('Phase 5 publication stopped: '+str(error))
