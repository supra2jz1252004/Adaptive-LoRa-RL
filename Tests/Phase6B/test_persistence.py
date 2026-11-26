from dataclasses import asdict,replace
import ast
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch
from Application.Data_Pipeline.core import digest
from Application.Bandits.protocol import ROOT,source_hashes,training_context
from Application.Bandits.thompson import DCTS
from Application.Bandits.persistence import (save_model,load_model,model_document,save_selection_receipt,
    validate_selection_receipt,atomic_versioned,json_bytes)
from Application.Bandits.publication import save_build,checked_tests
from Application.Bandits.demo import load_build
from Application.Bandits.guards import offline_guard
from Tests.Phase6B.test_core import observation

class PersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        learner=DCTS();learner.update(0,27,observation(.7,27),split='TRAIN')
        cls.model=learner.freeze(1,10);cls.rng=learner.rng.getstate()
    def test_model_roundtrip_exactness(self):
        with tempfile.TemporaryDirectory() as d:
            saved=save_model(d,self.model,{'fixture':True},self.rng,random.Random(107100).getstate())
            model,doc=load_model(Path(d)/saved['path'],expected_context={'fixture':True})
            self.assertEqual(model,self.model);self.assertEqual(doc['model_id'],saved['model_id'])
    def test_full_training_provenance_roundtrip_with_session_schedules(self):
        context=training_context()
        self.assertEqual(context,json.loads(json.dumps(context)))
        with tempfile.TemporaryDirectory() as d:
            saved=save_model(d,self.model,context,self.rng,self.rng)
            model,doc=load_model(Path(d)/saved['path'],expected_context=context)
            self.assertEqual(model,self.model);self.assertEqual(doc['payload']['context'],context)
    def test_identical_model_reproduces_same_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_model(d,self.model,{},self.rng,self.rng);raw=(Path(d)/a['path']).read_bytes()
            b=save_model(d,self.model,{},self.rng,self.rng)
            self.assertEqual(a,b);self.assertEqual(raw,(Path(d)/b['path']).read_bytes())
    def test_new_checkpoint_has_distinct_identity(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_model(d,self.model,{});b=save_model(d,replace(self.model,epoch=2),{})
            self.assertNotEqual(a['model_id'],b['model_id']);self.assertTrue((Path(d)/a['path']).exists())
    def test_atomic_write_refuses_different_existing_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/'snapshot.json';atomic_versioned(p,b'original')
            with self.assertRaises(ValueError): atomic_versioned(p,b'changed')
            self.assertEqual(p.read_bytes(),b'original')
    def test_atomic_owned_temporary_file_cleaned(self):
        with tempfile.TemporaryDirectory() as d:
            save_model(d,self.model,{});self.assertFalse(list(Path(d).rglob('*.tmp')))
    def test_tampered_model_hash_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{});p=Path(d)/row['path'];doc=json.loads(p.read_text())
            doc['payload']['model']['successes'][0][0]=99;p.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError): load_model(p)
    def mutate_rehash(self,mutation):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{});p=Path(d)/row['path'];doc=json.loads(p.read_text());mutation(doc['payload'])
            doc['payload_sha256']=digest(doc['payload']);doc['model_id']=digest(doc['payload'])[:24];p.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError): load_model(p)
    def test_rehashed_schema_version_rejected(self):
        self.mutate_rehash(lambda p:p.update(bandit_schema='BAD'))
    def test_rehashed_context_bins_rejected(self):
        self.mutate_rehash(lambda p:p['context_definition'].update(pdr_bins=['changed']))
    def test_rehashed_action_mask_rejected(self):
        self.mutate_rehash(lambda p:p['action_mask'].update(ids=list(range(1,25))))
    def test_rehashed_prior_rejected(self):
        self.mutate_rehash(lambda p:p.update(prior=[2.,2.]))
    def test_rehashed_evidence_threshold_rejected(self):
        self.mutate_rehash(lambda p:p['model'].update(min_evidence=0))
    def test_rehashed_negative_evidence_rejected(self):
        self.mutate_rehash(lambda p:p['model']['successes'][0].__setitem__(0,-1))
    def test_rehashed_cost_model_rejected(self):
        self.mutate_rehash(lambda p:p['model']['costs'].__setitem__(0,.99))
    def test_rehashed_historical_training_rejected(self):
        self.mutate_rehash(lambda p:p.update(historical_training=True))
    def test_mismatched_source_context_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            row=save_model(d,self.model,{'source':'a'})
            with self.assertRaises(ValueError): load_model(Path(d)/row['path'],expected_context={'source':'b'})
    def test_rng_and_provenance_stored(self):
        p=model_document(self.model,{},self.rng,self.rng)['payload']
        self.assertEqual(p['thompson_rng_state'],self.rng);self.assertEqual(p['order_rng_state'],self.rng)
        self.assertEqual(p['approval'],'NOT PRODUCTION APPROVED');self.assertEqual(p['provenance'],'SIMULATED')
        for field in ('phase6_build_id','primary_q_model_id','phase5_build_id','phase4_build_id','phase3_phy_build_id','dataset_sha256'):
            self.assertIn(field,p)
    def test_selection_cannot_be_test_driven(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): save_selection_receipt(d,dict(selection_split='TEST',test_evaluated=True))
    def test_incomplete_receipt_cannot_unlock_test(self):
        with tempfile.TemporaryDirectory() as d:
            p=save_selection_receipt(d,dict(selection_split='VALIDATION',test_evaluated=False,context=training_context(),selected_models=[],checkpoints=[],representatives=[]))
            with self.assertRaises(ValueError): validate_selection_receipt(p)
    def test_stale_receipt_source_context_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=save_selection_receipt(d,dict(selection_split='VALIDATION',test_evaluated=False,context={}))
            with self.assertRaises(ValueError): validate_selection_receipt(p)
    def test_build_republication_verifies_identical_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_build(d,{'a.json':b'{}'},{'fixture':True});b=save_build(d,{'a.json':b'{}'},{'fixture':True})
            self.assertEqual(a['build_id'],b['build_id']);self.assertEqual(b['status'],'VERIFIED_EXISTING')
    def test_partial_or_tampered_build_refused(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_build(d,{'a.json':b'{}'},{'fixture':True});(Path(a['path'])/'a.json').write_bytes(b'bad')
            with self.assertRaises(ValueError): save_build(d,{'a.json':b'{}'},{'fixture':True})
    def test_build_rejects_traversal(self):
        for name in ('../outside.json','sub/x.json','sub\\x.json','manifest.json'):
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(ValueError): save_build(d,{name:b'{}'},{})
    def test_demo_checks_artifact_hashes(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_build(d,{'a.json':b'{}'},{'fixture':True});p,m=load_build(d);self.assertEqual(p.name,a['build_id'])
            (p/'a.json').write_bytes(b'changed')
            with self.assertRaises(ValueError): load_build(d)
    def test_demo_checks_pointer_hash(self):
        with tempfile.TemporaryDirectory() as d:
            a=save_build(d,{'a.json':b'{}'},{'fixture':True});p=Path(d)/'Results/Phase6B/ACTIVE.json'
            doc=json.loads(p.read_text());doc['manifest_sha256']='bad';p.write_bytes(json_bytes(doc))
            with self.assertRaises(ValueError): load_build(d)
    def test_demo_rejects_build_path_traversal(self):
        with self.assertRaises(ValueError): load_build(ROOT,'../escape')
    def test_failed_tests_cannot_publish(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.json';p.write_text(json.dumps(dict(success=False)))
            with self.assertRaises(ValueError): checked_tests(p,ROOT)
    def test_stale_test_sources_cannot_publish(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.json';p.write_text(json.dumps(dict(success=True,source_sha256={})))
            with self.assertRaises(ValueError): checked_tests(p,ROOT)
    def test_hardware_attempt_report_cannot_publish(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.json';p.write_text(json.dumps(dict(success=True,source_sha256=source_hashes(),blocked_hardware_attempts=['attempt'])))
            with self.assertRaises(ValueError): checked_tests(p,ROOT)
    def test_serial_functions_are_guarded_without_calling_them(self):
        import serial
        import serial.tools.list_ports
        before=serial.Serial.open
        with offline_guard() as attempts:
            self.assertIsNot(serial.Serial.open,before);self.assertEqual(attempts,[])
            self.assertEqual(serial.tools.list_ports.comports.__name__,'reject');self.assertEqual(serial.tools.list_ports.grep.__name__,'reject')
    def test_offline_entrypoints_guarded_and_no_transport_imports(self):
        for p in (ROOT/'Application/Bandits').glob('*.py'):
            source=p.read_text();tree=ast.parse(source)
            imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
            self.assertFalse(any('Communication' in s or 'esptool' in s or 'transport' in s.lower() for s in imports),p.name)
            if p.name in ('training.py','publication.py','demo.py'): self.assertIn('with offline_guard()',source)
    def test_historical_counterfactual_and_censored_reward_unchanged(self):
        from Application.Replay.archive import Phase2Archive
        from Application.Replay.environment import ObservedReplay
        archive=Phase2Archive(ROOT);env=ObservedReplay(archive,archive.windows()[0]['source_run_id'])
        result=env.step_observed(63);self.assertEqual(result['status'],'UNSUPPORTED_COUNTERFACTUAL');self.assertIsNone(result['reward'])
        self.assertIsNone(env.step_observed()['reward']['value'])

if __name__=='__main__': unittest.main()
