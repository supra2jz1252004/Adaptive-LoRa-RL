import json
from pathlib import Path
import tempfile
import unittest
from Application.Environment.publication import save_immutable, prior_integrity, test_summary

ROOT=Path(__file__).resolve().parents[2]


class PublicationTests(unittest.TestCase):
    def test_same_bytes_reuse_same_build(self):
        with tempfile.TemporaryDirectory() as directory:
            first=save_immutable(directory,{'data.json':b'{}'}, {'seed':42})
            second=save_immutable(directory,{'data.json':b'{}'}, {'seed':42})
            self.assertEqual(first[0],second[0]);self.assertEqual(second[2],'VERIFIED_EXISTING')

    def test_seed_change_creates_separate_build(self):
        with tempfile.TemporaryDirectory() as directory:
            a=save_immutable(directory,{'data.json':b'{}'}, {'seed':42})
            b=save_immutable(directory,{'data.json':b'{}'}, {'seed':43})
            self.assertNotEqual(a[0],b[0]);self.assertTrue(a[1].is_dir())

    def test_existing_tamper_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            _,dest,_=save_immutable(directory,{'data.json':b'{}'}, {})
            (dest/'data.json').write_bytes(b'TAMPER')
            with self.assertRaises(ValueError):save_immutable(directory,{'data.json':b'{}'}, {})
            self.assertEqual((dest/'data.json').read_bytes(),b'TAMPER')

    def test_unexpected_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            _,dest,_=save_immutable(directory,{'data.json':b'{}'}, {})
            (dest/'extra').write_text('extra')
            with self.assertRaises(ValueError):save_immutable(directory,{'data.json':b'{}'}, {})

    def test_path_escape_and_manifest_override_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ('../escape','sub/file','sub\\file','manifest.json'):
                with self.assertRaises(ValueError):save_immutable(directory,{name:b'bad'}, {})
            self.assertFalse((Path(directory)/'Results').exists())

    def test_prior_evidence_unchanged(self):
        result=prior_integrity(ROOT)
        self.assertEqual(result['status'],'PASS');self.assertEqual(result['protected_files_verified'],914)

    def test_failed_test_report_rejected(self):
        with self.assertRaises(ValueError):test_summary({'success':False},ROOT)

    def test_stale_test_report_rejected(self):
        with self.assertRaises(ValueError):test_summary({'success':True,'source_sha256':{}},ROOT)

    def test_manifest_records_artifact_hash(self):
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as directory:
            _,dest,_=save_immutable(directory,{'data.json':b'{}'}, {'seed':42})
            manifest=json.loads((dest/'manifest.json').read_text(encoding='utf-8'))
            self.assertEqual(manifest['artifact_sha256']['data.json'],sha256(b'{}').hexdigest())
