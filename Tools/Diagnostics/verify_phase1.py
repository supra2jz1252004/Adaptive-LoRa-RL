"""Current package validation. Does not certify radio behavior or fix archives."""
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from Application import __version__
from Application.Configuration_Control.catalog import CATALOG, PROVISIONAL_CORE_IDS, PROVISIONAL_CONTRAST_IDS
from Application.Utilities.models import environment_record, utc_now


def read_json(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    checks=[]
    def check(name,ok,detail):
        checks.append({'check':name,'passed':bool(ok),'detail':detail})
    baseline=read_json('Documentation/Phase1_Baseline_Manifest.json')
    protected_prefixes=('Firmware/','Data/Raw/','Data/Quarantine/','Data/Derived/','Research_References/')
    protected=[p for p in baseline if p.startswith(protected_prefixes) or p=='Tests/Unit/test_legacy_audit.py']
    changed=[p for p in protected if not (ROOT/p).is_file() or sha(ROOT/p)!=baseline[p]['sha256']]
    check('all_historical_evidence_and_archived_tests_unchanged',not changed,{'files_checked':len(protected),'changed':changed})

    originals=[]
    for inv in ['source_inventory.json','installed_library_inventory.json']:
        for item in read_json('Documentation/'+inv):
            path=Path(item['source_path'])
            try: status='UNCHANGED' if sha(path)==item['sha256'] else 'CHANGED'
            except OSError: status='UNAVAILABLE_ON_THIS_HOST'
            originals.append({'path':str(path),'status':status})
    check('accessible_original_files_unchanged',all(i['status']!='CHANGED' for i in originals),originals)
    with (ROOT/'Data/Raw/indoor_dataset.csv').open(newline='',encoding='utf-8-sig') as f: raw=list(csv.DictReader(f))
    received=sum(int(r['received']) for r in raw)
    facts={'rows':len(raw),'runs':len({r['run_id'] for r in raw}),'received':received,'inferred_lost':len(raw)-received}
    check('historical_counts_preserved',facts==dict(rows=1752,runs=44,received=872,inferred_lost=880),facts)
    with (ROOT/'Data/Quarantine/quarantine_review_rows.csv').open(newline='') as f: quarantine=list(csv.DictReader(f))
    check('quarantine_rows_and_raw_provenance_preserved',len(quarantine)==20 and len({r['run_id'] for r in quarantine})==7 and all(all(row[k]==raw[int(row['source_line'])-2][k] for k in raw[0]) for row in quarantine),{'rows':len(quarantine)})
    with (ROOT/'Data/Derived/run_quality.csv').open(newline='') as f: quality=list(csv.DictReader(f))
    check('no_formal_evaluation_relabeling',all(r['usable_for_evaluation']=='false' for r in quality),'44 historical runs remain non-evaluation evidence')

    check('legacy_catalog_and_provisional_design',len(CATALOG)==72 and [c.config_id for c in CATALOG]==list(range(1,73)) and len(PROVISIONAL_CORE_IDS)==18 and len(PROVISIONAL_CONTRAST_IDS)==6,{'catalog_count':len(CATALOG),'design':'PROVISIONAL'})
    check('ldro_issue_visible_and_library_unmodified',{(c.sf,c.bandwidth_khz) for c in CATALOG if c.ldro_review_required}=={(11,125),(12,250)} and not any('Installed_Libraries' in p for p in changed),'No installed or backup library patch')
    wheel=read_json('Tools/Dependencies/pyserial_source.json')
    check('dependency_matches_published_wheel_hash',sha(ROOT/'Tools/Dependencies'/wheel['filename'])==wheel['sha256'] and wheel['sha256'] in (ROOT/'requirements.txt').read_text(),wheel)
    env=environment_record()
    check('isolated_python_and_pinned_serial',env['isolated_venv'] and sys.version_info>=(3,13) and {'name':'pyserial','version':'3.5'} in env['packages'],env)
    cfg=(Path(sys.prefix)/'pyvenv.cfg').read_text()
    check('system_site_packages_disabled','include-system-site-packages = false' in cfg, str(Path(sys.prefix)/'pyvenv.cfg'))

    tests=read_json('Results/Reports/phase1_test_results.json')
    check('regression_suite_passes_with_only_three_archival_xfails',tests['success'] and tests['tests_run']==77 and tests['passed']==74 and len(tests['expected_legacy_failures'])==3 and all('test_legacy_audit' in t for t in tests['expected_legacy_failures']) and not tests['failures'] and not tests['errors'] and not tests['skipped'] and not tests['unexpected_successes'],{k:tests[k] for k in ['tests_run','passed','expected_legacy_failures','success']})
    demo=read_json('Results/Reports/phase1_mock_demo.json')
    check('mock_evidence_is_explicitly_simulated',demo['evidence']=='SIMULATED' and not demo['device_io_performed'] and not demo['summary']['formal_evaluation_eligible'],demo['summary']['counts'])
    session=ROOT/'Data/Sessions'/Path(demo['session_directory']).name
    journal=[json.loads(line) for line in (session/'events.jsonl').read_text().splitlines()]
    check('mock_raw_and_run_journal_preserved',all(e['evidence']=='SIMULATED' for e in journal) and {'run_started','run_stopped','parse_rejected'}<={e['kind'] for e in journal}, {'records':len(journal),'session':session.name})
    check('mock_session_completed',json.loads((session/'completion.json').read_text())['status']=='completed',session.name)

    docs=['PHASE_1_REPORT.md','PROJECT_MANUAL.md','CHATGPT_HANDOFF.md','PROJECT_STATUS.md','Documentation/Change_Log.md','Documentation/System_Architecture.md','Documentation/Phase1_Foundation.md']
    check('review_documents_synchronized',all(__version__ in (ROOT/p).read_text(encoding='utf-8') and 'STOP FOR REVIEW' in (ROOT/p).read_text(encoding='utf-8') for p in docs),docs)
    manual=(ROOT/'PROJECT_MANUAL.md').read_text(encoding='utf-8')
    check('all_70_manual_topics_retained',[int(n) for n in re.findall(r'^## (\d+)\.',manual,flags=re.M)]==list(range(1,71)),'70 numbered topics')
    syntax_errors=[]
    for base in ['Application','Tests']:
        for path in (ROOT/base).rglob('*.py'):
            try: compile(path.read_text(encoding='utf-8-sig'),str(path),'exec')
            except SyntaxError as exc: syntax_errors.append(str(exc))
    check('application_and_test_sources_compile',not syntax_errors,syntax_errors)
    check('no_learning_implementation_added',not list((ROOT/'Application/Learning').glob('*.py')),'Learning remains reserved; CLI modes covered by tests')
    result={'verified_utc':utc_now(),'version':__version__,'status':'PASS' if all(c['passed'] for c in checks) else 'FAIL',
            'scope':'Offline foundation/package integrity, not hardware qualification. Phase 2 not started.',
            'check_count':len(checks),'failed_count':sum(not c['passed'] for c in checks),'checks':checks}
    (ROOT/'Results/Reports/phase1_validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['status','check_count','failed_count']}))
    for c in checks:
        if not c['passed']:print(json.dumps(c))
    return 0 if result['status']=='PASS' else 1


if __name__=='__main__':
    raise SystemExit(main())
