import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile,unittest
from Application.Accounting.events import checked,signed,config,schema_documents,validate,UINT64
from Application.Accounting.fixtures import base,cases,seal
from Application.Accounting.ledger import account,RECEIVED,MISSED,CENSORED,UNKNOWN,UNMATCHED
from Application.Accounting.forensics import analyze,CAPTURES,classify,source_findings
from Application.Shadow.guards import offline_guard

ROOT=Path(__file__).resolve().parents[2]


class GuardedTests(unittest.TestCase):
    def setUp(self):
        self.guard=offline_guard();self.guard.__enter__();self.addCleanup(self.guard.__exit__,None,None,None)


class FixtureTests(GuardedTests):
    pass


def fixture_test(fixture):
    def test(self):
        before=deepcopy(fixture['bundle']);r=account(before)
        self.assertEqual(before,fixture['bundle'],'Accounting mutated source evidence')
        self.assertEqual(r['accounting_pdr'],fixture['expected_accounting_pdr'])
        self.assertEqual(r['gate_pass'],fixture['expected_gate_pass'])
        self.assertIsNone(r['verified_physical_pdr'])
        self.assertFalse(r['hardware_access']);self.assertFalse(r['model_updates'])
        if not r['gate_pass']:
            self.assertTrue(r['missing_reasons']);self.assertIsNone(r['verified_eligible_attempts'])
            self.assertTrue(all(w['accounting_pdr'] is None for w in r['windows']))
        else:
            self.assertEqual(r['accounting_pdr'],r['matched_received']/r['verified_eligible_attempts'])
    return test


for fixture in cases():setattr(FixtureTests,'test_'+fixture['case_id'],fixture_test(fixture))


