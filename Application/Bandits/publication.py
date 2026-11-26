"""Frozen bandit TEST comparison on unchanged tapes; immutable Phase6B output."""
import argparse
from collections import Counter
import json
from pathlib import Path
from Application.Data_Pipeline.core import digest
from Application.Baselines.publication import csv_bytes
from Application.Baselines.metrics import aggregate,distribution,summarize_session
from Application.Environment.publication import environment_details
from Application.Learning.publication import table
from . import labels,Q_MODEL
from .protocol import ROOT,load_config,source_hashes,preservation,prior_builds
from .context import context_definition,action_mask,decode
from .discounted_beta import coverage
from .persistence import atomic_versioned,json_bytes,validate_selection_receipt,load_model,group_key
from .evaluation import evaluate,switching_statistics
from .tapes import TapeBank

METRICS=('simulated_pdr','target_window_fraction','outage_fraction','mean_theoretical_airtime_ms',
         'normalized_cost_mean','mean_reward','cumulative_reward','switches',
         'post_outage_recovery_windows_mean','degradation_recovery_windows_mean')

def checked_tests(path,root):
    report=json.loads(Path(path).read_text(encoding='utf-8'))
    if not report['success'] or report['source_sha256']!=source_hashes(root) or report['blocked_hardware_attempts']:
        raise ValueError('Passing Phase6B tests for exact sources and zero hardware attempts required')
    if report['prior_passed']!=435 or len(report['expected_legacy_failures'])!=3 or not report['phase6b_passed']:
        raise ValueError('Previous regressions or new tests incomplete')
    return {k:report[k] for k in ('tests_run','passed','phase6b_passed','prior_passed','passed_tests',
        'expected_legacy_failures','failures','errors','skipped','unexpected_successes','blocked_hardware_attempts','success')}

def save_build(root,artifacts,metadata):
    root=Path(root).resolve()
    if any(Path(n).name!=n or n=='manifest.json' or '/' in n or '\\' in n for n in artifacts):
        raise ValueError('Unreserved leaf artifact names required')
    identity=dict(metadata=metadata,artifact_sha256={n:digest(b) for n,b in sorted(artifacts.items())})
    build=digest(identity)[:24];dest=root/'Results/Phase6B'/build
    files=dict(artifacts,**{'manifest.json':json_bytes(dict(build_id=build,**identity))})
    existed=dest.exists()
    if existed and ({p.name for p in dest.iterdir()}!=set(files) or any((dest/n).read_bytes()!=b for n,b in files.items())):
        raise ValueError('Immutable Phase6B build differs; refusing overwrite')
    if not existed:
        for name,raw in files.items(): atomic_versioned(dest/name,raw)
    pointer=root/'Results/Phase6B/ACTIVE.json'
    if not pointer.exists(): atomic_versioned(pointer,json_bytes(dict(**labels(),build_id=build,manifest_sha256=digest(files['manifest.json']),mutable_pointer_only=True)))
    return dict(build_id=build,path=str(dest),status='VERIFIED_EXISTING' if existed else 'CREATED')

def sample_efficiency(checkpoints,qcheckpoints):
    """Actual checkpoints only; never interpolate missing Q epochs 25 and 75."""
    out=[]
    for budget in (10,25,50,75,100):
        for r in checkpoints:
            if group_key(r)!=('DCTS_V1',10,.98) or r['epoch']!=budget: continue
            out.append(dict(r,requested_budget_percent=budget,actual_epoch=budget,availability='EXACT',
                comparison_role='ALL_FIVE_SEEDS_AT_FIXED_BUDGET_NO_TEST_SELECTION'))
        qepochs=[budget] if budget not in (25,75) else [budget-5,budget+5]
        if budget in (25,75):
            out.append(dict(**labels(),algorithm='Q_LEARNING',split='VALIDATION',requested_budget_percent=budget,
                actual_epoch=None,learner_seed=None,availability='EXACT_CHECKPOINT_NOT_SAVED',
                simulated_pdr_mean=None,target_window_fraction_mean=None,interpolated=False,retrained=False))
        for r in qcheckpoints:
            if r['window_size']!=10 or r['gamma']!=.5 or r['epoch'] not in qepochs: continue
            out.append(dict(r,algorithm='Q_LEARNING',requested_budget_percent=budget,actual_epoch=r['epoch'],
                availability='EXACT' if r['epoch']==budget else 'LOWER_SAVED_BRACKET' if r['epoch']<budget else 'UPPER_SAVED_BRACKET',
                interpolated=False,retrained=False,comparison_role='ALL_FIVE_ORIGINAL_Q_SEEDS_NO_NEW_SELECTION'))
    return out

