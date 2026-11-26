"""Phase 3 offline acceptance. No serial imports, device builds or Phase 2 reruns."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from Application.PHY.report import run,sha
from Application.PHY.airtime import required_ldro,legacy_ldro
from Application.Configuration_Control.catalog import CATALOG,PROVISIONAL_CORE_IDS,PROVISIONAL_CONTRAST_IDS
from Application.Utilities.models import environment_record,utc_now

CURRENT_EDIT_ALLOWLIST={'PROJECT_MANUAL.md','CHATGPT_HANDOFF.md','PROJECT_STATUS.md','README.md','Start_Project.bat','Run_Tests.bat',
                        'Documentation/Change_Log.md','Documentation/System_Architecture.md','Documentation/Testing_Manual.md','Documentation/Firmware_Protocol.md'}
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def rows(p):return list(csv.DictReader(io.StringIO(p.read_text(encoding='utf-8-sig'))))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--environment',choices=['workspace','desktop'],default='workspace');args=parser.parse_args()
    checks=[]
    def check(name,condition,detail):checks.append(dict(check=name,passed=bool(condition),detail=detail))
    baseline=read(ROOT/'Documentation/Phase3_Baseline_Manifest.json')
    protected={p:h for p,h in baseline.items() if p not in CURRENT_EDIT_ALLOWLIST}
    changed=[p for p,h in protected.items() if not (ROOT/p).is_file() or sha((ROOT/p).read_bytes())!=h]
    check('all_previous_evidence_and_code_protected',len(protected)==264 and not changed,dict(files=len(protected),changed=changed))
    archived=[]
    for p in CURRENT_EDIT_ALLOWLIST:
        q=ROOT/'Documentation/History/Phase2'/p
        if not q.is_file() or sha(q.read_bytes())!=baseline[p]:archived.append(p)
    check('ten_superseded_guides_launchers_archived_exactly',not archived,archived)
    original=[]
    for source in ['source_inventory.json','installed_library_inventory.json']:
        for item in read(ROOT/'Documentation'/source):
            p=Path(item['source_path'])
            try:state='UNCHANGED' if sha(p.read_bytes())==item['sha256'] else 'CHANGED'
            except OSError:state='UNAVAILABLE'
            original.append(dict(path=str(p),state=state))
    check('original_external_sources_and_global_libraries_unchanged',len(original)==17 and all(p['state']=='UNCHANGED' for p in original),original)
    dest,manifest,reused=run(ROOT);build=manifest['build_id']
    check('current_calculation_verified_reuse',reused,dict(build_id=build,artifacts=len(manifest['artifact_sha256'])))
    check('manifest_checksums_match',all(sha((dest/p).read_bytes())==h for p,h in manifest['artifact_sha256'].items()),manifest['artifact_sha256'])
    a=rows(dest/'airtime.csv');e=rows(dest/'energy_scenarios.csv');l=rows(dest/'ldro_audit.csv');actions=rows(dest/'action_comparison.csv')
    check('airtime_catalog_and_payload_coverage',len(a)==864 and {int(r['config_id']) for r in a}==set(range(1,73)) and all(len(r['payload_ascii'].encode('ascii'))==int(r['payload_bytes']) for r in a),len(a))
    check('energy_assumptions_and_no_measured_values',len(e)==1296 and all(r['energy_scope']=='RADIO_TX_ONLY' and r['classification']=='SENSITIVITY_ASSUMPTION' and r['measured_energy_j']=='' and (r['datasheet_17dbm_energy_j']!='')==(r['tx_power_dbm']=='17') for r in e),len(e))
    defective=[int(r['config_id']) for r in l if r['source_defect']=='True']
    check('exact_source_ldro_boundary_set',defective==list(range(49,55))+list(range(67,73)) and all(r['physical_readback']=='NOT_PERFORMED' for r in l),defective)
    check('all72_and_original_proposal_retained',len(CATALOG)==72 and len(PROVISIONAL_CORE_IDS)==18 and PROVISIONAL_CONTRAST_IDS==(9,18,33,42,66,69),'No catalog source changes')
    proposals=rows(dest/'provisional_sets.csv')
    check('both_action_comparisons_remain_proposals',len(proposals)==48 and all(r['status']=='PROVISIONAL_NOT_ADOPTED' for r in proposals) and all(r['selection']=='NOT_FINAL' and r['reliability_rank']=='UNKNOWN' for r in actions),dict(proposals=2,final_selection=False))
    check('historical_context_not_relabeled',sum(int(r['historical_rows']) for r in actions)==1752 and all(r['historical_admission']=='EXPLORATORY_ONLY_INFERRED_DENOMINATOR' for r in actions),'All 1752 historical rows preserved; no physical denominator')
    control=read(dest/'control_summary.json')
    check('control_counts_do_not_claim_elapsed',all(r['success_packet_copies']==9 and r['elapsed_handshake_ms'] is None for r in control),control)
    candidate=ROOT/'Firmware/Phase3_Validation/LoRa_0.8.0_ldro1';cm=read(candidate/'candidate_manifest.json')
    check('candidate_and_original_library_hashes',sha((candidate/'src/LoRa.cpp').read_bytes())==cm['candidate_sha256'] and sha((ROOT/cm['original_source']).read_bytes())==cm['original_sha256'],cm)
    check('candidate_header_license_unchanged',all((candidate/p).read_bytes()==(ROOT/'Firmware/Stable_Backup/Installed_Libraries/LoRa'/p).read_bytes() for p in ['src/LoRa.h','LICENSE']),'API and original license retained')
    probe=(ROOT/'Firmware/Phase3_Validation/PhyProbe/PhyProbe.ino').read_text()
    check('diagnostic_source_idle_guard_and_async_tx', 'Role role=OFF;' in probe and re.findall(r'LoRa\.endPacket\((.*?)\)',probe)==['true'] and 'POST_BEGIN_DEFAULTS' in probe,'Source guard only; not an ESP32 compile')
    reports=sorted((ROOT/'Results/Reports').glob('phase3_tests_'+args.environment+'_*.json'))
    if not reports:raise SystemExit('Run Phase 3 tests before acceptance')
    tests=read(reports[-1]);faults=('failures','errors','unexpected_successes','skipped')
    check('all_regressions_183_tests',tests['success'] and tests['tests_run']==183 and tests['passed']==180 and len(tests['expected_legacy_failures'])==3 and all('test_legacy_audit' in t for t in tests['expected_legacy_failures']) and not any(tests[k] for k in faults),dict(report=reports[-1].name,total=tests['tests_run'],passed=tests['passed']))
    check('vendor_and_actual_library_source_tests_pass',sum('IndependentHostTests' in t for t in tests['passed_tests'])==3 and tests['independent_oracle_cases']==48960 and tests['host_compiler']['version'] is not None,dict(oracle_cases=48960,host_compiler=tests['host_compiler']))
    env=environment_record()
    check('isolated_existing_pinned_environment',env['isolated_venv'] and {'name':'pyserial','version':'3.5'} in env['packages'] and 'include-system-site-packages = false' in (Path(sys.prefix)/'pyvenv.cfg').read_text(),env)
    docs=['PHASE_3_REPORT.md','PROJECT_STATUS.md','CHATGPT_HANDOFF.md','PROJECT_MANUAL.md','README.md','Documentation/Change_Log.md','Documentation/Testing_Manual.md','Documentation/System_Architecture.md']
    check('current_docs_synchronized',all('0.3.0' in (ROOT/p).read_text(encoding='utf-8') and 'STOP FOR REVIEW' in (ROOT/p).read_text(encoding='utf-8') for p in docs),docs)
    check('current_build_linked_in_report_handoff_status',all(build in (ROOT/p).read_text(encoding='utf-8') for p in ['PHASE_3_REPORT.md','PROJECT_STATUS.md','CHATGPT_HANDOFF.md','README.md']),build)
    manual=(ROOT/'PROJECT_MANUAL.md').read_text(encoding='utf-8')
    check('manual70_topics_retained',[int(x) for x in re.findall(r'^## (\d+)\.',manual,re.M)]==list(range(1,71)),'All numbered topics retained')
    plan=(ROOT/'Documentation/Phase3_Hardware_Validation_Plan.md').read_text(encoding='utf-8')
    check('separate_unexecuted_hardware_gate','Stage A only' in plan and 'ROM download boot mode' in plan and 'NOT EXECUTED' in plan and '**30**' in plan,'Zero-RF ROM/probe readback before separately approved small RF plan')
    syntax=[]
    for folder in ['Application','Tests','Tools/Diagnostics']:
        for p in (ROOT/folder).rglob('*.py'):
            try:compile(p.read_text(encoding='utf-8-sig'),str(p),'exec')
            except SyntaxError as exc:syntax.append(str(exc))
    check('python_source_syntax',not syntax,syntax)
    report=dict(version='0.3.0',generated_utc=utc_now(),status='PASS' if all(c['passed'] for c in checks) else 'FAIL',
                checks=checks,check_count=len(checks),failed_count=sum(not c['passed'] for c in checks),build_id=build,
                protected_previous_files=len(protected),original_files=len(original),hardware_io_performed=False,esp32_compilation_performed=False)
    stamp=report['generated_utc'].replace(':','').replace('-','').replace('.','').replace('+','_')
    target=ROOT/'Results/Reports'/('phase3_validation_'+args.environment+'_'+stamp+'.json')
    with target.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps({k:report[k] for k in ['status','check_count','failed_count','build_id']}));print(target)
    for c in checks:
        if not c['passed']:print(json.dumps(c))
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
