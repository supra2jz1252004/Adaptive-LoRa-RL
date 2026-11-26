from dataclasses import replace
import inspect
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from Application.Data_Pipeline.core import digest
from Application.Learning.protocol import ROOT,source_hashes
from Application.Learning.q_learning import QLearner,modeled_costs
from Application.Learning.q_persistence import save_model,load_model,model_document,atomic_versioned,json_bytes,save_selection_receipt,validate_selection_receipt
from Application.Learning.publication import save_build,checked_tests
from Application.Learning.demo import load_build
from Application.Learning.guards import offline_guard

class PersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.model=QLearner(costs=modeled_costs()).freeze(0,10)
    def test_model_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            saved=save_model(d,self.model,{'fixture':True});model,doc=load_model(Path(d)/saved['path'],expected_context={'fixture':True})
            self.assertEqual(model,self.model);self.assertEqual(doc['model_id'],saved['model_id'])
    def test_atomic_existing_bytes_verified(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/'model.json';self.assertEqual(atomic_versioned(p,b'123'),'CREATED')
            self.assertEqual(atomic_versioned(p,b'123'),'VERIFIED_EXISTING')
            with self.assertRaises(ValueError):atomic_versioned(p,b'changed')
            self.assertEqual(p.read_bytes(),b'123')
    def test_model_hash_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{});p=Path(d)/row['path'];doc=json.loads(p.read_text());doc['payload']['model']['q'][0][0]=1;p.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError):load_model(p)
    def test_rehashed_wrong_state_schema_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{});p=Path(d)/row['path'];doc=json.loads(p.read_text());doc['payload']['state_definition']['pdr_bins'][1]='[0.5,0.8)'
            doc['payload_sha256']=digest(doc['payload']);doc['model_id']=digest(doc['payload'])[:24];p.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError):load_model(p)
    def test_rehashed_wrong_action_mask_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{});p=Path(d)/row['path'];doc=json.loads(p.read_text());doc['payload']['action_mask']['ids'][0]=4
            doc['payload_sha256']=digest(doc['payload']);doc['model_id']=digest(doc['payload'])[:24];p.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError):load_model(p)
    def test_model_wrong_context_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{'hash':'a'})
            with self.assertRaises(ValueError):load_model(Path(d)/row['path'],expected_context={'hash':'b'})
    def test_different_model_has_new_id(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_model(d,self.model,{});b=save_model(d,replace(self.model,epoch=1),{})
            self.assertNotEqual(a['model_id'],b['model_id']);self.assertTrue((Path(d)/a['path']).exists())
    def test_metadata_includes_evidence_and_versions(self):
        p=model_document(self.model,{})['payload']
        for name in ['q_schema','q_state_version','reward_version','simulator_version','action_catalog_version','phase5_build_id','phase4_build_id','phase3_phy_build_id','dataset_sha256']:
            self.assertIn(name,p)
        self.assertEqual(p['approval'],'NOT PRODUCTION APPROVED');self.assertFalse(p['historical_training'])
    def test_rng_state_recorded(self):
        q=QLearner(costs=self.model.costs);p=model_document(q.freeze(0,10),{},q.rng.getstate(),q.rng.getstate())['payload']
        self.assertIsNotNone(p['learner_rng_state']);self.assertIsNotNone(p['order_rng_state'])
    def test_no_owned_temp_file_left_after_success(self):
        with tempfile.TemporaryDirectory() as d:
            save_model(d,self.model,{});self.assertFalse(list(Path(d).rglob('*.tmp')))
    def test_selection_cannot_use_test(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):save_selection_receipt(d,dict(selection_split='TEST',test_evaluated=True))
    def test_incomplete_selection_cannot_unlock_test(self):
        payload=dict(selection_split='VALIDATION',test_evaluated=False,context={'source_sha256':source_hashes(ROOT),
             'configuration_sha256':digest((ROOT/'Configuration/phase6.json').read_bytes())},selected_models=[],representatives=[])
        with tempfile.TemporaryDirectory() as d:
            p=save_selection_receipt(d,payload)
            with self.assertRaises(ValueError):validate_selection_receipt(p,ROOT)
    def test_immutable_build_reproduces_and_tamper_fails(self):
        with tempfile.TemporaryDirectory() as d:
            first=save_build(d,{'a.json':b'{}'},{'fixture':True});second=save_build(d,{'a.json':b'{}'},{'fixture':True})
            self.assertEqual(first['build_id'],second['build_id']);self.assertEqual(second['status'],'VERIFIED_EXISTING')
            (Path(first['path'])/'a.json').write_bytes(b'changed')
            with self.assertRaises(ValueError):save_build(d,{'a.json':b'{}'},{'fixture':True})
    def test_build_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):save_build(d,{'../a':b'x'},{} )
    def test_demo_loader_verifies_build(self):
        with tempfile.TemporaryDirectory() as d:
            saved=save_build(d,{'fixture.json':b'{}'},{'test':True})
            path,_=load_build(d);self.assertEqual(path.name,saved['build_id'])
            (path/'fixture.json').write_bytes(b'bad')
            with self.assertRaises(ValueError):load_build(d)
    def test_demo_build_id_path_rejected(self):
        with self.assertRaises(ValueError):load_build(ROOT,'../bad')
    def test_failed_tests_cannot_publish(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'tests.json';path.write_text(json.dumps({'success':False}))
            with self.assertRaises(ValueError):checked_tests(path,ROOT)
    def test_stale_test_sources_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'tests.json';path.write_text(json.dumps({'success':True,'source_sha256':{}}))
            with self.assertRaises(ValueError):checked_tests(path,ROOT)
    def test_real_serial_apis_are_replaced_without_calling_them(self):
        import serial
        import serial.tools.list_ports
        before=serial.Serial.open
        with offline_guard() as attempts:
            self.assertIsNot(serial.Serial.open,before);self.assertEqual(attempts,[])
            self.assertEqual(serial.tools.list_ports.comports.__name__,'reject')
            self.assertEqual(serial.tools.list_ports.grep.__name__,'reject')
    def test_entrypoints_no_hardware_or_bandit_imports(self):
        import ast
        for p in (ROOT/'Application/Learning').glob('*.py'):
            tree=ast.parse(p.read_text(encoding='utf-8'))
            imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
            self.assertFalse(any('Communication' in s or 'esptool' in s for s in imports),p.name)
    def test_historical_counterfactual_and_reward_stay_unsupported(self):
        from Application.Replay.archive import Phase2Archive
        from Application.Replay.environment import ObservedReplay
        archive=Phase2Archive(ROOT);env=ObservedReplay(archive,archive.windows()[0]['source_run_id'])
        result=env.step_observed(63)
        self.assertEqual(result['status'],'UNSUPPORTED_COUNTERFACTUAL');self.assertIsNone(result['reward']);self.assertIsNone(result['outcome'])
        self.assertIsNone(env.step_observed()['reward']['value'])

if __name__=='__main__':unittest.main()
