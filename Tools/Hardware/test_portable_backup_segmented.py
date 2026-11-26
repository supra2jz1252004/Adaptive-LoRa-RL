"""Offline unit checks for portable_backup_segmented.py; NEVER opens COM ports.

Uses a fake ESP flash reader; integration on actual target/vendor esptool is NOT tested.
Run: python -m unittest -v test_portable_backup_segmented.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import importlib.util
import struct
import sys
import types
import unittest

# Avoid importing the user's on-PC rx_flash_guard vendor runtime in offline tests.
sys.modules.setdefault('rx_flash_guard', types.ModuleType('rx_flash_guard'))
spec = importlib.util.spec_from_file_location('portable_backup_segmented', Path(__file__).with_name('portable_backup_segmented.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class FakeESP:
    def __init__(self, data, fail_chunk=None, mode=None, device_hash_mismatch=False):
        self.data=data
        self.fail_chunk=fail_chunk
        self.mode=mode
        self.device_hash_mismatch=device_hash_mismatch
        self.requests=[]

    def read_flash(self, offset, length, progress_fn=None):
        self.requests.append((offset,length))
        if self.fail_chunk == len(self.requests):
            if self.mode=='raise':
                raise RuntimeError('Injected serial failure')
            if self.mode=='extra':
                return self.data[offset:offset+length]+b'x'
            if self.mode=='short':
                return self.data[offset:offset+length-1]
        return self.data[offset:offset+length]

    def flash_md5sum(self, offset, length):
        digest=hashlib.md5(self.data[offset:offset+length]).hexdigest()
        return '0'*32 if self.device_hash_mismatch else digest


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.full=Path(self.temp.name)/'RX_full_flash.bin'
        self.data=(bytes(range(256))*4096)  # 1 MiB, 4 chunks.

    def test_normal_4_chunk_backup_validated_and_published(self):
        fake=FakeESP(self.data)
        requested=[]
        stats=m.save_segmented_flash(fake,len(self.data),self.full,lambda off,n:requested.append((off,n)))
        self.assertEqual(fake.requests,requested)
        self.assertEqual(len(fake.requests),4)
        self.assertEqual(self.full.read_bytes(),self.data)
        self.assertFalse(Path(str(self.full)+'.unverified.part').exists())
        self.assertEqual(stats['chunks_verified'],4)
        self.assertEqual(stats['sha256'],hashlib.sha256(self.data).hexdigest())

    def test_extra_bytes_rejected_and_never_published(self):
        fake=FakeESP(self.data,fail_chunk=3,mode='extra')
        with self.assertRaisesRegex(ValueError,'Incomplete or oversized'):
            m.save_segmented_flash(fake,len(self.data),self.full,lambda off,n:None)
        self.assertFalse(self.full.exists())
        self.assertEqual(len(fake.requests),3)
        self.assertEqual(Path(str(self.full)+'.unverified.part').stat().st_size,2*m.CHUNK_BYTES)

    def test_short_bytes_rejected_and_never_published(self):
        fake=FakeESP(self.data,fail_chunk=1,mode='short')
        with self.assertRaisesRegex(ValueError,'Incomplete or oversized'):
            m.save_segmented_flash(fake,len(self.data),self.full,lambda off,n:None)
        self.assertFalse(self.full.exists())

    def test_transport_failure_not_retried(self):
        fake=FakeESP(self.data,fail_chunk=2,mode='raise')
        with self.assertRaisesRegex(RuntimeError,'Injected serial'):
            m.save_segmented_flash(fake,len(self.data),self.full,lambda off,n:None)
        self.assertEqual(len(fake.requests),2)
        self.assertFalse(self.full.exists())

    def test_independent_md5_mismatch_rejected(self):
        fake=FakeESP(self.data,device_hash_mismatch=True)
        with self.assertRaisesRegex(ValueError,'whole-device flash digest mismatch'):
            m.save_segmented_flash(fake,len(self.data),self.full,lambda off,n:None)
        self.assertFalse(self.full.exists())
        self.assertEqual(Path(str(self.full)+'.unverified.part').stat().st_size,len(self.data))

    def test_existing_backup_cannot_be_overwritten(self):
        self.full.write_bytes(b'existing')
        with self.assertRaises(FileExistsError):
            m.save_segmented_flash(FakeESP(self.data),len(self.data),self.full,lambda off,n:None)
        self.assertEqual(self.full.read_bytes(),b'existing')

    def test_unplanned_read_or_wrong_offset_rejected(self):
        self.assertRaises(PermissionError,m.check_read_payload,b'anything',None,4096)
        payload=struct.pack('<IIII',0, m.CHUNK_BYTES, 4096,64)
        m.check_read_payload(payload,(0,m.CHUNK_BYTES),4096)
        self.assertRaises(PermissionError,m.check_read_payload,payload,(m.CHUNK_BYTES,m.CHUNK_BYTES),4096)

    def test_nonsector_aligned_size_rejected(self):
        with self.assertRaises(ValueError):
            m.save_segmented_flash(FakeESP(b'123'),3,self.full,lambda off,n:None)


if __name__ == '__main__':
    unittest.main(verbosity=2)
