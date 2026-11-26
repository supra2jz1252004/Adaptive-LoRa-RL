"""Independent offline acceptance checks; never opens hardware or modifies sources."""
import argparse, csv, io, json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from Application.Data_Pipeline.core import digest, utc
from Application.Data_Pipeline.pipeline import run
from Application.Data_Pipeline.schemas import TABLES
from Application.Configuration_Control.catalog import CATALOG,PROVISIONAL_CORE_IDS,PROVISIONAL_CONTRAST_IDS
from Application.Utilities.models import environment_record

def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def csv_read(rel):return list(csv.DictReader(io.StringIO((ROOT/rel).read_text(encoding='utf-8-sig'))))
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace');args=parser.parse_args()
    checks=[]
    def check(name,passed,detail):checks.append(dict(check=name,passed=bool(passed),detail=detail))
    baseline=read('Documentation/Phase2_Baseline_Manifest.json')
    protected=[p for p in baseline if p.startswith(('Data/','Firmware/','Research_References/','Tools/Dependencies/','Results/')) or p in {'Tests/Unit/test_legacy_audit.py','requirements.txt','PHASE_0_REPORT.md','PHASE_1_REPORT.md'}]
    changed=[p for p in protected if not (ROOT/p).is_file() or digest((ROOT/p).read_bytes())!=baseline[p]]
    check('protected_previous_evidence_unchanged',not changed,dict(files=len(protected),changed=changed))
    originals=[]
    for source in ('source_inventory.json','installed_library_inventory.json'):
        for item in read('Documentation/'+source):
            p=Path(item['source_path'])
            try:state='UNCHANGED' if digest(p.read_bytes())==item['sha256'] else 'CHANGED'
            except OSError:state='UNAVAILABLE'
            originals.append(dict(path=str(p),status=state))
    check('original_sources_and_installed_libraries',all(r['status']=='UNCHANGED' for r in originals),originals)
    _,manifest,summary,reused=run(ROOT)
    check('identical_pipeline_rerun_reuses_committed_outputs',reused,dict(build_id=manifest['build_id'],semantic_sha256=manifest['semantic_sha256']))
    clean=csv_read(manifest['clean_directory']+'/clean_attempts.csv');hist=[r for r in clean if r['evidence_domain']=='HISTORICAL']
    raw=csv_read('Data/Raw/indoor_dataset.csv')
    check('all_original_row_strings_preserved',len(hist)==1752 and [json.loads(r['original_row']) for r in hist]==raw,dict(historical=len(hist),all_clean=len(clean)))
    check('historical_counts_and_denominator_designations',len({r['source_run_id'] for r in hist})==44 and sum(int(r['legacy_received']) for r in hist)==872,summary['by_domain']['HISTORICAL']['evidence_types'])
    check('quarantine_retained_in_clean_and_excluded_from_windows',sum(r['quarantined']=='true' for r in hist)==20 and all(r['window_admissible']=='false' for r in hist if r['quarantined']=='true'),summary['by_domain']['HISTORICAL']['run_quality'])
    check('no_lost_signal_imputation',all(r['rssi_dbm']==r['snr_db']=='' for r in clean if r['evidence_type']!='DIRECT_RECEIVED'),'No signals on inferred/explicit missed attempts')
    mixed=[r for r in hist if r['source_run_id']=='RUN_20260912_154326']
    check('mixed_floor_exact_recorded_label_segments',[r['floor'] for r in mixed]==['14']*42+['13']*10 and mixed[42]['source_ref']=='csv:426' and len({r['segment_id'] for r in mixed})==2,dict(rows=len(mixed),physical_move_time='UNKNOWN'))
    gps=[r for r in hist if r['gps_quality']=='GPS_REVIEW_REQUIRED']
    check('gps_questionable_row_retained',len(gps)==1 and (gps[0]['latitude'],gps[0]['longitude'],gps[0]['satellites'])==('16.49399','80.501099','0'),[r['source_ref'] for r in gps])
    byid={r['record_id']:r for r in clean};window_facts={}
    for size in (5,10,20):
        rows=csv_read(manifest['derived_directory']+f'/decision_windows_{size}.csv');ids=[];safe=True
        for w in rows:
            members=json.loads(w['attempt_ids']);ids+=members
            safe &= all(tuple(byid[i][k] for k in ('source_session_id','source_run_id','segment_id','config_hash','floor','place'))==tuple(w[k] for k in ('source_session_id','source_run_id','segment_id','config_hash','floor','place')) for i in members)
            safe &= int(w['attempts'])==len(members) and float(w['pdr_observed'])==int(w['received'])/len(members) and w['unknown_count']==''
        expected={k for k,v in byid.items() if v['window_admissible']=='true'}
        check(f'window_{size}_independent_membership_denominator_conservation',safe and len(ids)==len(set(ids)) and set(ids)==expected,dict(rows=len(rows),attempts=len(ids)))
        window_facts[size]=summary['by_domain']['HISTORICAL']['windows'][str(size)]
    quality=csv_read(manifest['derived_directory']+'/run_quality_v2.csv')
    check('no_learning_or_formal_evaluation_admission',all(r['usable_for_learning']==r['usable_for_evaluation']=='false' for r in quality),dict(runs=len(quality)))
    check('traceability_verification',read(manifest['derived_directory']+'/traceability_verification.json')['result']['status']=='PASS',read(manifest['derived_directory']+'/traceability_verification.json')['result'])
    check('72_catalog_and_provisional_18_plus_6',len(CATALOG)==72 and len(PROVISIONAL_CORE_IDS)==18 and len(PROVISIONAL_CONTRAST_IDS)==6,'No final action selection')
    check('ldro_flags_remain_unresolved',{(c.sf,c.bandwidth_khz) for c in CATALOG if c.ldro_review_required}=={(11,125),(12,250)},'No firmware/library mutation')
    reports=sorted((ROOT/'Results/Reports').glob('phase2_tests_'+args.environment+'_*.json'))
    tests=json.loads(reports[-1].read_text(encoding='utf-8'))
    check('all_tests_pass_except_three_archived_expected_failures',tests['success'] and tests['tests_run']==131 and tests['passed']==128 and len(tests['expected_legacy_failures'])==3 and all('test_legacy_audit' in t for t in tests['expected_legacy_failures']) and not any(tests[k] for k in ('failures','errors','unexpected_successes','skipped')),dict(report=reports[-1].name,tests_run=tests['tests_run'],passed=tests['passed']))
    env=environment_record();check('isolated_pinned_environment',env['isolated_venv'] and {'name':'pyserial','version':'3.5'} in env['packages'] and 'include-system-site-packages = false' in (Path(sys.prefix)/'pyvenv.cfg').read_text(),env)
    wheel=read('Tools/Dependencies/pyserial_source.json')
    check('pinned_wheel_unchanged',digest((ROOT/'Tools/Dependencies'/wheel['filename']).read_bytes())==wheel['sha256'],wheel['filename'])
    docs=['PHASE_2_REPORT.md','PROJECT_MANUAL.md','PROJECT_STATUS.md','CHATGPT_HANDOFF.md','Documentation/Change_Log.md','Documentation/Dataset_Manual.md','Documentation/System_Architecture.md','Documentation/Testing_Manual.md','Documentation/Phase2_Data_Pipeline.md']
    check('required_docs_synchronized',all('0.2.0' in (ROOT/p).read_text(encoding='utf-8') and 'STOP FOR REVIEW' in (ROOT/p).read_text(encoding='utf-8') for p in docs),docs)
    manual=(ROOT/'PROJECT_MANUAL.md').read_text(encoding='utf-8')
    check('70_manual_topics_retained',[int(i) for i in re.findall(r'^## (\d+)\.',manual,re.M)]==list(range(1,71)),'Original technical topic structure preserved')
    schema=read('Configuration/Schemas/phase2_tables.schema.json')
    check('schema_dictionary_covers_every_column',all(set(schema['$defs'][name]['properties'])==set(spec) for name,spec in TABLES.items()),list(TABLES))
    errors=[]
    for folder in ('Application','Tests','Tools/Diagnostics'):
        for p in (ROOT/folder).rglob('*.py'):
            try:compile(p.read_text(encoding='utf-8-sig'),str(p),'exec')
            except SyntaxError as exc:errors.append(str(exc))
    check('source_syntax',not errors,errors)
    result=dict(schema_version='2.0',pipeline_version='0.2.0',generated_utc=utc(),status='PASS' if all(c['passed'] for c in checks) else 'FAIL',
                scope='Offline Phase 2 ONLY; STOP FOR REVIEW',check_count=len(checks),failed_count=sum(not c['passed'] for c in checks),checks=checks,
                build_id=manifest['build_id'],hardware_io_performed=False)
    dest=ROOT/'Results/Reports'/('phase2_validation_'+args.environment+'.json')
    # These new Phase 2 verification reports are current release records; prior-phase reports are never touched.
    dest.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','check_count','failed_count','build_id')}))
    for c in checks:
        if not c['passed']:print(json.dumps(c))
    return 0 if result['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
