"""Evaluate frozen selections once on saved TEST tapes, then publish immutably."""
import argparse
import csv
import io
import json
from pathlib import Path
from Application.Baselines.publication import csv_bytes
from Application.Baselines.metrics import aggregate,distribution
from Application.Environment.publication import environment_details
from Application.Data_Pipeline.core import digest
from . import labels,PHASE5_BUILD
from .protocol import ROOT,source_hashes,load_config,prior_build,preservation
from .q_learning import coverage
from .q_state import state_definition,action_mask,decode
from .q_persistence import validate_selection_receipt,load_model,atomic_versioned,json_bytes
from .q_evaluation import evaluate
from .tapes import TapeBank

def table(path):
    with Path(path).open(encoding='utf-8',newline='') as handle:
        rows=list(csv.DictReader(handle))
    for row in rows:
        for key,value in row.items():
            if value=='':row[key]=None
            else:
                try:row[key]=json.loads(value)
                except (ValueError,TypeError):pass
    return rows

def checked_tests(path,root):
    report=json.loads(Path(path).read_text(encoding='utf-8'))
    if not report['success'] or report['source_sha256']!=source_hashes(root) or report['blocked_hardware_attempts']:
        raise ValueError('Passing tests for exact Phase6 sources, with no hardware attempts, required')
    if report['prior_passed']!=342 or len(report['expected_legacy_failures'])!=3:raise ValueError('Prior regression gate incomplete')
    return {k:report[k] for k in ('tests_run','passed','phase6_passed','prior_passed','passed_tests','expected_legacy_failures',
        'failures','errors','skipped','unexpected_successes','blocked_hardware_attempts','success')}

def save_build(root,artifacts,metadata):
    root=Path(root).resolve()
    if any(Path(n).name!=n or n=='manifest.json' or '\\' in n or '/' in n for n in artifacts):raise ValueError('Leaf artifact names required')
    identity=dict(metadata=metadata,artifact_sha256={n:digest(b) for n,b in sorted(artifacts.items())})
    build=digest(identity)[:24];dest=root/'Results/Phase6'/build
    files=dict(artifacts,**{'manifest.json':json_bytes(dict(build_id=build,**identity))})
    existed=dest.exists()
    if existed and ({p.name for p in dest.iterdir()}!=set(files) or any((dest/n).read_bytes()!=raw for n,raw in files.items())):
        raise ValueError('Immutable Phase6 build differs')
    if not existed:
        for name,raw in files.items():atomic_versioned(dest/name,raw)
    pointer=root/'Results/Phase6/ACTIVE.json'
    if not pointer.exists():atomic_versioned(pointer,json_bytes(dict(**labels(),build_id=build,manifest_sha256=digest(files['manifest.json']),mutable_pointer_only=True)))
    return dict(build_id=build,path=str(dest),status='VERIFIED_EXISTING' if existed else 'CREATED')

