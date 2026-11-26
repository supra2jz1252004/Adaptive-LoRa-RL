"""Phase 2 offline regressions: scientific admission, recovery and publication."""
import copy, csv, io, json, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from Application.Communication.scenarios import packet
from Application.Communication.transport import TransportEvent
from Application.Configuration_Control.catalog import by_id, CATALOG
from Application.Data_Collection.recorder import FoundationRecorder
from Application.Data_Collection.accounting import AttemptBoundary
from Application.Utilities.settings import PROJECT_ROOT, Settings
from Application.Data_Pipeline.core import Context, digest, strict_json, output_root
from Application.Data_Pipeline import historical, sessions, windows
from Application.Data_Pipeline.pipeline import run, verify_lineage, publish
from Application.Data_Pipeline.recovery import inspect, recover
from Application.Data_Pipeline.schemas import PipelineError, validate, TABLES

POLICY=json.loads((PROJECT_ROOT/'Configuration/data_pipeline_v2.json').read_text())

class HistoricalPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx=Context(PROJECT_ROOT,POLICY);historical.ingest(cls.ctx);windows.build(cls.ctx)
        cls.rows=[r for r in cls.ctx.tables['attempt_evidence'] if r['is_attempt']]
        cls.summary=windows.summarize(cls.ctx)['by_domain']['HISTORICAL']

    def test_all_historical_strings_ids_and_designations_retained(self):
        original=list(csv.DictReader(io.StringIO((PROJECT_ROOT/POLICY['historical_file']).read_text())))
        self.assertEqual([r['original_row'] for r in self.rows],original)
        self.assertEqual(len(self.rows),1752);self.assertEqual(len({r['source_run_id'] for r in self.rows}),44)
        self.assertEqual(sum(r['legacy_received'] for r in self.rows),872)

    def test_source_hash_mismatch_fails_closed(self):
        ctx=Context(PROJECT_ROOT,{**POLICY,'historical_sha256':'0'*64})
        with self.assertRaisesRegex(PipelineError,'SHA-256 mismatch'):historical.ingest(ctx)

    def test_raw_hash_unchanged(self):
        self.ctx.sources.verify();self.assertEqual(digest((PROJECT_ROOT/POLICY['historical_file']).read_bytes()),POLICY['historical_sha256'])

    def test_loss_evidence_is_not_measured_negative(self):
        counts=self.summary['evidence_types'];self.assertEqual(counts['SEQUENCE_GAP_INFERRED'],842)
        self.assertEqual(counts['LEGACY_INFERRED_UNVERIFIED'],38)
        self.assertEqual(counts.get('EXPLICIT_ATTEMPT_MISSED',0),0)

    def test_pilot_quarantine_has_prior_lineage_and_no_raw_deletion(self):
        rows=[r for r in self.ctx.tables['run_quality'] if r['status']=='QUARANTINE_PILOT']
        self.assertEqual({r['source_run_id'] for r in rows},set(POLICY['quarantine_run_ids']))
        self.assertTrue(all(r['quarantine_source']['source_ref'].startswith('csv:') for r in rows))
        self.assertEqual(sum(r['quarantined'] for r in self.rows),20)

    def test_bad_pdr_is_not_quarantine_criterion(self):
        self.assertEqual(self.summary['run_quality'],{'QUARANTINE_PILOT':7,'ACCEPT_EXPLORATORY':36,'MIXED_LOCATION':1})
        accepted={r['source_run_id'] for r in self.ctx.tables['run_quality'] if r['status']=='ACCEPT_EXPLORATORY'}
        self.assertTrue(any(r['source_run_id'] in accepted and r['received']/r['attempts']<.2 for r in self.ctx.tables['run']))

    def test_mixed_floor_segments_retain_run_and_exact_transition(self):
        rows=[r for r in self.rows if r['source_run_id']=='RUN_20260912_154326']
        self.assertEqual(len(rows),52);self.assertEqual([r['floor'] for r in rows],['14']*42+['13']*10)
        self.assertNotEqual(rows[41]['segment_id'],rows[42]['segment_id']);self.assertEqual(rows[42]['source_ref'],'csv:426')

    def test_gps_questionable_coordinates_preserved(self):
        row=next(r for r in self.rows if r['gps_quality']=='GPS_REVIEW_REQUIRED')
        self.assertEqual((row['packet_id'],row['satellites'],row['latitude'],row['longitude']),(791,0,16.49399,80.501099))

    def test_signals_exist_only_on_direct_receptions(self):
        for row in self.rows:
            self.assertEqual(row['rssi_dbm'] is not None,row['evidence_type']=='DIRECT_RECEIVED')
            self.assertEqual(row['snr_db'] is not None,row['evidence_type']=='DIRECT_RECEIVED')

    def test_no_historical_physical_denominator_or_learning_claim(self):
        self.assertTrue(all(not r['denominator_complete'] for r in self.ctx.tables['run']))
        self.assertTrue(all(not r['usable_for_evaluation'] and not r['usable_for_learning'] for r in self.ctx.tables['run_quality']))

    def check_size(self,size,complete,partial):
        stats=self.summary['windows'][str(size)];self.assertEqual((stats['complete'],stats['partial'],stats['represented_attempts']),(complete,partial,1732))
        for w in self.ctx.tables['decision_window']:
            if w['target_attempts']==size:self.assertEqual(w['complete'],w['attempts']==size)
    def test_five_attempt_windows(self):self.check_size(5,335,26)
    def test_ten_attempt_windows(self):self.check_size(10,160,34)
    def test_twenty_attempt_windows(self):self.check_size(20,69,35)

    def test_partials_zero_reception_and_unknown_denominator(self):
        for w in self.ctx.tables['decision_window']:
            self.assertIsNone(w['unknown_count']);self.assertEqual(w['pdr_observed'],w['received']/w['attempts'])
            self.assertEqual(w['no_reception'],w['received']==0)
            if w['no_reception']:self.assertGreater(w['inferred_lost'],0);self.assertIsNone(w['mean_rssi'])
            if not w['complete']:self.assertEqual(w['partial_reason'],'SAFE_SEGMENT_ENDED')

    def test_all_lineage_resolves_and_windows_conserve_segments(self):
        self.assertEqual(verify_lineage(self.ctx)['status'],'PASS')

    def test_schema_rejects_unknown_as_loss_and_signal_imputation(self):
        row=copy.deepcopy(next(r for r in self.rows if r['evidence_type']!='DIRECT_RECEIVED'))
        row['rssi_dbm']=-120
        with self.assertRaises(PipelineError):validate('attempt_evidence',row)
        row['rssi_dbm']=None;row['evidence_type']='UNKNOWN_CENSORED'
        with self.assertRaises(PipelineError):validate('attempt_evidence',row)

    def test_every_column_documented_and_split_metadata_grouped(self):
        self.assertTrue(all(f['description'] and f['type'] for t in TABLES.values() for f in t.values()))
        splits=self.ctx.tables['split_metadata'];self.assertEqual(len(splits),44)
        self.assertTrue(all(s['assignment']=='UNASSIGNED' and s['group_route'] is None and s['group_day']=='2026-09-12' for s in splits))

    def test_catalog_remains_all_72(self):self.assertEqual(len(CATALOG),72)

class SessionPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name).resolve()
        (self.root/'Configuration').mkdir();(self.root/'Configuration/data_pipeline_v2.json').write_text(json.dumps(POLICY))
        self.guard=patch('Application.Communication.transport.RealSerialTransport.open',side_effect=AssertionError('No hardware'))
        self.guard.start();self.addCleanup(self.guard.stop)
    def make(self,events,*,anchor=None,config=1,explicit=None,evidence='SIMULATED',start=0):
        with FoundationRecorder(self.root,Settings(),evidence=evidence) as rec:
            if anchor is not None:rec.receive(self.line(anchor,0,config=config))
            rec.start_run(start,by_id(config),floor='test',place='offline')
            for item in events:rec.receive(item)
            boundary=None if explicit is None else AttemptBoundary(rec.tracker.epoch.epoch_id,config,explicit,'MOCK_GROUND_TRUTH')
            rec.stop_run(max(rec.tracker.last_time,start)+1,boundary)
        return rec.store.path
    def load(self,path):
        ctx=Context(self.root,POLICY);sessions.ingest_session(ctx,path.relative_to(self.root).as_posix());windows.build(ctx);verify_lineage(ctx);return ctx
    def line(self,pid,at,config=1,**kw):
        raw=packet(pid,**kw).decode().split(',')
        raw[2:6]=[str(x) for x in by_id(config).as_tuple()]
        return TransportEvent('line',at,','.join(raw).encode())
    def attempts(self,ctx):return [r for r in ctx.tables['attempt_evidence'] if r['is_attempt']]

    def test_leading_and_internal_inference_match_phase1(self):
        ctx=self.load(self.make([self.line(504,6),self.line(506,10)],anchor=500,start=5.2))
        self.assertEqual([(r['packet_id'],r['evidence_type']) for r in self.attempts(ctx)],[(503,'TIMING_INFERRED'),(504,'DIRECT_RECEIVED'),(505,'SEQUENCE_GAP_INFERRED'),(506,'DIRECT_RECEIVED')])

    def test_high_sf_does_not_inherit_two_second_leading_rule(self):
        ctx=self.load(self.make([self.line(504,6,config=61)],anchor=500,start=5.2,config=61))
        self.assertEqual(len(self.attempts(ctx)),1)

    def test_stale_anchor_does_not_admit_leading_loss(self):
        ctx=self.load(self.make([self.line(520,30)],anchor=500,start=25))
        self.assertEqual(len(self.attempts(ctx)),1)

    def test_reset_before_first_rx_is_retained(self):
        ctx=self.load(self.make([self.line(1,6),self.line(3,8)],anchor=500,start=5.2))
        self.assertEqual([r['packet_id'] for r in self.attempts(ctx)],[1,2,3])
        self.assertTrue(any('RESET_BEFORE_FIRST' in b['reason'] for b in ctx.tables['boundary']))

    def test_duplicate_is_excluded_and_reorder_breaks_inference(self):
        ctx=self.load(self.make([self.line(100,1),self.line(102,2),self.line(100,3),self.line(99,4),self.line(101,5)]))
        self.assertEqual(sum(r['evidence_type']=='DUPLICATE' for r in ctx.tables['attempt_evidence']),1)
        self.assertTrue(any('AMBIGUOUS_ID_DECREASE' in r['reason'] for r in ctx.tables['boundary']))

    def test_malformed_signal_breaks_gap_and_retains_rejection(self):
        ctx=self.load(self.make([self.line(1,1),self.line(2,2,rssi='NaN'),self.line(6,3)]))
        self.assertEqual([r['packet_id'] for r in self.attempts(ctx)],[1,6])
        self.assertTrue(any(r['evidence_type']=='REJECTED_INPUT' for r in ctx.tables['attempt_evidence']))

    def test_disconnect_reconnect_cannot_bridge_losses(self):
        ctx=self.load(self.make([self.line(1,1),TransportEvent('disconnected',2),TransportEvent('reconnected',3),self.line(8,4)]))
        self.assertEqual([r['packet_id'] for r in self.attempts(ctx)],[1,8])
        self.assertNotEqual(*[r['segment_id'] for r in self.attempts(ctx)])

    def test_simulated_reboot_is_explicit_and_splits_windows(self):
        ctx=self.load(self.make([self.line(1,1),TransportEvent('boot',2,node='tx'),self.line(1,3)]))
        self.assertEqual(len(self.attempts(ctx)),2)
        self.assertEqual(sum(b['physical_boot_confirmed'] for b in ctx.tables['boundary']),1)

    def test_config_change_breaks_sequence_inference(self):
        ctx=self.load(self.make([self.line(1,1),self.line(8,2,config=2)]))
        self.assertEqual(len(self.attempts(ctx)),2)
        self.assertNotEqual(*[r['config_hash'] for r in self.attempts(ctx)])

    def test_config_control_status_is_retained_and_pause_breaks_gap(self):
        ctx=self.load(self.make([self.line(1,1),TransportEvent('line',2,b'CONFIG_SENT,1'),self.line(8,3)]))
        self.assertEqual(len(self.attempts(ctx)),2)
        self.assertTrue(any('CONTROL_TIMING' in b['reason'] for b in ctx.tables['boundary']))

    def test_huge_gap_is_unknown_not_thousands_of_losses(self):
        ctx=self.load(self.make([self.line(1,1),self.line(10000,2)]))
        self.assertEqual(len(self.attempts(ctx)),2)
        self.assertTrue(any(b['reason']=='HUGE_SEQUENCE_GAP' for b in ctx.tables['boundary']))

    def test_tail_is_censored_without_attempt_boundary(self):
        ctx=self.load(self.make([self.line(1,1),TransportEvent('timeout',10000)]))
        self.assertEqual(len(self.attempts(ctx)),1)
        self.assertTrue(any('TAIL' in r['reason'] and r['evidence_type']=='UNKNOWN_CENSORED' for r in ctx.tables['attempt_evidence']))

    def test_new_producer_retains_explicit_boundary_and_pipeline_admits_it(self):
        path=self.make([self.line(1,1)],explicit=12);ctx=self.load(path)
        self.assertEqual(len(self.attempts(ctx)),12)
        self.assertEqual(sum(r['evidence_type']=='EXPLICIT_ATTEMPT_MISSED' for r in self.attempts(ctx)),11)
        self.assertTrue(any(w['complete'] and w['no_reception'] for w in ctx.tables['decision_window']))

    def test_legacy_summary_without_boundary_cannot_prove_trailing_loss(self):
        path=self.make([self.line(1,1)],explicit=3)
        events=[json.loads(x) for x in (path/'events.jsonl').read_text().splitlines()]
        for e in events:
            if e['kind']=='run_stopped':e['payload'].pop('attempt_boundary')
        (path/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
        ctx=self.load(path);self.assertEqual(len(self.attempts(ctx)),1);self.assertEqual(len(ctx.discrepancies),1)

    def test_silent_run_has_metadata_unknown_intervals_and_no_windows(self):
        ctx=self.load(self.make([TransportEvent('timeout',100)]))
        self.assertEqual(len(ctx.tables['run']),1);self.assertFalse(self.attempts(ctx));self.assertFalse(ctx.tables['decision_window'])

    def test_future_live_journal_ingestion_remains_observation_only(self):
        ctx=self.load(self.make([self.line(1,1),self.line(3,2)],evidence='LIVE_EXPLORATORY'))
        self.assertEqual(len(self.attempts(ctx)),3)
        self.assertTrue(all(r['evidence_domain']=='LIVE_EXPLORATORY' for r in self.attempts(ctx)))

    def test_live_cannot_promote_simulator_boundary(self):
        path=self.make([self.line(1,1)],explicit=3)
        meta=json.loads((path/'session.json').read_text());meta['evidence']='LIVE_EXPLORATORY';(path/'session.json').write_text(json.dumps(meta))
        lines=[json.loads(x) for x in (path/'events.jsonl').read_text().splitlines()]
        for e in lines:e['evidence']='LIVE_EXPLORATORY'
        (path/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in lines))
        self.assertEqual(len(self.attempts(self.load(path))),1)

    def test_partial_final_line_preserved_and_recovered_without_bridge(self):
        path=self.make([self.line(1,1)]);p=path/'events.jsonl';p.write_bytes(p.read_bytes()+b'{"schema_version":')
        original=p.read_bytes();ctx=self.load(path)
        self.assertEqual(p.read_bytes(),original);self.assertEqual(len(ctx.recoveries),1)
        self.assertEqual(ctx.recoveries[0]['issues'][0]['reason'],'UNCOMMITTED_OR_TRUNCATED_FINAL_LINE')
        self.assertTrue(any((d/'original/events.jsonl').read_bytes()==original for d in (self.root/'Data/Recovery').glob('phase2_*')))

    def test_missing_completion_and_interrupted_completion_recovery(self):
        for contents in (None,b'{"status":',b'{"status":"interrupted","ended_utc":"test"}'):
            with self.subTest(contents=contents):
                path=self.make([self.line(1,1)]);p=path/'completion.json'
                if contents is None:p.unlink()
                else:p.write_bytes(contents)
                ctx=self.load(path);self.assertTrue(ctx.recoveries)
                self.assertTrue(any(i['reason'].startswith('COMPLETION_') for i in ctx.recoveries[0]['issues']))

    def test_recovery_idempotent_does_not_rewrite_files(self):
        path=self.make([]);(path/'completion.json').unlink();self.load(path)
        before={p.relative_to(self.root).as_posix():(digest(p.read_bytes()),p.stat().st_mtime_ns) for p in (self.root/'Data/Recovery').rglob('*') if p.is_file()}
        self.load(path)
        after={p.relative_to(self.root).as_posix():(digest(p.read_bytes()),p.stat().st_mtime_ns) for p in (self.root/'Data/Recovery').rglob('*') if p.is_file()}
        self.assertEqual(before,after)

    def test_recovery_storage_failure_never_alters_sources(self):
        path=self.make([]);(path/'completion.json').unlink();before={p.name:p.read_bytes() for p in path.iterdir()}
        original=Path.write_bytes
        def fail(p,data):
            if p.name=='recovered_events.jsonl':raise OSError('injected disk full')
            return original(p,data)
        with patch.object(Path,'write_bytes',fail),self.assertRaisesRegex(PipelineError,'storage failure'):self.load(path)
        self.assertEqual(before,{p.name:p.read_bytes() for p in path.iterdir()});self.assertTrue(self.load(path).recoveries)

    def test_interior_corruption_creates_boundary_between_valid_records(self):
        path=self.make([self.line(1,1),self.line(4,2)])
        lines=(path/'events.jsonl').read_bytes().splitlines(keepends=True)
        i=next(i for i,x in enumerate(lines) if b'"transport_line"' in x and b'DATA,4,' in x)
        lines.insert(i,b'{broken}\n');(path/'events.jsonl').write_bytes(b''.join(lines))
        self.assertEqual([r['packet_id'] for r in self.attempts(self.load(path))],[1,4])

    def test_missing_run_stop_is_censored(self):
        path=self.make([self.line(1,1)]);lines=[json.loads(x) for x in (path/'events.jsonl').read_text().splitlines()]
        (path/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in lines if e['kind']!='run_stopped'))
        ctx=self.load(path);self.assertTrue(any('MISSING_RUN_STOP' in b['reason'] for b in ctx.tables['boundary']))

    def test_identical_rerun_reuses_verified_outputs(self):
        self.make([self.line(1,1),self.line(4,2)])
        _,one,_,reused=run(self.root,include_historical=False);self.assertFalse(reused)
        dest=self.root/one['derived_directory']/'data_pipeline_manifest.json';mtime=dest.stat().st_mtime_ns
        _,two,_,reused=run(self.root,include_historical=False);self.assertTrue(reused);self.assertEqual(one,two);self.assertEqual(mtime,dest.stat().st_mtime_ns)

    def test_semantic_outputs_reproducible_across_fresh_roots(self):
        self.make([self.line(1,1),self.line(4,2)])
        with tempfile.TemporaryDirectory() as other:
            shutil.copytree(self.root,other,dirs_exist_ok=True)
            _,a,_,_=run(self.root,include_historical=False);_,b,_,_=run(other,include_historical=False)
            self.assertEqual(a['semantic_sha256'],b['semantic_sha256']);self.assertEqual(a['build_id'],b['build_id'])

    def test_published_artifact_tampering_is_not_overwritten(self):
        self.make([]);_,m,_,_=run(self.root,include_historical=False)
        p=self.root/m['clean_directory']/'clean_attempts.csv';p.write_bytes(b'changed')
        with self.assertRaisesRegex(PipelineError,'incomplete/altered'):run(self.root,include_historical=False)
        self.assertEqual(p.read_bytes(),b'changed')

    def test_publication_storage_failure_does_not_change_source(self):
        path=self.make([self.line(1,1)]);before={p.name:p.read_bytes() for p in path.iterdir()}
        original=Path.write_bytes
        def fail(p,data):
            if p.name=='decision_windows_10.csv':raise OSError('injected disk full')
            return original(p,data)
        with patch.object(Path,'write_bytes',fail),self.assertRaisesRegex(PipelineError,'storage failure'):run(self.root,include_historical=False)
        self.assertEqual(before,{p.name:p.read_bytes() for p in path.iterdir()})
        self.assertFalse(list((self.root/'Data/Derived').glob('phase2_*')))
        self.assertTrue(run(self.root,include_historical=False)[1])

    def test_strict_json_rejects_duplicate_keys_and_nonfinite_numbers(self):
        for raw in ('{"a":1,"a":2}','{"a":NaN}','{"a":Infinity}','{"a":1e999}'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):strict_json(raw)

    def test_source_mutation_during_processing_detected(self):
        path=self.make([]);ctx=self.load(path);(path/'events.jsonl').write_bytes(b'changed')
        with self.assertRaisesRegex(PipelineError,'Source changed'):ctx.sources.verify()

    def test_prestart_packet_excluded_without_destroying_leading_anchor(self):
        ctx=self.load(self.make([self.line(502,5.5),self.line(504,6)],anchor=500,start=5.2))
        self.assertEqual([r['packet_id'] for r in self.attempts(ctx)],[503,504])
        self.assertTrue(any(r['evidence_type']=='PRESTART_EXCLUDED' for r in ctx.tables['attempt_evidence']))

    def test_id_wrap_is_boundary_not_billions_of_inferred_attempts(self):
        ctx=self.load(self.make([self.line(2**32-1,1),self.line(0,2)]))
        self.assertEqual(len(self.attempts(ctx)),2)
        self.assertNotEqual(*[r['segment_id'] for r in self.attempts(ctx)])

    def test_source_epoch_change_without_boot_event_stops_inference(self):
        path=self.make([self.line(1,1),self.line(6,2)])
        events=[json.loads(x) for x in (path/'events.jsonl').read_text().splitlines()];changed=False
        for event in events:
            if event['kind']=='transport_line' and 'DATA,6,' in event['payload']['raw']['preview']:changed=True
            if changed:event['epoch_id']='new_unexplained_epoch'
        (path/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
        ctx=self.load(path);self.assertEqual([r['packet_id'] for r in self.attempts(ctx)],[1,6])

    def test_structurally_valid_final_json_without_newline_is_uncommitted(self):
        path=self.make([self.line(1,1)]);p=path/'events.jsonl';p.write_bytes(p.read_bytes().rstrip(b'\n'))
        ctx=self.load(path);self.assertTrue(ctx.recoveries)
        self.assertTrue(any('MISSING_RUN_STOP' in b['reason'] for b in ctx.tables['boundary']))

    def test_orphan_clean_publish_adopted_only_after_hash_verification(self):
        self.make([self.line(1,1)]);original=Path.rename
        def fail(p,target):
            if p.name=='derived':raise OSError('injected interruption after Clean publish')
            return original(p,target)
        with patch.object(Path,'rename',fail),self.assertRaisesRegex(PipelineError,'storage failure'):run(self.root,include_historical=False)
        self.assertEqual(len(list((self.root/'Data/Clean').glob('phase2_*'))),1)
        _,manifest,_,reused=run(self.root,include_historical=False);self.assertFalse(reused)
        self.assertTrue((self.root/manifest['derived_directory']/'data_pipeline_manifest.json').is_file())

    def test_explicit_boundary_cannot_claim_silent_nominal_start_as_proven_attempts(self):
        path=self.make([],anchor=500,start=5.2,explicit=510)
        ctx=self.load(path);self.assertFalse(self.attempts(ctx));self.assertFalse(ctx.tables['decision_window'])

    def test_output_path_guard_rejects_raw_or_redirected_storage(self):
        with self.assertRaises(PipelineError):output_root(self.root,'Data/Raw')
        original=Path.resolve
        def redirected(p,*a,**kw):
            if p==self.root/'Data/Clean':return self.root/'Data/Raw'
            return original(p,*a,**kw)
        with patch.object(Path,'resolve',redirected),self.assertRaises(PipelineError):output_root(self.root,'Data/Clean')
