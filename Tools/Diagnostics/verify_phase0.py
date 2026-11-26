"""Verify the Phase 0 package offline, without importing the live recorder.

Run with Python 3.10+ from any folder. Original source paths are checked when
accessible; copied evidence is always checked. This is an integrity audit, not
hardware validation or an assertion that the documented defects are fixed.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
checks = []


def check(name, passed, detail):
    checks.append({'check': name, 'passed': bool(passed), 'detail': detail})


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def rows(path):
    with (ROOT / path).open(newline='', encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def main():
    required = [
        'README.md', 'PHASE_0_REPORT.md', 'PROJECT_MANUAL.md',
        'CHATGPT_HANDOFF.md', 'PROJECT_STATUS.md',
        'Documentation/System_Architecture.md', 'Documentation/Hardware_Setup.md',
        'Documentation/Firmware_Protocol.md', 'Documentation/Dataset_Manual.md',
        'Documentation/External_Data_Compatibility.md', 'Documentation/Research_Notes.md',
        'Documentation/Change_Log.md', 'Documentation/Recovery_Design.md',
        'Documentation/Learning_Algorithm.md', 'Documentation/Reward_Design.md',
        'Documentation/Experiment_Protocol.md', 'Documentation/Testing_Manual.md',
        'Research_References/SOURCE_MANIFEST.md', 'Research_References/DOWNLOAD_REQUIRED.md',
        'Tools/Data_Analysis/audit_dataset.py', 'Tools/Data_Analysis/audit_radio_catalog.py',
        'Tests/Unit/test_legacy_audit.py', 'Start_Project.bat', 'Run_Tests.bat',
    ]
    missing = [p for p in required if not (ROOT / p).is_file() or not (ROOT / p).stat().st_size]
    check('required_nonempty_deliverables', not missing, {'missing': missing})

    inventories = []
    original_checks = []
    for filename in ['source_inventory.json', 'installed_library_inventory.json']:
        entries = json.loads((ROOT / 'Documentation' / filename).read_text(encoding='utf-8'))
        if filename == 'source_inventory.json':
            check('twelve_original_sources', len(entries) == 12, len(entries))
        for item in entries:
            snapshot = ROOT / item['project_path']
            matched = snapshot.is_file() and sha256(snapshot) == item['sha256']
            matched = matched and snapshot.stat().st_size == item['bytes']
            inventories.append({'path': item['project_path'], 'matches': matched})
            source = Path(item['source_path'])
            try:
                status = 'unchanged' if sha256(source) == item['sha256'] else 'CHANGED'
            except OSError as exc:
                status = 'unavailable: ' + type(exc).__name__
            original_checks.append({'path': str(source), 'status': status})
    check('all_source_and_library_snapshots_match', all(x['matches'] for x in inventories), inventories)
    check('accessible_originals_unchanged', all(x['status'] != 'CHANGED' for x in original_checks), original_checks)
    for role in ['Transmitter', 'Receiver']:
        sketch = f'{role}_WirelessConfig/{role}_WirelessConfig.ino'
        active = ROOT / f'Firmware/{role}/{sketch}'
        backup = ROOT / f'Firmware/Stable_Backup/LoRa with RL/{sketch}'
        check(f'{role.lower()}_candidate_is_exact_copy', sha256(active) == sha256(backup), str(active.relative_to(ROOT)))

    raw = rows('Data/Raw/indoor_dataset.csv')
    received = sum(int(r['received']) for r in raw)
    counts = Counter(r['run_id'] for r in raw)
    actual = {'rows': len(raw), 'runs': len(counts), 'received': received, 'lost': len(raw) - received}
    expected = {'rows': 1752, 'runs': 44, 'received': 872, 'lost': 880}
    check('independent_raw_counts', actual == expected, actual)
    summary = json.loads((ROOT / 'Data/Derived/dataset_summary.json').read_text(encoding='utf-8'))
    check('derived_summary_matches_raw', all(summary[k] == v for k, v in actual.items()), actual)
    quality = rows('Data/Derived/run_quality.csv')
    check('every_run_audited_once', len(quality) == 44 and Counter(r['run_id'] for r in quality) == Counter(counts.keys()), len(quality))
    check('run_counts_reconcile', all(int(r['attempt_rows']) == counts[r['run_id']] and int(r['received']) + int(r['lost']) == int(r['attempt_rows']) for r in quality), '44 run rows reconciled')
    pilots = {run for run, n in counts.items() if n < 10}
    quarantine = rows('Data/Quarantine/quarantine_review_rows.csv')
    check('quarantine_is_seven_tiny_runs_twenty_rows', len(pilots) == 7 and len(quarantine) == 20 and {r['run_id'] for r in quarantine} == pilots, sorted(pilots))
    check('quarantine_preserves_raw_values_and_line_provenance', all(all(r[k] == raw[int(r['source_line']) - 2][k] for k in raw[0]) for r in quarantine), 'All 16 original columns match their source line')
    check('no_legacy_run_certified_for_evaluation', all(r['usable_for_evaluation'] == 'false' for r in quality), 'Every legacy run is non-evaluation evidence')

    catalog = rows('Data/Derived/configuration_catalog.csv')
    keys = ['sf', 'bandwidth_khz', 'coding_rate', 'tx_power_dbm']
    core = [int(r['config_id']) for r in catalog if r['core_manual_baseline'] == '1']
    candidate = [int(r['config_id']) for r in catalog if r['provisional_rl_candidate'] == '1']
    check('72_unique_radio_tuples', len(catalog) == 72 and len({tuple(r[k] for k in keys) for r in catalog}) == 72 and [int(r['config_id']) for r in catalog] == list(range(1, 73)), len(catalog))
    check('18_core_and_24_candidate_actions', len(core) == 18 and len(candidate) == 24 and set(candidate) - set(core) == {9, 18, 33, 42, 66, 69}, {'core_ids': core, 'candidate_ids': candidate})
    affected = {(int(r['sf']), int(r['bandwidth_khz'])) for r in catalog if r['ldro_mismatch'] == '1'}
    check('inferred_ldro_discrepancies_explicit', affected == {(11, 125), (12, 250)}, sorted(affected))
    check('energy_not_claimed_measured_or_calibrated', all(r['estimated_energy_cost'] == 'NOT_YET_CALIBRATED' for r in catalog), 'All 72 rows explicitly uncalibrated')

    reference_root = ROOT / 'Research_References'
    references = json.loads((reference_root / 'validated_inventory.json').read_text(encoding='utf-8'))
    bad_references = []
    for item in references:
        path = reference_root / item['local_path']
        if not path.is_file() or path.stat().st_size != item['bytes'] or sha256(path) != item['sha256']:
            bad_references.append(item['local_path'])
    check('acquired_references_match_validated_inventory', not bad_references and len(references) == 83, {'files': len(references), 'bytes': sum(r['bytes'] for r in references), 'mismatches': bad_references})

    manual = (ROOT / 'PROJECT_MANUAL.md').read_text(encoding='utf-8')
    topics = [int(x) for x in re.findall(r'^## (\d+)\.', manual, flags=re.M)]
    check('all_70_manual_topics', topics == list(range(1, 71)), topics)
    report = (ROOT / 'PHASE_0_REPORT.md').read_text(encoding='utf-8')
    report_items = set(int(x) for x in re.findall(r'^## (\d+)\.', report, flags=re.M))
    report_items.update(int(x) for x in re.findall(r'^(\d+)\. \*\*', report, flags=re.M))
    check('all_38_report_items', report_items == set(range(1, 39)), sorted(report_items))
    check('phase0_has_no_live_application_entry_point', not (ROOT / 'Application/main.py').exists(), 'Design and offline audit only; no device I/O performed')

    result = {
        'verified_utc': datetime.now(timezone.utc).isoformat(),
        'package_path_at_verification': str(ROOT),
        'status': 'PASS' if all(c['passed'] for c in checks) else 'FAIL',
        'scope': 'Offline package integrity. Does not certify firmware safety, RF behavior or documented expected-failure defects.',
        'checks': checks,
        'check_count': len(checks),
        'failed_count': sum(not c['passed'] for c in checks),
        'legacy_recorder_test_results': 'See legacy_audit_tests.txt: 12 pass, 3 expected failures; unresolved defects.',
    }
    output = ROOT / 'Results/Reports/phase0_validation.json'
    output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ['status', 'check_count', 'failed_count']}))
    for item in checks:
        if not item['passed']:
            print(json.dumps(item))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
