import hashlib,json,tempfile,time,unittest,subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from Tools.Hardware import rx_flash_guard as g

class FakeDevice:
    mac=[1,2,3,4,5,6]
    def __init__(self,data):self.data=data;self.writes=[]
    def read(self):return self.data
    def md5(self):return hashlib.md5(self.data).hexdigest()
    def write(self,segments):
        self.writes.append(segments)
        if len(segments)==1 and segments[0][0]==0:self.data=segments[0][1]
        else:self.data=g.expected_image(self.data,GuardTests.table,segments)

class GuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.plan,cls.table,cls.segments=g.package()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        image=bytearray(b'\x53'*g.SIZE);image[0x8000:0x8000+len(self.table)]=self.table
        self.before=bytes(image)
    def tearDown(self):self.temp.cleanup()
    def grant(self,stage='backup',**changes):
        d=dict(schema='rx-flash-approval-1',approval_id='testonly123',stage=stage,port='COM12',baud=115200,
               expires_utc=time.time()+1200,max_seconds=g.LIMITS[stage],operator_approved=True,physical_checks_confirmed=True,
               reset_to_bootloader=stage=='backup',plan_sha256=g.sha(g.PLAN.read_bytes()),backup_receipt_sha256=None)
        d.update(changes);p=self.folder/'grant.json';p.write_text(json.dumps(d));return p
    def backup(self):
        out=self.folder/'A';out.mkdir();d=FakeDevice(self.before)
        r=g.perform('backup',out,d,self.table,self.segments);r['serial_closed']=True;g.record(out/'receipt.json',r)
        return out/'receipt.json',d
    def test_preview_no_device(self):
        with patch.object(g,'Device',side_effect=AssertionError('Device created')):
            with patch('builtins.print'):self.assertEqual(g.main(['backup']),0)
    def test_execute_requires_authority_before_device(self):
        with patch.object(g,'Device',side_effect=AssertionError('Device created')):
            with self.assertRaises(PermissionError):g.main(['backup','--execute'])
    def test_partition_integrity(self):
        bad=bytearray(self.table);bad[20]^=1
        with self.assertRaises(ValueError):g.partition_table(bad)
    def test_layout_names_and_bounds(self):
        parts={p['name']:p for p in g.partition_table(self.table)}
        self.assertEqual((parts['nvs']['offset'],parts['nvs']['size']),(0x9000,0x5000))
        self.assertEqual(parts['app0']['offset'],0x10000)
        self.assertLessEqual(self.plan['segments'][2]['erase_end'],parts['app0']['offset']+parts['app0']['size'])
    def test_expected_preserves_every_non_erased_byte(self):
        after=g.expected_image(self.before,self.table,self.segments)
        allowed=bytearray(g.SIZE)
        for start,data in self.segments:
            end=start+((len(data)+4095)//4096)*4096;allowed[start:end]=b'\x01'*(end-start)
            self.assertEqual(after[start:start+len(data)],data)
        self.assertTrue(all(a==b or allowed[i] for i,(a,b) in enumerate(zip(self.before,after))))
        self.assertEqual(after[0x8000:0xE000],self.before[0x8000:0xE000])
    def test_layout_mismatch_refuses_install(self):
        changed=bytearray(self.before);changed[0x8000]^=1
        with self.assertRaises(ValueError):g.expected_image(changed,self.table,self.segments)
    def test_backup_never_writes(self):
        receipt,d=self.backup();self.assertFalse(d.writes);self.assertTrue(json.loads(receipt.read_text())['backup_verified'])
    def test_backup_digest_failure_not_verified(self):
        d=FakeDevice(self.before);d.md5=lambda:'0'*32
        with self.assertRaises(ValueError):g.perform('backup',self.folder,d,self.table,self.segments)
        self.assertTrue((self.folder/'full_flash.bin').exists());self.assertFalse(d.writes)
    def test_backup_short_stops(self):
        with self.assertRaises(ValueError):g.perform('backup',self.folder,FakeDevice(b'short'),self.table,self.segments)
    def test_different_board_no_write(self):
        receipt,d=self.backup();d.mac=[8]*6
        with self.assertRaises(ValueError):g.perform('install',self.folder,d,self.table,self.segments,receipt)
        self.assertFalse(d.writes)
    def test_changed_flash_no_write(self):
        receipt,d=self.backup();d.data=b'changed'
        with self.assertRaises(ValueError):g.perform('install',self.folder,d,self.table,self.segments,receipt)
        self.assertFalse(d.writes)
    def test_unrestorable_backup_blocks_install(self):
        receipt,d=self.backup();r=json.loads(receipt.read_text());r['rollback_compression_supported']=False;receipt.write_text(json.dumps(r))
        with self.assertRaises(ValueError):g.perform('install',self.folder,d,self.table,self.segments,receipt)
        self.assertFalse(d.writes)
    def test_install_full_readback_and_nvs(self):
        receipt,d=self.backup();r=g.perform('install',self.folder,d,self.table,self.segments,receipt)
        self.assertTrue(r['nvs_preserved'] and r['partition_table_preserved']);self.assertEqual(len(d.writes),1)
    def test_install_corruption_no_second_write(self):
        receipt,d=self.backup();write=d.write
        def bad(parts):write(parts);d.data=b'broken'
        d.write=bad
        with self.assertRaises(ValueError):g.perform('install',self.folder,d,self.table,self.segments,receipt)
        self.assertEqual(len(d.writes),1)
    def test_restore_exact_backup(self):
        receipt,d=self.backup();d.data=b'corrupt';r=g.perform('restore',self.folder,d,self.table,self.segments,receipt)
        self.assertEqual(d.data,self.before);self.assertTrue(r['success'])
    def test_corrupt_saved_backup_blocks(self):
        receipt,d=self.backup();(receipt.parent/'full_flash.bin').write_bytes(b'bad')
        with self.assertRaises(ValueError):g.backup_record(receipt)
    def test_approval_rejects_com3(self):
        with self.assertRaises(PermissionError):g.authority(self.grant(port='COM3'),'backup')
    def test_approval_rejects_expired(self):
        with self.assertRaises(PermissionError):g.authority(self.grant(expires_utc=time.time()-1),'backup')
    def test_approval_rejects_unconfirmed(self):
        with self.assertRaises(PermissionError):g.authority(self.grant(physical_checks_confirmed=False),'backup')
    def test_approval_rejects_stage_escalation(self):
        with self.assertRaises(PermissionError):g.authority(self.grant(),'install')
    def test_approval_rejects_excess_duration(self):
        with self.assertRaises(PermissionError):g.authority(self.grant(max_seconds=901),'backup')
    def test_approval_b_requires_backup_binding(self):
        receipt,d=self.backup()
        with self.assertRaises(PermissionError):g.authority(self.grant(stage='install'),'install',receipt)
        path=self.grant(stage='install',backup_receipt_sha256=g.sha(receipt.read_bytes()))
        self.assertEqual(g.authority(path,'install',receipt)['stage'],'install')
    def test_approval_rejects_changed_plan(self):
        with self.assertRaises(PermissionError):g.authority(self.grant(plan_sha256='0'*64),'backup')
    def test_no_overwriting_previous_evidence(self):
        p=self.folder/'evidence';g.save(p,b'first')
        with self.assertRaises(FileExistsError):g.save(p,b'second')
    def test_device_backup_write_blocked(self):
        device=object.__new__(g.Device);device.stage='backup'
        with self.assertRaises(PermissionError):device.write(self.segments)
    def test_single_port_open_even_after_failure(self):
        class Base:
            calls=0;port='COM12'
            def open(self):self.calls+=1;raise OSError('unplugged')
        port=g.one_open_class(Base)()
        with self.assertRaises(OSError):port.open()
        with self.assertRaises(PermissionError):port.open()
        self.assertEqual(port.calls,1)
    def test_com3_never_opened(self):
        class Base:
            calls=0;port='COM3'
            def open(self):self.calls+=1
        port=g.one_open_class(Base)()
        with self.assertRaises(PermissionError):port.open()
        self.assertEqual(port.calls,0)
    def test_forbidden_flash_range_and_duplicate_begin(self):
        d=object.__new__(g.Device);d.stage='install';d.allowed={(0x10000,4096)};d.starts=set();d.deadline=time.monotonic()+20;d._original_begin=Mock()
        with self.assertRaises(PermissionError):d._begin(4096,123,0x9000)
        d._begin(4096,123,0x10000)
        with self.assertRaises(PermissionError):d._begin(4096,123,0x10000)
        d._original_begin.assert_called_once()
    def test_expired_deadline_blocks_write_begin(self):
        d=object.__new__(g.Device);d.deadline=time.monotonic()-1
        with self.assertRaises(TimeoutError):d._begin(4096,123,0x10000)
    def test_supervisor_deadline_no_retry(self):
        grant=self.grant();out=self.folder/'Results/Hardware_Final/A'
        with patch.object(g,'ROOT',self.folder),patch.object(g,'vendor_runtime'),patch.object(g.subprocess,'run',side_effect=subprocess.TimeoutExpired('mock worker',900)) as run:
            self.assertEqual(g.main(['backup','--execute','--approval',str(grant),'--output',str(out)]),2)
        run.assert_called_once();self.assertTrue((out/'deadline-stop.json').exists())
    def test_consumed_approval_cannot_be_reused(self):
        grant=self.grant();root=self.folder/'Results/Hardware_Final'
        with patch.object(g,'ROOT',self.folder),patch.object(g,'vendor_runtime'),patch.object(g.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run,patch('builtins.print'):
            g.main(['backup','--execute','--approval',str(grant),'--output',str(root/'A')])
            with self.assertRaises(FileExistsError):g.main(['backup','--execute','--approval',str(grant),'--output',str(root/'second')])
        run.assert_called_once()

class VendorLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.serial,cls.loader,cls.cmds,cls.ROM,cls.Reset=g.vendor_runtime();g.restrict_library(cls.loader)
    def test_pinned_library_limits(self):
        self.assertEqual(self.loader.WRITE_BLOCK_ATTEMPTS,1);self.assertEqual(self.loader.ESPLoader.WRITE_FLASH_ATTEMPTS,1)
    def test_sync_error_is_not_retried(self):
        fake=SimpleNamespace(_port=Mock(),flush_input=Mock(),sync=Mock(side_effect=self.loader.FatalError('bad sync')))
        with self.assertRaises(self.loader.FatalError):self.loader.ESPLoader._connect_attempt(fake,Mock(),'no-reset')
        self.assertEqual(fake.sync.call_count,1)
        with self.assertRaises(RuntimeError):self.loader.ESPLoader._connect_attempt(fake,Mock(),'no-reset')
        self.assertEqual(fake.sync.call_count,1)
    def test_single_reset_attempt(self):
        fake=SimpleNamespace(_port=Mock(in_waiting=0),flush_input=Mock(),sync=Mock());reset=Mock()
        self.loader.ESPLoader._connect_attempt(fake,reset,'default-reset')
        reset.assert_called_once();fake.sync.assert_called_once()
    def test_actual_reset_method_propagates_first_error(self):
        port=Mock();port.setDTR.side_effect=OSError('reset failed')
        with self.assertRaises(OSError):self.Reset(port,.05,False).reset()
        port.setDTR.assert_called_once();port.open.assert_not_called()
    def test_metadata_does_not_enumerate(self):
        with patch('serial.tools.list_ports.comports',side_effect=AssertionError('enumeration')):
            self.assertEqual(self.loader.ESPLoader.get_usb_vid_pid(None),(None,None))
    def test_actual_compressed_block_no_retry(self):
        fake=Mock();fake.IS_STUB=True;fake.check_command.side_effect=self.loader.FatalError('block failed')
        fake.ESP_CMDS={'FLASH_DEFL_DATA':16};fake.checksum.return_value=0
        with self.assertRaises(self.loader.FatalError):self.loader.ESPLoader.flash_defl_block(fake,b'test',0)
        self.assertEqual(fake.check_command.call_count,1)
    def test_actual_write_flash_serial_disconnect_no_reconnect(self):
        from esptool.targets.esp32 import ESP32StubLoader
        esp=object.__new__(ESP32StubLoader);esp.secure_download_mode=False;esp.WRITE_FLASH_ATTEMPTS=1
        esp.get_secure_boot_enabled=lambda:False;esp.get_secure_boot_v1_enabled=lambda:False;esp.get_flash_encryption_enabled=lambda:False
        esp.read_reg=lambda address:0
        esp.get_chip_revision=lambda:300;esp.get_major_chip_version=lambda:3
        esp.flash_defl_begin=Mock();esp.flash_defl_block=Mock(side_effect=self.serial.SerialException('disconnect'))
        esp.connect=Mock(side_effect=AssertionError('reconnect'));esp._port=Mock()
        data=(g.FIRMWARE/'Builds/RX/RX.ino.bin').read_bytes()
        with patch.object(self.cmds,'detect_flash_size',return_value='4MB'),patch.object(self.cmds,'_set_flash_parameters',return_value='keep'):
            with self.assertRaises(self.serial.SerialException):self.cmds.write_flash(esp,[(0x10000,data)],compress=True,no_progress=True)
        esp.flash_defl_block.assert_called_once();esp.flash_defl_begin.assert_called_once();esp.connect.assert_not_called();esp._port.open.assert_not_called()

if __name__=='__main__':unittest.main()
