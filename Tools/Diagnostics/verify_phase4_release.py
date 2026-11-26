"""Independent release checks, using files and offline console subprocesses only."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from Application.Environment.publication import prior_integrity, source_hashes
from Application.Replay.archive import Phase2Archive

BUILD='908ddd4dc0c315fa6734c059'
result=ROOT/'Results/Phase4'/BUILD
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((result/'manifest.json').read_text(encoding='utf-8'))
archive=Phase2Archive(ROOT)
checks={}
checks['all_18_artifacts_match_manifest']=all(sha(result/name)==digest for name,digest in manifest['artifact_sha256'].items())
checks['source_hashes_match_tested_build']=source_hashes(ROOT)==manifest['metadata']['source_sha256']
checks['prior_evidence_preserved']=prior_integrity(ROOT)['status']=='PASS'
checks['all_72_canonical_actions_and_two_provisional_sets']=True
actions=json.loads((result/'action_interfaces.json').read_text(encoding='utf-8'))
assert len(actions[0]['actions'])==72 and all(len(a['actions'])==24 and a['status']=='PROVISIONAL' for a in actions[1:])
past_state_ok=True
for size in (5,10,20):
    results=[json.loads(line) for line in (result/f'observed_replay_windows_{size}.jsonl').read_text(encoding='utf-8').splitlines()]
    expected=archive.windows(size)
    checks[f'window_{size}_count_order_and_identity']=len(results)==len(expected) and all(r['outcome']['window_id']==w['window_id'] and r['outcome']['attempt_ids']==w['attempt_ids'] and r['action']['catalog_id']==w['config_id'] for r,w in zip(results,expected))
    checks[f'window_{size}_partial_and_censor_flags']=all(r['outcome']['complete']==w['complete'] and r['outcome']['censored']==w['censored'] and r['reward']['value'] is None for r,w in zip(results,expected))
    checks[f'window_{size}_losses_no_signals']=all(a['rssi_dbm'] is None and a['snr_db'] is None for r in results for a in r['attempts'] if a['evidence_type']!='DIRECT_RECEIVED')
    last=None
    for r in results:
        before=r['state_before']; w=r['outcome']
        same=last is not None and all(last['outcome'][k]==w[k] for k in ('source_session_id','source_run_id','segment_id'))
        if same:
            past_state_ok &= before['source_window_id']==last['outcome']['window_id'] and before['recent_pdr']==last['outcome']['pdr_observed']
        else:
            past_state_ok &= before['source_window_id'] is None and before['recent_pdr'] is None and before['current_loss_burst']==0
        last=r
    simulated=[json.loads(line) for line in (result/f'scenario_SIMULATED_windows_{size}.jsonl').read_text(encoding='utf-8').splitlines()]
    checks[f'simulation_{size}_all_layers_labelled']=len(simulated)==18 and all(v['provenance']=='SIMULATED' for r in simulated for v in [r,r['outcome'],r['reward'],r['state_before'],r['state_after'],r['cost'],*r['attempts']])
    checks[f'simulation_{size}_defined_attempts_only']=all(r['outcome']['attempts']==size and r['reward']['value'] is not None and all(a['rssi_dbm'] is None and a['snr_db'] is None for a in r['attempts'] if a['evidence_type']!='DIRECT_RECEIVED') for r in simulated)
checks['state_contains_past_evidence_only']=bool(past_state_ok)
evidence=[json.loads(line)['record'] for line in (result/'observed_evidence.jsonl').read_text(encoding='utf-8').splitlines()]
checks['complete_evidence_stream_original_order']=evidence==archive.table('attempt_evidence','HISTORICAL')
checks['unknown_not_loss']=sum(r['evidence_type']=='UNKNOWN_CENSORED' for r in evidence)==89 and all(not r['is_attempt'] for r in evidence if r['evidence_type']=='UNKNOWN_CENSORED')
checks['pilot_quarantine_preserved']=sum(r['is_attempt'] and r['quarantined'] for r in evidence)==20
checks['grouped_split_manifest_unassigned']=all(r['assignment']=='UNASSIGNED' for r in json.loads((result/'split_manifest.json').read_text(encoding='utf-8'))['assignments'])
tests=json.loads((result/'test_summary.json').read_text(encoding='utf-8'))
checks['test_gate_76_new_183_prior']=tests['phase4_passed']==76 and tests['prior_passed']==180 and len(tests['expected_legacy_failures'])==3 and tests['success'] and not tests['blocked_hardware_attempts']
demo_commands=[]
for mode in ('observed','simulated'):
    command=[str(ROOT/'.venv/Scripts/python.exe'),'-B','-m','Application.Environment.demo','--mode',mode,'--window','10','--limit','6' if mode=='observed' else '18']
    proc=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=30)
    marker='OBSERVED HISTORICAL' if mode=='observed' else 'SIMULATED - NOT PHYSICAL MEASUREMENT'
    checks[f'{mode}_console_demo']=proc.returncode==0 and marker in proc.stdout
    demo_commands.append(dict(argv=command,exit_code=proc.returncode,stdout=proc.stdout,stderr=proc.stderr))
manuals=['PHASE_4_REPORT.md','PROJECT_STATUS.md','CHATGPT_HANDOFF.md','PROJECT_MANUAL.md','README.md','Documentation/Change_Log.md','Documentation/System_Architecture.md','Documentation/Testing_Manual.md']
checks['current_docs_reference_phase4_build']=all(BUILD in (ROOT/name).read_text(encoding='utf-8') for name in manuals)
report=dict(build_id=BUILD,generated_utc=datetime.now(timezone.utc).isoformat(),checks=checks,
            status='PASS' if all(checks.values()) else 'FAIL',checks_passed=sum(checks.values()),checks_total=len(checks),
            offline_execution_only=True,hardware_actions_performed=False,training_performed=False,
            demos=demo_commands,prior_integrity=prior_integrity(ROOT))
out=ROOT/'Results/Reports'/('phase4_release_acceptance_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
assert not out.exists()
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:report[k] for k in ('status','checks_passed','checks_total')}))
if not all(checks.values()):
    print({k:v for k,v in checks.items() if not v});raise SystemExit(1)