def paired_tables(sessions,baselines):
    paired=[]
    for row in sessions:
        for baseline in baselines:
            if (row['session_id'],row['window_size'])!=(baseline['session_id'],baseline['window_size']): continue
            if row['channel_sha256']!=baseline['channel_sha256']: raise ValueError('Unpaired channel tapes')
            out=dict(**labels(),split='TEST',session_id=row['session_id'],model_id=row['model_id'],
                algorithm=row['algorithm'],discount=row['discount'],window_size=row['window_size'],learner_seed=row['learner_seed'],
                validation_selected_representative=row['validation_selected_representative'],baseline=baseline['controller'])
            for field in METRICS:
                out[field+'_difference']=None if row[field] is None or baseline[field] is None else row[field]-baseline[field]
            paired.append(out)
    groups={}
    for r in paired: groups.setdefault((r['model_id'],r['baseline']),[]).append(r)
    summaries=[]
    for (model_id,baseline),rows in sorted(groups.items()):
        out={k:v for k,v in rows[0].items() if not k.endswith('_difference') and k!='session_id'}
        out['paired_independent_sessions']=len(rows)
        for field in METRICS:
            out.update({field+'_difference_'+stat:v for stat,v in distribution([r[field+'_difference'] for r in rows]).items()})
        summaries.append(out)
    return paired,summaries

