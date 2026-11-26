"""Offline-only checks for guarded TX FULL72 install. No serial access/flash operations."""
import hashlib
import struct
import unittest
import zlib
from unittest.mock import patch
import portable_full72_tx_install as mod

class OfflineTests(unittest.TestCase):
    def test_read_range_exact(self):
        p=struct.pack('<IIII',0,262144,4096,64)
        mod.verify_read_range(p,(0,262144),4096)
    def test_read_wrong_offset_fails(self):
        with self.assertRaises(ValueError):
            mod.verify_read_range(struct.pack('<IIII',262144,262144,4096,64),(0,262144),4096)
    def test_read_without_plan_fails(self):
        with self.assertRaises(ValueError):
            mod.verify_read_range(b'',None,4096)
    def test_write_begin_exact(self):
        mod.verify_write_begin(struct.pack('<IIIII',294912,18,16384,0x10000,0),294912,16384,0x10000)
    def test_write_begin_wrong_offset_fails(self):
        with self.assertRaises(ValueError):
            mod.verify_write_begin(struct.pack('<IIIII',294912,18,16384,0x0,0),294912,16384,0x10000)
    def test_write_begin_oversize_fails(self):
        with self.assertRaises(ValueError):
            mod.verify_write_begin(struct.pack('<IIIII',0x140000,80,16384,0x10000,0),294912,16384,0x10000)
    def test_write_block_exact(self):
        payload=struct.pack('<IIII',8,0,0,0)+b'ABCDEFGH'
        mod.verify_write_block(payload,b'ABCDEFGH',8,0)
    def test_write_block_tampered_fails(self):
        payload=struct.pack('<IIII',8,0,0,0)+b'ABCDEFGI'
        with self.assertRaises(ValueError):
            mod.verify_write_block(payload,b'ABCDEFGH',8,0)
    def test_write_block_wrong_sequence_fails(self):
        payload=struct.pack('<IIII',8,1,0,0)+b'ABCDEFGH'
        with self.assertRaises(ValueError):
            mod.verify_write_block(payload,b'ABCDEFGH',8,0)
    def test_status_correct(self):
        body=b'P2,5,abc123,STATUS,PORTABLE_V2_FULL72,TX,0,1'
        l=body+b','+f'{zlib.crc32(body):08x}'.encode()
        self.assertEqual(mod.valid_status(l)['boot'],'abc123')
    def test_status_bad_crc_fails(self):
        with self.assertRaises(ValueError):
            mod.valid_status(b'P2,5,abc123,STATUS,PORTABLE_V2_FULL72,TX,0,1,00000000')
    def test_status_wrong_role_fails(self):
        body=b'P2,5,abc123,STATUS,PORTABLE_V2_FULL72,RX,0,1'
        l=body+b','+f'{zlib.crc32(body):08x}'.encode()
        with self.assertRaises(ValueError):
            mod.valid_status(l)
    def test_preview_no_hardware_on_missing_files(self):
        with patch.object(mod,'local_preflight',side_effect=ValueError('missing')):
            self.assertEqual(mod.main(),1)