def publish(root,selection_path,test_report):
    root=Path(root).resolve();tests=checked_tests(test_report,root);protected=preservation(root)
    config,sessions=load_config(root);selection=validate_selection_receipt(selection_path,root);p=selection['payload']
    # All 25 checkpoints/5 representatives have already been selected without TEST.
    bank=TapeBank(root,test_authorization=selection_path);test=[s for s in sessions if s.split=='TEST']
    frozen_path,frozen_manifest=prior_build(root)
    baseline_sessions=table(frozen_path/'session_summary.csv')
    baseline_sessions=[r for r in baseline_sessions if r['split']=='TEST']
    baseline_windows=[r for r in table(frozen_path/'window_results.csv') if r['split']=='TEST']
    all_sessions=[];all_windows=[];recoveries=[];learner_rows=[];model_checks=[]
    representative_ids={r['model_id'] for r in p['representatives']}
    for selected in p['selected_models']:
        model,doc=load_model(root/selected['path'],expected_context=p['context'])
        print(f"Frozen TEST evaluation: size={model.window_size} gamma={model.gamma} learner={model.learner_seed} epoch={model.epoch}",flush=True)
        result=evaluate(bank,test,model)
        tags=dict(**labels(),model_id=doc['model_id'],learner_seed=model.learner_seed,gamma=model.gamma,epoch=model.epoch,
                  validation_selected_representative=doc['model_id'] in representative_ids)
        for rows in (result['sessions'],result['windows'],result['recovery']):
            for row in rows:row.update(tags)
        all_sessions.extend(result['sessions']);all_windows.extend(result['windows']);recoveries.extend(result['recovery'])
        learner_rows.append(dict(result['aggregate'],**{k:v for k,v in tags.items() if k not in result['aggregate']},**coverage(model)))
        model_checks.append(dict(**tags,unchanged_after_test=result['model_unchanged'],model_sha256=digest((root/selected['path']).read_bytes())))
    paired=[]
    fields=['simulated_pdr','target_window_fraction','outage_fraction','mean_theoretical_airtime_ms','normalized_cost_mean',
            'mean_reward','cumulative_reward','switches','post_outage_recovery_windows_mean','degradation_recovery_windows_mean']
    for q in all_sessions:
        for fixed in baseline_sessions:
            if (q['session_id'],q['window_size'])!=(fixed['session_id'],fixed['window_size']):continue
            if q['channel_sha256']!=fixed['channel_sha256']:raise ValueError('Unpaired TEST channel')
            row=dict(**labels(),split='TEST',session_id=q['session_id'],seed=q['seed'],window_size=q['window_size'],
                     model_id=q['model_id'],gamma=q['gamma'],learner_seed=q['learner_seed'],
                     validation_selected_representative=q['validation_selected_representative'],baseline=fixed['controller'])
            for field in fields:row[field+'_difference']=None if q[field] is None or fixed[field] is None else q[field]-fixed[field]
            paired.append(row)
    pair_groups={}
    for r in paired:pair_groups.setdefault((r['model_id'],r['baseline']),[]).append(r)
    pair_summary=[]
    for (model_id,baseline),rows in sorted(pair_groups.items()):
        r=dict(**labels(),model_id=model_id,baseline=baseline,paired_independent_sessions=len(rows),
            gamma=rows[0]['gamma'],learner_seed=rows[0]['learner_seed'],window_size=rows[0]['window_size'],
            validation_selected_representative=rows[0]['validation_selected_representative'])
        for field in fields:r.update({field+'_difference_'+stat:value for stat,value in distribution([r[field+'_difference'] for r in rows]).items()})
        pair_summary.append(r)
    # Keep every seed; never treat seed x TEST-session cells as independent channels.
    reps=[r for r in learner_rows if r['validation_selected_representative']]
    primary=next(r for r in reps if r['window_size']==10 and r['gamma']==.5)
    primary_model,_=load_model(root/next(r['path'] for r in p['selected_models'] if r['model_id']==primary['model_id']))
    qrows=[];vrows=[];policy=[]
    for state in range(288):
        for col,identifier in enumerate(config['action_ids']):
            common=dict(**labels(),model_id=primary['model_id'],state_id=state,**decode(state),action_id=identifier)
            qrows.append(dict(common,q_value=primary_model.q[state][col]))
            vrows.append(dict(common,visits=primary_model.visits[state][col]))
        policy.append(dict(**labels(),model_id=primary['model_id'],state_id=state,**decode(state),
                           selected_action=primary_model.choose(state),top_actions=primary_model.top(state),
                           state_visited=any(primary_model.visits[state])))
    comparison=aggregate(baseline_sessions,('split','window_size','controller'))
    for row in comparison:row.update(origin='FROZEN_PHASE5_ARTIFACT',phase5_build_id=PHASE5_BUILD)
    comparison+=reps
    primary_windows=[r for r in all_windows if r['model_id']==primary['model_id']]
    primary_sessions=[r for r in all_sessions if r['model_id']==primary['model_id']]
    regime_rows=[]
    from Application.Baselines.metrics import summarize_session
    for session in primary_sessions:
        rows=[r for r in primary_windows if r['session_id']==session['session_id']]
        for regime in dict.fromkeys(r['regime'] for r in rows):
            part=[r for r in rows if r['regime']==regime]
            events=[r for r in recoveries if r['model_id']==primary['model_id'] and r['session_id']==session['session_id'] and r['regime']==regime]
            regime_rows.append(dict(**labels(),split='TEST',window_size=10,controller='Q_LEARNING',session_id=session['session_id'],scenario=session['scenario'],regime=regime,**summarize_session(part,events)))
    seed_variation=[]
    for size,gamma in [(10,.5),(10,0.),(10,.9),(5,.5),(20,.5)]:
        rows=[r for r in learner_rows if r['window_size']==size and r['gamma']==gamma]
        row=dict(**labels(),window_size=size,gamma=gamma,learner_replicates=5,
            uncertainty='LEARNER_VARIATION_ON_SAME_12_TEST_SESSIONS_NOT_60_INDEPENDENT_CHANNELS')
        for metric in fields:
            key=metric+'_mean'
            row.update({key+'_'+stat:value for stat,value in distribution([r[key] for r in rows]).items()})
        seed_variation.append(row)
    tables=dict(q_table=qrows,q_visit_counts=vrows,q_policy=policy,training_curve=p['training_curve'],checkpoint_summary=p['checkpoints'],
        learner_seed_summary=learner_rows,gamma_ablation=[r for r in learner_rows if r['window_size']==10],
        test_controller_summary=comparison,test_session_summary=all_sessions,test_window_results=all_windows,
        paired_vs_baselines=paired,paired_summary=pair_summary,window_sensitivity=[r for r in learner_rows if r['gamma']==.5],
        demo_trace=primary_windows,recovery_events=recoveries,learner_variability=seed_variation,
        primary_by_scenario=aggregate(primary_sessions,('split','window_size','controller','scenario')),
        primary_by_regime=aggregate(regime_rows,('split','window_size','controller','regime')))
    artifacts={name+'.csv':csv_bytes(rows) for name,rows in tables.items()}
    # Exact copies provide comparison provenance; originals are never rewritten.
    for name in ['controller_summary.csv','session_summary.csv','window_results.csv','controller_by_regime.csv','controller_by_scenario.csv']:
        artifacts['frozen_phase5_'+name]=(frozen_path/name).read_bytes()
    historical=json.loads((frozen_path/'historical_boundary.json').read_text(encoding='utf-8'))
    summary=dict(**labels(),status='PASS',phase='PHASE6_ONLY_STOP_FOR_REVIEW',primary=primary,representative_results=reps,
        primary_model_id=primary['model_id'],selection_id=selection['selection_id'],models_trained=25,checkpoints_retained=250,
        independent_channel_sessions=30,test_sessions=12,test_evaluations=len(all_sessions),test_windows=len(all_windows),
        state_count=288,action_count=24,q_entries=6912,primary_gamma=.5,primary_window=10,
        hardware_access=False,contextual_bandit=False,final_algorithm_winner=None,physical_reliability_claim=False,
        historical_training=False,test_used_for_selection=False,model_update_during_test=False,
        bootstrap_metrics='FIRST #1 OBSERVATION WINDOW INCLUDED IN EVALUATION; NO Q UPDATE FOR IT',
        limitations=['heuristic uncalibrated simulator','12 training tapes repeated 100 times','partially observable compact bins',
          'switch delay/energy unknown and uncharged','radio energy estimated/partially unknown','provisional 24 action mask',
          'optimistic zero initialization of unvisited entries','no physical reliability or convergence guarantee'])
    json_artifacts=dict(state_definition=state_definition(),action_mask=action_mask(),training_configuration=config,
        model_selection=selection,model_integrity_checks=model_checks,preservation_check=protected,historical_boundary=historical,
        summary=summary,test_summary=tests,primary_model=json.loads((root/next(r['path'] for r in p['selected_models'] if r['model_id']==primary['model_id'])).read_text(encoding='utf-8')))
    artifacts.update({name+'.json':json_bytes(value) for name,value in json_artifacts.items()})
    model_hashes={r['path']:r['sha256'] for r in p['checkpoints']}
    metadata=dict(**labels(),source_sha256=source_hashes(root),model_sha256=model_hashes,
        configuration_sha256=digest((root/'Configuration/phase6.json').read_bytes()),
        predeclaration_sha256=digest((root/'Documentation/Phase6_Predeclared_Protocol.json').read_bytes()),
        selection_sha256=digest(Path(selection_path).read_bytes()),phase5_manifest_sha256=digest((frozen_path/'manifest.json').read_bytes()),
        frozen_phase5_artifact_sha256=frozen_manifest['artifact_sha256'],environment=environment_details(),test_summary=tests,
        phase4_build_id='908ddd4dc0c315fa6734c059',phase3_phy_build_id='95d8560778d151706a53d106',
        dataset_sha256='414699cf70f1c7cdad62ce29a42cc427ee7c3dc077dc108786efafc698590718',
        commands=[r'.venv\Scripts\python.exe -B -m Application.Learning.q_training',
                  r'.venv\Scripts\python.exe -B -m Application.Learning.publication --selection <selection.json> --test-report <passing-phase6-report.json>'],
        hardware_access=False,contextual_bandit=False,all_selections_frozen_before_test=True)
    result=save_build(root,artifacts,metadata);result.update(primary_model_id=primary['model_id'],primary_test_pdr=primary['simulated_pdr_mean'])
    print(json.dumps(result,indent=2));return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--selection',required=True);parser.add_argument('--test-report',required=True)
    args=parser.parse_args();publish(ROOT,args.selection,args.test_report)

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard():main()
    except (OSError,ValueError) as error:raise SystemExit('Offline publication stopped: '+str(error))
