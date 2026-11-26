import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from Application.Communication.scenarios import packet
from Application.Communication.transport import TransportEvent
from Application.Configuration_Control.catalog import by_id
from Application.Data_Collection.recorder import FoundationRecorder
from Application.main import mock_demo
from Application.Storage.session_store import SessionStore
from Application.Utilities.errors import StorageError
from Application.Utilities.settings import PROJECT_ROOT, Settings


class FoundationSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_all_mock_cases_run_end_to_end_without_real_serial(self):
        with patch('Application.Communication.transport.RealSerialTransport.open',side_effect=AssertionError('Hardware must not open')):
            result=mock_demo(Settings(),self.root)
        dest=Path(result['session_directory'])
        events=[json.loads(line) for line in (dest/'events.jsonl').read_text().splitlines()]
        kinds={e['kind'] for e in events}
        self.assertTrue({'transport_mock_loss','transport_disconnected','transport_reconnected','boot_observed','parse_rejected','packet_accounting','run_stopped'} <= kinds)
        self.assertTrue(all(e['evidence']=='SIMULATED' for e in events))
        self.assertEqual(result['rejected_lines'],2)
        self.assertEqual(result['summary']['counts']['trailing_lost'],1)
        self.assertFalse(result['summary']['formal_evaluation_eligible'])
        self.assertEqual(json.loads((dest/'completion.json').read_text())['status'],'completed')
        self.assertFalse((self.root/'Data/Raw').exists())

    def test_each_run_uses_new_session_directory_and_retains_previous(self):
        a=mock_demo(Settings(),self.root)
        before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(a['session_directory']).iterdir()}
        b=mock_demo(Settings(),self.root)
        self.assertNotEqual(a['session_directory'],b['session_directory'])
        self.assertEqual(before,{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(a['session_directory']).iterdir()})

    def test_invalid_signal_never_enters_counts_or_bridges_gap(self):
        with FoundationRecorder(self.root,Settings()) as rec:
            rec.receive(TransportEvent('line',0,packet(500)))
            rec.start_run(5.2,by_id(1))
            rec.receive(TransportEvent('line',6,packet(504,rssi='NaN')))
            rec.receive(TransportEvent('line',8,packet(506)))
            summary=rec.stop_run(10)
            self.assertEqual(summary['counts']['received'],1)
            self.assertEqual(summary['counts']['inferred_lost'],0)
            self.assertIn('REJECTED_LINE_OBSERVATION_GAP',summary['metadata']['flags'])
        text=(rec.store.path/'events.jsonl').read_text()
        self.assertIn('NaN',text)  # raw rejected evidence retained, not numeric NaN

    def test_config_event_clears_leading_anchor(self):
        for event in ['CONFIG_QUEUED,2,7,125,5,14','CONFIG_SYNCED,1,7,125,5,10','CONFIG_APPLIED_UNCONFIRMED,1,7,125,5,10']:
            with self.subTest(event=event),FoundationRecorder(self.root,Settings()) as rec:
                rec.receive(TransportEvent('line',0,packet(500)))
                rec.receive(TransportEvent('line',1,event.encode()))
                self.assertIsNone(rec.tracker.anchor)

    def test_session_metadata_records_versions_and_history_status(self):
        with FoundationRecorder(self.root,Settings()) as rec:
            path=rec.store.path
        meta=json.loads((path/'session.json').read_text())
        self.assertEqual(meta['historical_dataset_role'],'EXPLORATORY_HISTORICAL_ONLY')
        self.assertEqual(meta['environment']['application_version'],'0.2.0')
        self.assertTrue(meta['environment']['isolated_venv'])
        self.assertEqual(len(meta['environment']['settings_sha256']),64)

    def test_exception_finalizes_run_and_closes_store(self):
        with self.assertRaisesRegex(RuntimeError,'test failure'):
            with FoundationRecorder(self.root,Settings()) as rec:
                rec.start_run(0,by_id(1))
                raise RuntimeError('test failure')
        self.assertTrue(rec.store.closed)
        completion=json.loads((rec.store.path/'completion.json').read_text())
        self.assertEqual(completion['status'],'failed')
        run=list(rec.store.path.glob('run_*.json'))
        self.assertEqual(len(run),1)
        self.assertIsNone(json.loads(run[0].read_text())['recorded_attempt_pdr'])

    def test_existing_session_cannot_be_overwritten(self):
        with FoundationRecorder(self.root,Settings()) as rec:
            before=(rec.store.path/'session.json').read_bytes()
            with self.assertRaises(StorageError): SessionStore(self.root,rec.store.metadata)
            self.assertEqual((rec.store.path/'session.json').read_bytes(),before)

    def test_raw_paths_and_junctions_are_rejected(self):
        with FoundationRecorder(self.root,Settings()) as rec:
            with self.assertRaises(StorageError): rec.store.write_document('../../Raw/indoor_dataset.csv',{})
            with patch.object(Path,'is_junction',return_value=True),self.assertRaises(StorageError):
                SessionStore(self.root,rec.store.metadata)

    def test_storage_error_propagates_instead_of_silent_logging(self):
        with FoundationRecorder(self.root,Settings()) as rec:
            with patch.object(rec.store,'_append',side_effect=StorageError('disk full')):
                with self.assertRaises(StorageError): rec.log.error('must not disappear')

    def test_json_records_escape_newlines_and_reject_nonfinite(self):
        with FoundationRecorder(self.root,Settings()) as rec:
            rec.log.info('message\nwith newline')
            with self.assertRaises(StorageError): rec.store.event('bad',1,{'value':float('nan')})
        records=[json.loads(line) for line in (rec.store.path/'logs.jsonl').read_text().splitlines()]
        self.assertTrue(any(r['message']=='message\nwith newline' for r in records))

    def test_cli_rejects_live_and_learning_commands(self):
        for command in ['live','LEARN','flash']:
            r=subprocess.run([sys.executable,'-B','-m','Application.main',command],cwd=PROJECT_ROOT,capture_output=True,text=True)
            self.assertEqual(r.returncode,2)

    def test_all_immutable_backups_and_quarantine_match_phase0(self):
        for name in ['source_inventory.json','installed_library_inventory.json']:
            inventory=json.loads((PROJECT_ROOT/'Documentation'/name).read_text())
            for item in inventory:
                with self.subTest(path=item['project_path']):
                    self.assertEqual(hashlib.sha256((PROJECT_ROOT/item['project_path']).read_bytes()).hexdigest(),item['sha256'])
        with (PROJECT_ROOT/'Data/Quarantine/quarantine_review_rows.csv').open() as f:
            import csv
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),20)
        self.assertEqual(len({r['run_id'] for r in rows}),7)
