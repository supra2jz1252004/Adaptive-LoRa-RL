import csv
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from Application.PHY.report import run, inputs, BALANCED_CONTRAST_IDS
from Application.Configuration_Control.catalog import PROVISIONAL_CORE_IDS
from Application.PHY.cost import transmit_energy
from Tests.PHY import test_phy_models

ROOT=Path(__file__).resolve().parents[2]

class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        for rel in inputs(ROOT):
            target=self.root/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/rel,target)
    def rows(self,path):return list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8'))))
    def test_complete_catalog_payloads_modes_and_separate_energy_scenarios(self):
        dest,_,_=run(self.root);a=self.rows(dest/'airtime.csv');e=self.rows(dest/'energy_scenarios.csv')
        self.assertEqual(len(a),864);self.assertEqual(len(e),1296)
        self.assertEqual({int(r['config_id']) for r in a},set(range(1,73)))
        self.assertTrue(all(len(r['payload_ascii'].encode('ascii'))==int(r['payload_bytes']) for r in a))
        self.assertTrue(all(r['measured_energy_j']=='' for r in e))
    def test_repeat_is_byte_identical_and_reuses_only_verified_artifacts(self):
        before=inputs(self.root);dest,first,reused=run(self.root);self.assertFalse(reused)
        _,second,reused=run(self.root);self.assertTrue(reused);self.assertEqual(first,second);self.assertEqual(inputs(self.root),before)
    def test_corrupt_publication_is_refused_without_repair_or_overwrite(self):
        dest,_,_=run(self.root);file=dest/'airtime.csv';file.write_bytes(b'corrupt')
        with self.assertRaises(ValueError):run(self.root)
        self.assertEqual(file.read_bytes(),b'corrupt')
    def test_new_input_creates_new_build_preserving_previous(self):
        dest,_,_=run(self.root);old=(dest/'manifest.json').read_bytes()
        file=self.root/'Firmware/Phase3_Validation/PhyProbe/PhyProbe.ino';file.write_bytes(file.read_bytes()+b'\n// test-only change\n')
        newer,_,reused=run(self.root);self.assertNotEqual(dest,newer);self.assertFalse(reused);self.assertEqual((dest/'manifest.json').read_bytes(),old)
        code=self.root/'Application/PHY/cost.py';code.write_bytes(code.read_bytes()+b'\n# different code\n')
        with self.assertRaises(ValueError):run(self.root)
    def test_legacy_ldro_counterfactual_does_not_hide_source_defect(self):
        dest,_,_=run(self.root);rows=self.rows(dest/'ldro_audit.csv')
        self.assertEqual([int(r['config_id']) for r in rows if r['source_defect']=='True'],list(range(49,55))+list(range(67,73)))
        self.assertTrue(all(r['physical_readback']=='NOT_PERFORMED' for r in rows))
    def test_action_proposals_do_not_promote_historical_reliability(self):
        dest,_,_=run(self.root);rows=self.rows(dest/'action_comparison.csv')
        self.assertEqual(sum(int(r['historical_rows']) for r in rows),1752)
        self.assertEqual([int(r['config_id']) for r in rows if int(r['historical_rows'])],list(range(1,6)))
        self.assertTrue(all(r['reliability_rank']=='UNKNOWN' and r['selection']=='NOT_FINAL' for r in rows))
        self.assertEqual(len(set(PROVISIONAL_CORE_IDS+BALANCED_CONTRAST_IDS)),24)
    def test_control_estimates_keep_elapsed_time_unknown(self):
        dest,_,_=run(self.root);summaries=json.loads((dest/'control_summary.json').read_text())
        self.assertTrue(all(r['success_packet_copies']==9 and r['elapsed_handshake_ms'] is None for r in summaries))
    def test_no_fabricated_hardware_outputs(self):
        dest,manifest,_=run(self.root)
        self.assertFalse(manifest['hardware_io_performed'])
        self.assertFalse(json.loads((dest/'summary.json').read_text())['physical_validation'])
        self.assertNotIn('physical_serial_capture',manifest['artifact_sha256'])

class ContractBoundaryTests(unittest.TestCase):
    def test_reject_energy_from_string_or_boolean_duration(self):
        for value in ('1',True):
            with self.subTest(value=value),self.assertRaises(ValueError):transmit_energy(value)
    def test_mixed_domains_cannot_share_boot(self):
        from Application.PHY.tx_evidence import inspect_records
        make=test_phy_models.TxContractTests.record
        first=make(self);second=make(self,attempt_id=2,record_sequence=2,evidence_domain='LIVE_EXPLORATORY')
        with self.assertRaises(ValueError):inspect_records([first,second])
    def test_storage_gap_does_not_invent_missing_records(self):
        from Application.PHY.tx_evidence import inspect_records
        rows=inspect_records([test_phy_models.TxContractTests.record(self,gap_before=True,attempt_id=100,record_sequence=200)])
        self.assertEqual(len(rows),1);self.assertTrue(rows[0]['gap_before']);self.assertFalse(rows[0]['phase2_admission'])
    def test_probe_has_only_async_explicit_transmission_path(self):
        import re
        source=(ROOT/'Firmware/Phase3_Validation/PhyProbe/PhyProbe.ino').read_text()
        self.assertEqual(re.findall(r'LoRa\.endPacket\((.*?)\)',source),['true'])
        self.assertIn('Role role=OFF;',source);self.assertIn('!armed || busy || batch',source)
        self.assertIn('TX_TIMEOUT_MS=10000',source)
        self.assertNotIn('sendControlMessage',source)
        # This source guard is not an ESP32 compile or proof of runtime behavior.