class SimulatedLocalPreflightTests(unittest.TestCase):
    """Synthetic files only: prove TX gating and alignment without opening serial."""
    def test_tx_candidate_and_rx_installed_receipt_gates(self):
        import json
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        import sys

        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            folder=root/'backups'
            tx_dir=folder/'TX';tx_dir.mkdir(parents=True)
            rx_dir=folder/'RX';rx_dir.mkdir()
            installs=root/'installs'/'RX_20261020T105207Z'
            installs.mkdir(parents=True)
            original=b'\xA5'*mod.FLASH_BYTES
            rxdata=b'\xC7'*mod.FLASH_BYTES
            candidate=b'\xE9'+b'\x42'*(289216-1)
            tx_hash=hashlib.sha256(original).hexdigest()
            rx_hash=hashlib.sha256(rxdata).hexdigest()
            app_hash=hashlib.sha256(candidate).hexdigest()
            (tx_dir/'TX_full_flash.bin').write_bytes(original)
            (rx_dir/'RX_full_flash.bin').write_bytes(rxdata)
            app=root/'TX_candidate.bin';app.write_bytes(candidate)
            tx_receipt={'success':True,'backup_verified':True,'serial_closed':True,
                        'sha256':tx_hash,'bytes':mod.FLASH_BYTES,
                        'md5':hashlib.md5(original).hexdigest(),
                        'device_md5':hashlib.md5(original).hexdigest(),
                        'mac':mod.EXPECTED_MAC,'port':mod.PORT}
            tx_receipt_file=tx_dir/'receipt.json'
            tx_receipt_file.write_text(json.dumps(tx_receipt))
            rx_receipt={'success':True,'backup_verified':True,'serial_closed':True,
                        'sha256':rx_hash}
            (rx_dir/'receipt.json').write_text(json.dumps(rx_receipt))
            rx_install={'success':True,'flash_verified':True,'status_verified':True,
                        'serial_closed':True,'role':'RX','port':'COM8',
                        'profile':'PORTABLE_V2_FULL72',
                        'candidate_sha256':'fdf7381080b7b5c13b6ad2b5ef2e8ae6d45c31eb5c21a2096332928ef1b4bae1',
                        'whole_flash_sha256':'9c3faf1b5d15e3db9fad1d82879dd6272420d04e243fa7712deadd72c74af80c',
                        'readback_bytes':mod.FLASH_BYTES,
                        'statuses_after':[{'raw':'P2,1,xyz,STATUS,PORTABLE_V2_FULL72,RX,0,1,0123'}]}
            rx_install_file=installs/'receipt.json'
            rx_install_file.write_text(json.dumps(rx_install))
            tx_preflight={'success':True,'serial_closed':True,'statuses':[
                          {'role':'TX','profile':'PORTABLE_V2','armed':False,'config':1}],
                          'metadata':{'port':'COM3'}}
            (folder/'COM3_identity.json').write_text(json.dumps(tx_preflight))
            (folder/'confirmed_roles.json').write_text(json.dumps({'RX':'COM8','TX':'COM3'}))
            overrides={'ROOT':root,'BACKUP_FOLDER':folder,'INSTALL_ROOT':root/'installs',
                       'APP':app,'FLASH_BACKUP':tx_dir/'TX_full_flash.bin',
                       'RECEIPT':tx_receipt_file,'PREFLIGHT':folder/'COM3_identity.json',
                       'RX_RECEIPT':rx_dir/'receipt.json','RX_BACKUP':rx_dir/'RX_full_flash.bin',
                       'TX_SHA':tx_hash,'RX_SHA':rx_hash,'APP_SHA':app_hash}
            from unittest.mock import patch
            with patch.multiple(mod,**overrides),patch.object(mod.Path,'cwd',return_value=root),\
                 patch.dict(sys.modules,{'verify_full72_preflash':SimpleNamespace(check_board=lambda role: True)}):
                result=mod.local_preflight()
                self.assertEqual(len(result['planned']),294912)
                self.assertEqual(result['planned'][:len(candidate)],candidate)
                self.assertEqual(result['planned'][len(candidate):],b'\xff'*(294912-len(candidate)))
                self.assertEqual(result['expected'][:mod.APP_OFFSET],original[:mod.APP_OFFSET])
                self.assertEqual(result['expected'][mod.APP_OFFSET+294912:],original[mod.APP_OFFSET+294912:])
                self.assertEqual(result['candidate'],candidate)
                # Reject a fake or swapped board on the *offline* receipt.
                tx_receipt['mac']='8c:94:df:58:e7:f4'
                tx_receipt_file.write_text(json.dumps(tx_receipt))
                with self.assertRaisesRegex(ValueError,'MAC/port'):
                    mod.local_preflight()
                tx_receipt['mac']=mod.EXPECTED_MAC
                tx_receipt_file.write_text(json.dumps(tx_receipt))
                # Reject RX if installed receipt lacks its verified readback.
                rx_install['flash_verified']=False
                rx_install_file.write_text(json.dumps(rx_install))
                with self.assertRaisesRegex(ValueError,'RX FULL72 result'):
                    mod.local_preflight()


if __name__=='__main__': unittest.main(verbosity=2)
