"""Derive and publish an immutable comparison from saved evidence only."""
import argparse,csv,io,json,os,tempfile
from pathlib import Path
from . import labels,BUILDS,Q_MODEL,DCTS_MODEL,UCB_MODEL,CONTROLLERS
from .integrity import ROOT,read_json,json_bytes,digest,source_hashes,preservation,checked_file
from .load_frozen import load
from .metrics import derive,regime_metrics,switching_sensitivity
from .paired_analysis import paired
from .pareto import analyze
from .diagnostics import diagnose,bandit_audit
from .readiness import readiness,recommendation

def csv_bytes(rows):
    if not rows:raise ValueError('Empty publication table')
    columns=list(dict.fromkeys(k for row in rows for k in row));out=io.StringIO(newline='');w=csv.DictWriter(out,fieldnames=columns,lineterminator='\n');w.writeheader()
    for row in rows:w.writerow({k:json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False) if isinstance(v,(dict,list,bool)) else v for k,v in row.items()})
    return out.getvalue().encode()
def atomic(path,raw):
    path=Path(path)
    if path.resolve()!=path.absolute():raise ValueError('Redirected output path')
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Immutable file differs: '+str(path))
        return
    owned=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.phase7_',delete=False) as f:
            owned=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.link(owned,path)
        except FileExistsError:
            if path.read_bytes()!=raw:raise ValueError('Concurrent immutable file differs')
    finally:
        if owned is not None and owned.exists():owned.unlink()
def analysis(root=ROOT):
    data=load(root);records,aggregates,primary=derive(data);differences,pairs=paired(records);diag=diagnose(data)
    pareto=analyze(primary,data['config']['pareto']);regimes=regime_metrics(data['primary']);hyp=switching_sensitivity(primary,data['config']['switching_penalty_ms'])
    # Primary identities/expected counts are verified, never inferred from a best TEST score.
    expected=[(2454,155,90,0),(2773,215,81,0),(2952,240,77,0),(3009,244,74,0),(2835,213,77,60),(2772,215,82,382),(2772,209,81,207),(2502,159,86,114)]
    if [(r['received'],r['target_windows'],r['zero_rx_windows'],r['switches']) for r in primary]!=expected:raise ValueError('Primary results disagree with frozen accepted evidence')
    rec=recommendation(primary);ready=readiness()
    sensitivity=[dict(r,sensitivity_role='ORIGINAL_FROZEN_REPRESENTATIVE_NOT_RESELECTED') for r in aggregates]
    # Keep missing UCB window experiments explicit rather than reusing its 10-window model.
    availability=[dict(**labels(),controller='DCUCB',window_size=w,status='NOT_TRAINED_IN_PHASE6B_NOT_AVAILABLE',replacement=None) for w in [5,20]]
    tables=dict(primary_comparison=primary,per_session_comparison=[r for r in records if r['primary']],
        paired_differences=differences,paired_summary=pairs,pareto_analysis=pareto,regime_comparison=regimes,
        window_sensitivity=[r for r in sensitivity if (r['gamma'] in (None,.5) and r['discount'] in (None,.98))],
        gamma_sensitivity=[r for r in sensitivity if r['controller']=='PRIMARY_Q' and r['window_size']==10],
        lambda_sensitivity=[r for r in sensitivity if r['controller']=='PRIMARY_DCTS' and r['window_size']==10],
        switching_sensitivity=hyp,posterior_support=diag['posterior_cells'],q_choice_audit=diag['q_choices'],sensitivity_availability=availability,
        all_representative_sessions=records)
    limitations=dict(**labels(),test_reused_across_phases=True,previous_test_summaries_known=True,
        comparison_not_unbiased_unseen_test_selection=True,independent_test_sessions=12,
        learner_seeds_not_new_channel_replicates=True,uncalibrated_simulator=True,
        action_spaces_and_policy_structures_differ=True,posterior_mean_gate_not_confidence_bound=True,
        switching_cost_unmeasured=True,energy_10_14_dbm_unknown=True,
        forced_outage_attempts_per_session=60,maximum_pdr_even_if_all_other_attempts_succeed=300/360,
        historical_evidence='DESCRIPTIVE_ONLY_UNSUPPORTED_COUNTERFACTUALS_NULL_CENSORED_REWARDS',
        physical_diagnostics='LIMITED_PHASE3_REGISTER_AND_TX_RX_NOT_FIELD_RELIABILITY')
    summary=dict(**labels(),status='PASS',phase='PHASE7_ONLY_STOP_FOR_REVIEW',primary=primary,
        input_builds=BUILDS,q_model_id=Q_MODEL,dcts_model_id=DCTS_MODEL,ucb_model_id=UCB_MODEL,
        compared_controllers=list(CONTROLLERS),test_sessions=12,primary_controller_sessions=96,
        primary_attempts_per_controller=4320,primary_windows_per_controller=432,
        all_representative_controller_sessions=len(records),paired_controller_pairs=28,
        pareto_frontiers={name:[r['controller'] for r in pareto if r['metric_set']==name and r['pareto_efficient']] for name in data['config']['pareto']['metric_sets']},
        highest_pdr=max(primary,key=lambda r:r['pdr'])['controller'],highest_target_fraction=max(primary,key=lambda r:r['target_fraction'])['controller'],
        lowest_airtime=min(primary,key=lambda r:r['mean_airtime_ms'])['controller'],conclusion=rec['conclusion'],
        preliminary_recommendation=rec,training=False,new_simulations=False,hardware_access=False,
        historical_counterfactual_scoring=False,autonomous_switching=False,phase8_started=False,physical_winner=None)
    plotdata=dict(**labels(),primary=primary,dcts_support=diag['dcts'],pareto=pareto,
        sorted_primary_dcts_evidence=sorted([r['effective_evidence'] for r in diag['posterior_cells'] if r['controller']=='PRIMARY_DCTS'],reverse=True))
    sensitivity_support=[dict(bandit_audit(data['models'][b['source_model_id']],b['windows'])[0],
        source_model_id=b['source_model_id'],variant=b['variant'],primary=b['primary'],window_size=b['window_size'])
        for b in data['bundles'].values() if b['controller']=='PRIMARY_DCTS' and b['window_size']==10]
    jsons=dict(summary=summary,input_integrity=data['report'],comparison_specification=data['config'],dcts_lambda_support=sensitivity_support,
        session_identities=data['sessions'],channel_identities=data['tape_identities'],dcts_feasibility_audit=diag['dcts'],
        ucb_diagnosis=diag['ucb'],q_diagnosis=diag['q'],algorithm_readiness=ready,preliminary_recommendation=rec,
        simulation_limitations=limitations,preservation_check=preservation(root),figure_data=plotdata)
    return data,tables,jsons