class EdgeTests(GuardedTests):
    def unknown(self,b):
        r=account(b);self.assertFalse(r['gate_pass']);self.assertIsNone(r['accounting_pdr']);self.assertTrue(r['missing_reasons']);return r
    def test_twenty_losses_burst_carries(self):
        r=account(base(20,received=[]));self.assertEqual([w['trailing_loss_burst'] for w in r['windows']],[10,20])
        self.assertEqual([w['accounting_pdr'] for w in r['windows']],[0,0])
    def test_partial_window_never_admitted(self):
        r=account(base(6));self.assertEqual(r['accounting_pdr'],1);self.assertFalse(r['windows'][0]['complete']);self.assertIsNone(r['windows'][0]['accounting_pdr'])
    def test_matched_count_not_packet_id_span(self):
        b=base()
        for i,r in enumerate(b['tx_events']):r['packet_id']=200+i//4*7
        for i,r in enumerate(b['rx_events']):r['packet_id']=200+i*7
        r=account(seal(b));self.assertEqual(r['verified_eligible_attempts'],10);self.assertEqual(r['accounting_pdr'],1)
    def test_legacy_observations_cannot_supply_denominator(self):
        for value in [{'packet_ids':list(range(1283,1298))+list(range(1950,1965))},'DATA,1,7,125,5,10,0,NA,NA,0,-50,9.5',None,[]]:self.unknown(value)
    def test_physical_domain_rejected(self):
        b=base();b['evidence_domain']='VERIFIED_PHYSICAL';self.unknown(b)
    def test_unknown_coverage_field_rejected(self):
        b=base();b['coverage']['trust_me']=True;self.unknown(b)
    def test_catalog_digest_is_pinned(self):
        b=base();b['coverage']['catalog_sha256']='f'*64
        for r in b['tx_events']+b['rx_events']:r['catalog_sha256']='f'*64
        self.assertIn('UNRECOGNIZED_CANONICAL_CATALOG',self.unknown(seal(b))['missing_reasons'])
    def test_conflicting_duplicate_rx_rejected(self):
        b=base();extra=deepcopy(b['rx_events'][0]);extra['rssi_dbm']=-90;b['rx_events'].append(extra)
        self.assertTrue(self.unknown(seal(b))['invalid_records'])
    def test_distinct_rx_events_same_attempt_count_once(self):
        b=base(1);r=deepcopy(b['rx_events'][0]);r['rx_event_id']='2';b['rx_events'].append(r)
        b['coverage']['segments'][0]['rx_sequence_last']='2';r=account(seal(b))
        self.assertEqual(r['matched_received'],1);self.assertEqual(len(r['duplicates']),1)
    def test_duplicate_tx_export_not_extra_attempt(self):
        b=base();b['tx_events'].append(deepcopy(b['tx_events'][0]));r=account(seal(b));self.assertEqual(r['verified_eligible_attempts'],10)
    def test_ledger_digest_detects_deletion(self):
        b=base();b['rx_events'].pop();r=self.unknown(b);self.assertIn('RX_LEDGER_DIGEST_MISMATCH',r['missing_reasons'])
    def test_tampered_checksum_is_rejected(self):
        b=base();b['rx_events'][0]['rssi_dbm']=-81;r=self.unknown(seal(b,False));self.assertTrue(r['invalid_records'])
    def test_firmware_mismatch_is_rejected(self):
        b=base();b['coverage']['segments'][0]['tx_firmware_id']='e'*64;self.unknown(b)
    def test_boolean_integer_nan_and_bad_signals(self):
        for field,value in [('packet_id',True),('rssi_dbm',-165),('snr_db',float('nan')),('snr_db',.1),('rx_event_id',str(UINT64+1))]:
            r=deepcopy(base(1)['rx_events'][0]);r[field]=value
            with self.assertRaises((ValueError,TypeError)):checked(r,'rx')
    def test_schema_matches_fixture_contract(self):
        schemas=schema_documents();b=base(1);validate(b,schemas['accounting_bundle_schema.json'])
        self.assertFalse(schemas['rx_observation_schema.json']['additionalProperties'])
    def test_payload_hash_is_actual_payload_bytes(self):
        b=base(1);r=b['tx_events'][0];self.assertEqual(r['payload_sha256'],hashlib.sha256(('synthetic:'+r['boot_id']+':1').encode()).hexdigest())
    def test_cross_boot_windows_stay_separate(self):
        for c in cases():
            if c['case_id'] in {'tx_reboot_bounded_segments','rx_reboot_bounded_segments'}:
                r=account(c['bundle']);self.assertEqual(len(r['windows']),2);self.assertFalse(any(w['complete'] for w in r['windows']))
    def test_clock_regression_rejected(self):
        b=base();b['rx_events'][5]['device_time_us']='1';self.unknown(seal(b))
    def test_overlapping_coverage_rejected(self):
        b=base();b['coverage']['segments'].append(deepcopy(b['coverage']['segments'][0]));self.unknown(b)
    def test_oversized_or_unbounded_records_refused(self):
        b=base();b['tx_events']={};self.unknown(b)
    def test_censored_attempts_are_not_losses(self):
        c=next(c for c in cases() if c['case_id']=='capture_start_gap');r=self.unknown(c['bundle'])
        self.assertTrue(any(x['classification']==CENSORED for x in r['classifications']))
        self.assertFalse(any(x['classification']==MISSED for x in r['classifications']))
    def test_scheduled_is_not_an_attempt(self):
        b=base(1);b['tx_events']=b['tx_events'][:1];b['tx_events'][0].update(event_type='SCHEDULED',status='INTENT')
        b['coverage']['segments'][0]['tx_sequence_last']='1';self.unknown(seal(b))
    def test_orphan_invalidates_segment_and_window_numbers(self):
        c=next(c for c in cases() if c['case_id']=='unmatched_rx');r=self.unknown(c['bundle'])
        self.assertTrue(all(s['accounting_pdr'] is None for s in r['segments']))
    def test_no_hardware_or_learning_imports(self):
        forbidden=('serial','subprocess','ctypes','socket','Application.Communication','Application.Learning.q_learning','Application.Bandits.learning')
        for p in (ROOT/'Application/Accounting').glob('*.py'):
            for n in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
                names=[a.name for a in n.names] if isinstance(n,ast.Import) else [n.module or ''] if isinstance(n,ast.ImportFrom) else []
                self.assertFalse(any(name==bad or name.startswith(bad+'.') for name in names for bad in forbidden),p.name)
    def test_faculty_demo_is_synthetic_and_has_no_hardware(self):
        from Application.Accounting.demo import render_demo
        text=render_demo();self.assertIn('9/10 = 90%',text);self.assertIn('VERIFIED PHYSICAL PDR: UNKNOWN',text)
        self.assertIn('TX identity (node/boot/attempt)',text)
    def test_configuration_disables_physical_and_learning_paths(self):
        c=json.loads((ROOT/'Configuration/phase8c.json').read_text())
        self.assertEqual(c['window_eligible_attempts'],10)
        for field in ['physical_admission','hardware_access','serial_enumeration','radio_control','training','model_updates','firmware_changes']:self.assertIs(c[field],False)


class ForensicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with offline_guard():cls.analyses={name:analyze(ROOT,name) for name in CAPTURES}
    def test_both_hashes_and_journals_exact(self):
        for name,r in self.analyses.items():
            self.assertEqual(r['sha256'],CAPTURES[name][2]);self.assertTrue(r['journal_reconstructs_exact_bytes'])
            self.assertEqual(r['content_bytes']+r['delimiter_bytes'],r['byte_count']);self.assertEqual(sum(r['byte_frequency'].values()),r['byte_count'])
    def test_full_line_counts(self):
        self.assertEqual([r['line_count'] for r in self.analyses.values()],[1680,26794])
        for r in self.analyses.values():self.assertEqual(sum(r['line_classes'].values()),r['line_count'])
    def test_zero_literal_125_and_correct_prefix_bucket(self):
        for r in self.analyses.values():self.assertEqual(r['standalone_literal_125'],0)
        r=self.analyses['live_8b1'];self.assertEqual(r['csv_125_tails'],13197)
        self.assertIn(('125,5,10,0,NA,NA,0,-46,9.75',12686),r['csv_125_tail_values'])
    def test_offsets_reproduce_original_bytes(self):
        for name,r in self.analyses.items():
            raw=(ROOT/CAPTURES[name][0]/'observed_serial.txt').read_bytes()
            for examples in r['examples'].values():
                for e in examples:
                    data=raw[e['start_byte']:e['content_end_byte']]
                    self.assertEqual(data.decode('ascii','backslashreplace'),e['text']);self.assertEqual(classify(data),e['classification'])
                    self.assertEqual(raw[e['content_end_byte']:e['end_byte']].hex(),e['delimiter_hex'])
    def test_timestamps_and_read_coverage(self):
        for r in self.analyses.values():
            self.assertLess(r['host_timestamp_elapsed_max_disagreement_s'],.001)
            self.assertEqual(r['reads'][0]['start_byte'],0);self.assertEqual(r['reads'][-1]['end_byte'],r['byte_count'])
            for a,b in zip(r['reads'],r['reads'][1:]):self.assertEqual(a['end_byte'],b['start_byte'])
    def test_cross_read_lines_preserve_receptions(self):
        self.assertEqual([r['cross_read_lines'] for r in self.analyses.values()],[6,796])
        self.assertEqual([r['cross_read_data_records'] for r in self.analyses.values()],[0,1])
    def test_fifteen_only_and_no_invented_loss(self):
        for name,r in self.analyses.items():
            self.assertEqual(r['metrics']['received'],15);self.assertEqual(len(set(r['metrics']['packet_ids'])),15)
            self.assertIsNone(r['metrics']['verified_pdr']);self.assertIsNone(r['metrics']['confirmed_rf_losses'])
            self.assertFalse(account({'rx':r['accepted_records']})['gate_pass'])
    def test_burst_precedes_first_data(self):
        r=self.analyses['live_8b1'];tail=r['class_ranges']['CSV_TAIL_STARTING_125']
        self.assertLess(tail['last_end_byte'],r['first_data_byte']);self.assertLess(tail['last_elapsed_s'],1.474)
    def test_source_relationship_remains_unknown(self):
        r=source_findings(ROOT);self.assertEqual(r['deployment']['exact_relationship'],'UNKNOWN')
        self.assertTrue(all(x['byte_identical'] for x in r['backup_matches']))
    def test_baseline_and_archived_living_docs_preserved(self):
        b=json.loads((ROOT/'Documentation/Phase8C_Baseline_Manifest.json').read_text())
        for rel,sha in b['files'].items():
            p=ROOT/('Documentation/History/Phase8B_Live_Before_Phase8C/'+rel if rel in b['living'] else rel)
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),sha,rel)


class PublicationTests(GuardedTests):
    def test_manifest_verification_and_tamper_rejection(self):
        from Application.Accounting.reporting import verify_build
        from Application.Accounting.events import digest
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);context={'synthetic':True};identifier=digest(context)[:24]
            folder=root/'Results/Phase8C'/identifier;folder.mkdir(parents=True)
            raw=b'fixture evidence\n';(folder/'evidence.txt').write_bytes(raw)
            manifest=dict(build_id=identifier,context=context,context_sha256=digest(context),
                artifacts={'evidence.txt':dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())})
            (folder/'manifest.json').write_text(json.dumps(manifest))
            self.assertEqual(verify_build(root,identifier)['status'],'PASS')
            (folder/'evidence.txt').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'artifact mismatch'):verify_build(root,identifier)
    def test_unsafe_build_id_refused(self):
        from Application.Accounting.reporting import verify_build
        for value in ['../Phase8B','COM12','',None]:
            with self.assertRaises(ValueError):verify_build(ROOT,value)
    def test_manifest_cannot_escape_build(self):
        from Application.Accounting.reporting import verify_build
        from Application.Accounting.events import digest
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);context={};identifier=digest(context)[:24]
            folder=root/'Results/Phase8C'/identifier;folder.mkdir(parents=True)
            manifest=dict(build_id=identifier,context=context,context_sha256=digest(context),artifacts={'../outside':dict(bytes=0,sha256='0'*64)})
            (folder/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'Unsafe'):verify_build(root,identifier)
    def test_publication_uses_existing_atomic_writer(self):
        from Application.Learning.q_persistence import atomic_versioned
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'evidence.json'
            self.assertEqual(atomic_versioned(path,b'{}\n'),'CREATED')
            self.assertEqual(atomic_versioned(path,b'{}\n'),'VERIFIED_EXISTING')
            with self.assertRaises(ValueError):atomic_versioned(path,b'changed')
            self.assertEqual(path.read_bytes(),b'{}\n')


if __name__=='__main__':unittest.main()
