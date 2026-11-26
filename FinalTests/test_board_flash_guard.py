import hashlib,json,subprocess,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from Tools.Hardware import board_flash_guard as b

class BoardGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.args=SimpleNamespace(stage='backup',role='RX',port='COM3',backup=None)
        self.usb=dict(vid=0x10C4,pid=0xEA60,serial_number='0001',location='1-2.1.2')
    def tearDown(self):self.temp.cleanup()
    def grant(self,**changes):
        d=dict(schema='board-flash-approval-1',approval_id='OfflineOnlyBoard123',stage=self.args.stage,role=self.args.role,port=self.args.port,
               usb_identity=self.usb,expected_mac=b.MACS[self.args.role],baud=115200,expires_utc=time.time()+1500,max_seconds=b.LIMITS[self.args.stage],
               operator_approved=True,physical_checks_confirmed=True,manual_boot_confirmed=self.args.stage=='backup',software_reset=False,
               runner_sha256=b.sha(Path(b.__file__).read_bytes()),manifest_sha256=b.MANIFEST_HASH,
               backup_receipt_sha256=b.sha(Path(self.args.backup).read_bytes()) if self.args.backup else None)
        d.update(changes);p=self.root/'grant.json';p.write_text(json.dumps(d));return p
    def test_both_role_images_have_correct_bounds(self):
        rx=b.package('RX');tx=b.package('TX')
        self.assertEqual(rx[0],tx[0]);self.assertNotEqual(rx[1][2][1],tx[1][2][1])
        self.assertEqual([o for o,_ in tx[1]],[0x1000,0xE000,0x10000])
        for _,segments in (rx,tx):
            data=bytearray(b'\xff'*b.g.SIZE);data[0x8000:0x8000+len(rx[0])]=rx[0]
            after=b.g.expected_image(bytes(data),rx[0],segments)
            self.assertEqual(after[0x8000:0xE000],data[0x8000:0xE000])
    def test_previews_do_not_discover_or_open(self):
        with patch.object(b,'Device',side_effect=AssertionError('open')),patch.object(b,'identify_usb',side_effect=AssertionError('enumeration')),patch('builtins.print'):
            for role,port in [('RX','COM3'),('TX','COM11')]:
                for stage in b.LIMITS:self.assertEqual(b.main([stage,'--role',role,'--port',port]),0)
    def test_missing_grant_no_device(self):
        with patch.object(b,'Device') as device:
            with self.assertRaises(PermissionError):b.main(['backup','--role','RX','--port','COM3','--execute'])
        device.assert_not_called()
    def test_reject_old_grants_and_wrong_scopes(self):
        for change in [dict(schema='rx-manual-backup-1'),dict(role='TX'),dict(port='COM11'),dict(stage='install'),dict(software_reset=True),
                       dict(manual_boot_confirmed=False),dict(expected_mac=b.MACS['TX']),dict(max_seconds=901),dict(expires_utc=0),
                       dict(runner_sha256='0'*64),dict(manifest_sha256='0'*64),dict(operator_approved=False),dict(physical_checks_confirmed=False)]:
            with self.subTest(change=change),self.assertRaises(PermissionError):b.authority(self.grant(**change),self.args)
    def test_both_current_ports_can_be_explicitly_scoped(self):
        self.assertEqual(b.authority(self.grant(),self.args)['port'],'COM3')
        self.args.role='TX';self.args.port='COM11';self.usb=b.IDENTITIES['TX']['usb_identity']
        self.assertEqual(b.authority(self.grant(),self.args)['expected_mac'],b.MACS['TX'])
    def test_self_consistent_wrong_role_port_is_rejected_before_open(self):
        self.args.port='COM11'
        with self.assertRaises(PermissionError):b.authority(self.grant(),self.args)
        with patch.object(b,'identify_usb',side_effect=AssertionError('must not discover')):
            with self.assertRaises(PermissionError):b.main(['backup','--role','RX','--port','COM11','--execute'])
    def test_wrong_role_usb_rejected_even_if_current_port_matches(self):
        with self.assertRaises(PermissionError):b.authority(self.grant(usb_identity=b.IDENTITIES['TX']['usb_identity']),self.args)
    def test_config_tamper_fails_before_device(self):
        bad=self.root/'wrong-map.json';bad.write_text('{}')
        with patch.object(b,'IDENTITY_PATH',bad),self.assertRaises(PermissionError):b.authority(self.grant(),self.args)
    def test_superseded_runner_hash_rejected(self):
        with self.assertRaises(PermissionError):b.authority(self.grant(runner_sha256='7e50251a6d542e67f08fb1f8fa7933ccc9a61284ce05d1f50367589bc14dd6ec'),self.args)
    def test_usb_drift_rejected(self):
        grant=b.authority(self.grant(),self.args)
        with patch.object(b,'identify_usb',return_value=dict(self.usb,location='1-9')),self.assertRaises(PermissionError):b.check_usb(grant)
    def test_role_port_open_is_single_attempt(self):
        class Serial:
            port='COM11'
            def open(self):raise OSError('disconnect')
        p=b.single_open(Serial,'COM3')()
        with self.assertRaises(PermissionError):p.open()
        p.port='COM3'
        with self.assertRaises(OSError):p.open()
        with self.assertRaises(PermissionError):p.open()
    def test_supervisor_timeout_no_second_child(self):
        path=self.grant();out=self.root/'Results/Hardware_Final/RX'
        with patch.object(b,'ROOT',self.root),patch.object(b.g,'vendor_runtime'),patch.object(b,'check_usb'),patch.object(b.subprocess,'run',side_effect=subprocess.TimeoutExpired('child',900)) as run:
            self.assertEqual(b.main(['backup','--role','RX','--port','COM3','--execute','--approval',str(path),'--output',str(out)]),2)
        run.assert_called_once();self.assertLessEqual(run.call_args.kwargs['timeout'],900)
    def test_consumed_grant_cannot_be_reused(self):
        path=self.grant();folder=self.root/'Results/Hardware_Final'
        with patch.object(b,'ROOT',self.root),patch.object(b.g,'vendor_runtime'),patch.object(b,'check_usb'),patch.object(b.subprocess,'run',return_value=SimpleNamespace(returncode=1)) as run,patch('builtins.print'):
            for index in range(2):
                command=['backup','--role','RX','--port','COM3','--execute','--approval',str(path),'--output',str(folder/str(index))]
                if index==0:b.main(command)
                else:
                    with self.assertRaises(FileExistsError):b.main(command)
        run.assert_called_once()
    def make_backup(self):
        table,segments=b.package('RX');data=bytearray(b'\x55'*b.g.SIZE);data[0x8000:0x8000+len(table)]=table;data=bytes(data)
        r=dict(stage='backup',role='RX',port='COM3',success=True,backup_verified=True,serial_closed=True,mac=list(bytes.fromhex(b.MACS['RX'])),
               backup_sha256=b.sha(data),backup_md5=hashlib.md5(data).hexdigest(),rollback_compression_supported=True)
        p=self.root/'receipt.json';p.write_text(json.dumps(r));(self.root/'full_flash.bin').write_bytes(data);return p
    def test_backup_bound_to_current_role_mac_and_bytes(self):
        p=self.make_backup();self.assertEqual(len(b.backup_record(p,'RX','COM3')[1]),b.g.SIZE)
        with self.assertRaises(ValueError):b.backup_record(p,'TX','COM3')
        with self.assertRaises(ValueError):b.backup_record(p,'RX','COM12')
        (self.root/'full_flash.bin').write_bytes(b'bad')
        with self.assertRaises(ValueError):b.backup_record(p,'RX','COM3')
    def test_install_needs_exact_fresh_backup_binding(self):
        self.args.stage='install';self.args.backup=self.make_backup()
        self.assertFalse(b.authority(self.grant(),self.args)['manual_boot_confirmed'])
        with self.assertRaises(PermissionError):b.authority(self.grant(backup_receipt_sha256=None),self.args)
    def test_identity_failure_closes_without_ram_upload(self):
        class Port:
            def __init__(self,**kwargs):self.is_open=False;self.closes=0;self.opens=0
            def open(self):self.is_open=True
            def close(self):self.is_open=False;self.closes+=1
            def flush(self):pass
        ports=[]
        class Saved(Port):
            def __init__(self,**kwargs):super().__init__(**kwargs);ports.append(self)
        rom=Mock(sync_stub_detected=False);rom.MAGIC_VALUE=123;rom.read_reg.return_value=123
        rom.get_secure_boot_enabled.return_value=False;rom.get_flash_encryption_enabled.return_value=False
        rom.read_mac.return_value=bytes.fromhex(b.MACS['TX'])
        runtime=(SimpleNamespace(Serial=Saved),Mock(),Mock(),Mock(return_value=rom),Mock())
        runtime[3].MAGIC_VALUE=123
        with patch.object(b.g,'vendor_runtime',return_value=runtime),patch.object(b,'restrict'),patch.object(b,'check_usb'),patch.object(b.time,'sleep'),patch('builtins.print'):
            with self.assertRaisesRegex(ValueError,'MAC'):b.Device(b.authority(self.grant(),self.args),time.monotonic()+20)
        self.assertEqual((ports[0].opens,ports[0].closes,ports[0].is_open),(1,1,False))
        rom.sync.assert_called_once();rom.connect.assert_not_called();rom.run_stub.assert_not_called()