def prepare_figures(root,folder):
    data,tables,jsons=analysis(root);path=Path(folder).resolve()/'figure_data.json';atomic(path,json_bytes(jsons['figure_data']))
    print(json.dumps(dict(status='FIGURE_INPUT_PREPARED',path=str(path),sha256=digest(path.read_bytes()),training=False,new_simulations=False)))

def publish(root,test_report,figure_dir):
    root=Path(root).resolve();tests=read_json(test_report);sources=source_hashes(root)
    if not tests['success'] or tests['source_sha256']!=sources or tests['blocked_hardware_attempts'] or tests['prior_passed']!=555 or len(tests['expected_legacy_failures'])!=3:raise ValueError('Passing exact-source full suite required')
    data,tables,jsons=analysis(root)
    testsummary={k:tests[k] for k in ['tests_run','passed','phase7_passed','prior_passed','passed_tests','expected_legacy_failures','failures','errors','skipped','unexpected_successes','blocked_hardware_attempts','success']}
    jsons['test_summary']=testsummary
    files={name+'.csv':csv_bytes(rows) for name,rows in tables.items()};files.update({name+'.json':json_bytes(value) for name,value in jsons.items()})
    figpath=Path(figure_dir).resolve();fig=read_json(figpath/'figure_manifest.json')
    if fig['input_sha256']!=digest(files['figure_data.json']):raise ValueError('Figures do not match current data')
    if fig['source_sha256']!=digest((root/'Application/Comparison/figures.py').read_bytes()):raise ValueError('Figure source changed')
    for name,h in fig['artifact_sha256'].items():
        if Path(name).name!=name or not name.endswith('.svg'):raise ValueError('Unexpected figure path')
        files[name]=checked_file(figpath,name,h).read_bytes()
    if len(fig['artifact_sha256'])!=5:raise ValueError('Five figures required')
    files['figure_manifest.json']=json_bytes(fig)
    from Application.Environment.publication import environment_details
    metadata=dict(**labels(),input_builds=BUILDS,input_manifest_sha256=data['declaration']['input_manifest_sha256'],
        predeclaration_sha256=digest((root/'Documentation/Phase7_Predeclared_Analysis.json').read_bytes()),
        configuration_sha256=digest((root/'Configuration/phase7.json').read_bytes()),source_sha256=sources,
        environment=environment_details(),figure_environment=fig['environment'],test_summary=testsummary,
        commands=[r'.venv\Scripts\python.exe -B -m Application.Comparison.publication --prepare-figures <folder>',
                  '<bundled-python> -B Application/Comparison/figures.py --input <folder>/figure_data.json --output <folder>',
                  r'.venv\Scripts\python.exe -B -m Application.Comparison.publication --test-report <report.json> --figures <folder>'],
        training=False,new_simulations=False,hardware_access=False,phase8_started=False)
    identity=dict(metadata=metadata,artifact_sha256={name:digest(raw) for name,raw in sorted(files.items())});bid=digest(identity)[:24]
    dest=root/'Results/Phase7'/bid;files['manifest.json']=json_bytes(dict(build_id=bid,**identity));existed=dest.exists()
    if existed and ({p.name for p in dest.iterdir()}!=set(files) or any((dest/n).read_bytes()!=b for n,b in files.items())):raise ValueError('Immutable comparison build differs')
    for name,raw in files.items():atomic(dest/name,raw)
    atomic(root/'Results/Phase7/ACTIVE.json',json_bytes(dict(**labels(),build_id=bid,manifest_sha256=digest(files['manifest.json']))))
    result=dict(build_id=bid,path=str(dest),status='VERIFIED_EXISTING' if existed else 'CREATED',training=False,new_simulations=False);print(json.dumps(result,indent=2));return result
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-figures');p.add_argument('--test-report');p.add_argument('--figures');a=p.parse_args()
    if a.prepare_figures:
        if a.test_report or a.figures:p.error('Use prepare-figures separately')
        prepare_figures(ROOT,a.prepare_figures)
    else:
        if not a.test_report or not a.figures:p.error('test-report and figures are required')
        publish(ROOT,a.test_report,a.figures)
if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard():main()
    except (OSError,ValueError,KeyError) as error:raise SystemExit('Phase7 analysis stopped: '+str(error))