def publish(root,selection_path,test_report):
    root=Path(root).resolve();tests=checked_tests(test_report,root);protected=preservation(root)
    config,sessions=load_config(root);selection=validate_selection_receipt(selection_path,root);p=selection['payload']
    bank=TapeBank(root,test_authorization=selection_path);test=[s for s in sessions if s.split=='TEST']
    p5,m5,p6,m6=prior_builds(root)
    base_sessions=[r for r in table(p5/'session_summary.csv') if r['split']=='TEST']
    base_windows=[r for r in table(p5/'window_results.csv') if r['split']=='TEST']
    qreps=[r for r in json.loads((p6/'summary.json').read_text())['representative_results'] if r['gamma']==.5]
    qids={r['model_id'] for r in qreps}
    qsessions=[dict(r,controller='PRIMARY_Q',origin='FROZEN_PHASE6_ARTIFACT') for r in table(p6/'test_session_summary.csv') if r['model_id'] in qids]
    qwindows=[dict(r,controller='PRIMARY_Q',origin='FROZEN_PHASE6_ARTIFACT') for r in table(p6/'test_window_results.csv') if r['model_id'] in qids]
    all_sessions=[];all_windows=[];recoveries=[];learner_rows=[];posteriors=[];policies=[];checks=[]
    representative_ids={r['model_id'] for r in p['representatives']}
    for selected in p['selected_models']:
        model,doc=load_model(root/selected['path'],expected_context=p['context'])
        print(f'Frozen TEST: {model.algorithm} size={model.window_size} lambda={model.discount} seed={model.learner_seed} epoch={model.epoch}',flush=True)
        result=evaluate(bank,test,model)
        tags=dict(**labels(),model_id=doc['model_id'],algorithm=model.algorithm,discount=model.discount,
                  learner_seed=model.learner_seed,epoch=model.epoch,validation_selected_representative=doc['model_id'] in representative_ids)
        for rows in (result['sessions'],result['windows'],result['recovery']):
            for row in rows: row.update(tags)
        all_sessions.extend(result['sessions']);all_windows.extend(result['windows']);recoveries.extend(result['recovery'])
        combined=dict(result['aggregate']);combined.update(tags);combined.update(coverage(model));learner_rows.append(combined)
        for c in range(12):
            for row in model.candidates(c): posteriors.append(dict(**tags,window_size=model.window_size,context_id=c,**decode(c),**row))
            decision=model.decision(c)
            policies.append(dict(**tags,window_size=model.window_size,context_id=c,**decode(c),
                chosen_action=decision['action_id'],reason=decision['reason'],feasible_fraction=decision['feasible_count']/24,
                selected_posterior=decision['selected'],context_ever_updated=any(model.visits[c])))
        checks.append(dict(**tags,unchanged_after_test=result['model_unchanged'],sha256=digest((root/selected['path']).read_bytes())))
    reps=[r for r in learner_rows if r['validation_selected_representative']]
    primary=next(r for r in reps if group_key(r)==('DCTS_V1',10,.98))
    secondary=next(r for r in reps if group_key(r)==('DCUCB_V1',10,.98))
    comparison=aggregate(base_sessions,('split','window_size','controller'))
    for r in comparison: r.update(origin='FROZEN_PHASE5_ARTIFACT')
    comparison += [dict(r,controller='PRIMARY_Q',origin='FROZEN_PHASE6_ARTIFACT') for r in qreps]+reps
    paired,pair_summary=paired_tables(all_sessions,base_sessions+qsessions)
    primary_windows=[r for r in all_windows if r['model_id']==primary['model_id']]
    primary_sessions=[r for r in all_sessions if r['model_id']==primary['model_id']]
    regimes=[]
    for session in primary_sessions:
        rows=[r for r in primary_windows if r['session_id']==session['session_id']]
        for regime in dict.fromkeys(r['regime'] for r in rows):
            part=[r for r in rows if r['regime']==regime]
            events=[e for e in recoveries if e['model_id']==primary['model_id'] and e['session_id']==session['session_id'] and e['regime']==regime]
            regimes.append(dict(**labels(),split='TEST',controller='DCTS_V1',window_size=10,session_id=session['session_id'],
                scenario=session['scenario'],regime=regime,**summarize_session(part,events)))
    switch_rows=[];transitions=[]
    for r in all_sessions:
        common={k:r[k] for k in ('session_id','model_id','algorithm','discount','window_size','learner_seed','validation_selected_representative')}
        switch_rows.append(dict(**labels(),split='TEST',**common,switches=r['switches'],
            repeated_same_action_decisions=r['repeated_same_action_decisions'],action_persistence_fraction=r['action_persistence_fraction'],
            dwell_windows_distribution=r['dwell_windows_distribution'],dwell_run_count=r['dwell_run_count'],
            high_cost_attempt_fraction=r['high_cost_attempt_fraction']))
        transitions += [dict(**labels(),split='TEST',**common,**t) for t in r['transition_counts']]
    # Comparable switching diagnostics for the frozen baselines and Q, using their saved actions.
    for session in base_sessions+qsessions:
        windows=base_windows if session['controller']!='PRIMARY_Q' else qwindows
        rows=[r for r in windows if r['session_id']==session['session_id'] and r['window_size']==session['window_size'] and r['controller']==session['controller']]
        sw=switching_statistics(rows)
        common=dict(session_id=session['session_id'],algorithm=session['controller'],window_size=session['window_size'],
                    model_id=session.get('model_id'),discount=None,learner_seed=None,validation_selected_representative=True)
        switch_rows.append(dict(**labels(),split='TEST',**common,switches=session['switches'],
            **{k:v for k,v in sw.items() if k not in ('transition_counts','decision_transitions')},high_cost_attempt_fraction=session['high_cost_attempt_fraction']))
        transitions += [dict(**labels(),split='TEST',**common,**t) for t in sw['transition_counts']]
    transition_groups={}
    for r in transitions:
        key=tuple(r[k] for k in ('model_id','algorithm','window_size','from_action','to_action'))
        if key not in transition_groups: transition_groups[key]={k:v for k,v in r.items() if k!='session_id'};transition_groups[key]['count']=0
        transition_groups[key]['count']+=r['count']
    variation=[]
    for group in config['experiment_groups']:
        rows=[r for r in learner_rows if group_key(r)==group_key(group)]
        r=dict(**labels(),**group,learner_replicates=5,uncertainty='LEARNER_VARIATION_ON_SAME_12_TEST_CHANNELS')
        for field in METRICS:
            r.update({field+'_'+stat:v for stat,v in distribution([v[field+'_mean'] for v in rows]).items()})
        variation.append(r)
    tables=dict(checkpoint_summary=p['checkpoints'],training_curve=p['training_curve'],validation_curve=p['checkpoints'],
        learner_seed_summary=learner_rows,posterior_summary=[dict(**{k:r[k] for k in ('model_id','algorithm','discount','window_size','learner_seed','epoch')},
            **labels(),**coverage(load_model(root/next(x['path'] for x in p['selected_models'] if x['model_id']==r['model_id']))[0])) for r in learner_rows],
        context_action_posterior=posteriors,context_policy=policies,
        sample_efficiency=sample_efficiency(p['checkpoints'],table(p6/'checkpoint_summary.csv')),
        lambda_sensitivity=[r for r in learner_rows if r['algorithm']=='DCTS_V1' and r['window_size']==10],
        window_sensitivity=[r for r in learner_rows if r['algorithm']=='DCTS_V1' and r['discount']==.98],
        test_controller_summary=comparison,test_session_summary=all_sessions,test_window_results=all_windows,
        paired_vs_baselines=paired,paired_summary=pair_summary,recovery_events=recoveries,
        switch_session_summary=switch_rows,switch_transition_summary=list(transition_groups.values()),
        demo_trace=primary_windows,learner_variability=variation,
        primary_by_scenario=aggregate(primary_sessions,('split','window_size','controller','scenario')),
        primary_by_regime=aggregate(regimes,('split','window_size','controller','regime')))
    artifacts={n+'.csv':csv_bytes(rows) for n,rows in tables.items()}
    for name in ('controller_summary.csv','session_summary.csv','window_results.csv','controller_by_regime.csv','controller_by_scenario.csv'):
        artifacts['frozen_phase5_'+name]=(p5/name).read_bytes()
    for name in ('test_controller_summary.csv','test_session_summary.csv','test_window_results.csv','checkpoint_summary.csv','primary_by_regime.csv','primary_by_scenario.csv'):
        artifacts['frozen_phase6_'+name]=(p6/name).read_bytes()
    summary=dict(**labels(),status='PASS',phase='PHASE6B_ONLY_STOP_FOR_REVIEW',primary=primary,secondary=secondary,
        representative_results=reps,primary_model_id=primary['model_id'],selection_id=selection['selection_id'],
        trained_models=30,checkpoints_retained=360,selection_eligible_checkpoints=300,diagnostic_only_checkpoints=60,
        test_sessions=12,test_evaluations=len(all_sessions),test_windows=len(all_windows),context_count=12,action_count=24,cells=288,
        hardware_access=False,historical_training=False,test_used_for_selection=False,model_update_during_test=False,
        evaluation_exploration=False,phase7_started=False,final_algorithm_winner=None,physical_reliability_claim=False,
        limitations=['uncalibrated heuristic simulator','12 repeated TRAIN tapes','action omitted from primary context',
            'global forgetting can erase rare context evidence','frozen TEST policy cannot adapt its learned statistics',
            'posterior mean/evidence gate is not a confidence guarantee','switch overhead unknown and uncharged',
            'electrical energy estimated or unknown','provisional 24 action mask','Q has no saved exact 25/75 epoch checkpoints'])
    definition=dict(**labels(),prior=[1,1],fractional_update='alpha += p; beta += 1-p, one effective count per selected window',
        global_discount='All success/failure evidence ages by lambda per TRAIN update, including unselected contexts/actions',
        dcts_train='Beta samples; cheapest sampled-feasible arm, else highest sample; exact ties per protocol',
        dcucb_train='Unvisited score1; otherwise min(1,s/n + sqrt(log(max(2,total_context_evidence+1))/max(n,1e-12)))',
        evaluation='No samples/bonus/update/decay; Beta mean>=.90 and evidence>=3; cheapest feasible, else highest mean; all-empty cheapest')
    jsons=dict(context_definition=context_definition(),action_mask=action_mask(),bandit_definition=definition,
        training_configuration=config,model_selection=selection,model_integrity_checks=checks,preservation_check=protected,
        historical_boundary=json.loads((p5/'historical_boundary.json').read_text()),summary=summary,test_summary=tests,
        primary_model=json.loads((root/next(r['path'] for r in p['selected_models'] if r['model_id']==primary['model_id'])).read_text()))
    artifacts.update({n+'.json':json_bytes(v) for n,v in jsons.items()})
    metadata=dict(**labels(),source_sha256=source_hashes(root),model_sha256={r['path']:r['sha256'] for r in p['checkpoints']},
        configuration_sha256=digest((root/'Configuration/phase6b.json').read_bytes()),
        predeclaration_sha256=digest((root/'Documentation/Phase6B_Predeclared_Protocol.json').read_bytes()),
        selection_sha256=digest(Path(selection_path).read_bytes()),phase5_manifest_sha256=digest((p5/'manifest.json').read_bytes()),
        phase6_manifest_sha256=digest((p6/'manifest.json').read_bytes()),frozen_phase5_artifact_sha256=m5['artifact_sha256'],
        frozen_phase6_artifact_sha256=m6['artifact_sha256'],environment=environment_details(),test_summary=tests,
        phase4_build_id='908ddd4dc0c315fa6734c059',phase3_phy_build_id='95d8560778d151706a53d106',
        dataset_sha256='414699cf70f1c7cdad62ce29a42cc427ee7c3dc077dc108786efafc698590718',
        commands=[r'.venv\Scripts\python.exe -B -m Application.Bandits.training',
            r'.venv\Scripts\python.exe -B -m Application.Bandits.publication --selection <selection.json> --test-report <passing-report.json>'],
        all_selections_frozen_before_test=True,hardware_access=False,phase7_started=False)
    result=save_build(root,artifacts,metadata)
    result.update(primary_model_id=primary['model_id'],primary_test_pdr=primary['simulated_pdr_mean'])
    print(json.dumps(result,indent=2));return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--selection',required=True);parser.add_argument('--test-report',required=True)
    args=parser.parse_args();publish(ROOT,args.selection,args.test_report)

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard(): main()
    except (OSError,ValueError) as error: raise SystemExit('Offline Phase6B publication stopped: '+str(error))