class ProtocolScopeTests(unittest.TestCase):
    def setUp(self):
        _,self.loader,_,self.ROM,_=b.g.vendor_runtime()
        self.old=(self.loader.ESPLoader.command,self.loader.ESPLoader.mem_finish,self.loader.SYNC_TIMEOUT)
    def tearDown(self):
        self.loader.ESPLoader.command,self.loader.ESPLoader.mem_finish,self.loader.SYNC_TIMEOUT=self.old
    def test_backup_cannot_send_programming_erase_or_boot(self):
        b.restrict(self.loader,'backup');rom=object.__new__(self.ROM);rom.write=Mock()
        for op in (2,3,4,0x10,0x11,0x12,0xD0,0xD1,0xD3,0x0F):
            with self.subTest(op=op),self.assertRaises(PermissionError):rom.command(op)
        rom.write.assert_not_called();self.assertEqual(self.loader.SYNC_TIMEOUT,3)
    def test_install_still_blocks_global_erase_and_reboot(self):
        b.restrict(self.loader,'install');rom=object.__new__(self.ROM);rom.IS_STUB=True;rom.write=Mock()
        for op in (2,3,4,0xD0,0xD1,0xD3,0x0F):
            with self.subTest(op=op),self.assertRaises(PermissionError):rom.command(op)
        with self.assertRaises(PermissionError):rom.command(0x12,b'\0'*4)
        rom.write.assert_not_called()
    def test_ram_ack_failure_propagates_once(self):
        b.restrict(self.loader,'backup');fake=SimpleNamespace(ESP_CMDS={'MEM_END':6},check_command=Mock(side_effect=self.loader.FatalError('ACK')))
        with self.assertRaises(self.loader.FatalError):self.loader.ESPLoader.mem_finish(fake,0x40090000)
        fake.check_command.assert_called_once()

if __name__=='__main__':unittest.main()
