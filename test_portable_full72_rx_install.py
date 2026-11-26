"""Offline-only checks for guarded RX FULL72 install. No serial access/flash operations."""
import hashlib
import struct
import unittest
import zlib
from unittest.mock import patch
import portable_full72_rx_install as mod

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
        body=b'P2,5,abc123,STATUS,PORTABLE_V2_FULL72,RX,0,1'
        l=body+b','+f'{zlib.crc32(body):08x}'.encode()
        self.assertEqual(mod.valid_status(l)['boot'],'abc123')
    def test_status_bad_crc_fails(self):
        with self.assertRaises(ValueError):
            mod.valid_status(b'P2,5,abc123,STATUS,PORTABLE_V2_FULL72,RX,0,1,00000000')
    def test_status_wrong_role_fails(self):
        body=b'P2,5,abc123,STATUS,PORTABLE_V2_FULL72,TX,0,1'
        l=body+b','+f'{zlib.crc32(body):08x}'.encode()
        with self.assertRaises(ValueError):
            mod.valid_status(l)
    def test_preview_no_hardware_on_missing_files(self):
        with patch.object(mod,'local_preflight',side_effect=ValueError('missing')):
            self.assertEqual(mod.main(),1)

if __name__=='__main__': unittest.main(verbosity=2)
