import json
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from Tools.Hardware import rx_backup_manual as m

class ManualBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
    def tearDown(self):
        self.temp.cleanup()
    def grant(self, **changes):
        doc = dict(schema='rx-manual-backup-1', approval_id='offlineTestOnly123', stage='backup',
                   port='COM12', baud=115200, expires_utc=time.time()+1200, max_seconds=900,
                   operator_approved=True, physical_checks_confirmed=True, manual_boot_confirmed=True,
                   reset_to_bootloader=False, runner_sha256=m.sha(Path(m.__file__).read_bytes()),
                   base_plan_sha256=m.PLAN_HASH)
        doc.update(changes)
        path = self.root/'grant.json'
        path.write_text(json.dumps(doc))
        return path
    def test_preview_cannot_construct_device(self):
        with patch.object(m, 'ManualDevice', side_effect=AssertionError('hardware')), patch('builtins.print'):
            self.assertEqual(m.main([]), 0)
    def test_missing_authority_cannot_construct_device(self):
        with patch.object(m, 'ManualDevice', side_effect=AssertionError('hardware')):
            with self.assertRaises(PermissionError): m.main(['--execute'])
    def test_reject_old_grant_and_all_scope_expansions(self):
        for changes in ({'schema':'rx-flash-approval-1'}, {'stage':'install'}, {'port':'COM3'},
                        {'baud':921600}, {'reset_to_bootloader':True}, {'manual_boot_confirmed':False},
                        {'physical_checks_confirmed':False}, {'operator_approved':False},
                        {'max_seconds':901}, {'expires_utc':time.time()-1},
                        {'runner_sha256':'0'*64}, {'base_plan_sha256':'0'*64}):
            with self.subTest(changes=changes), self.assertRaises(PermissionError):
                m.authority(self.grant(**changes))
    def test_valid_fresh_manual_scope(self):
        self.assertFalse(m.authority(self.grant())['reset_to_bootloader'])
    def test_cli_has_no_install_or_restore(self):
        for stage in ('install','restore'):
            with patch('sys.stderr'), self.assertRaises(SystemExit): m.main([stage])
    def test_absolute_deadline_one_worker(self):
        grant=self.grant();out=self.root/'Results/Hardware_Final/A2'
        with patch.object(m,'ROOT',self.root), patch.object(m.g,'vendor_runtime'), patch.object(m.subprocess,'run',side_effect=subprocess.TimeoutExpired('worker',900)) as run:
            self.assertEqual(m.main(['--execute','--approval',str(grant),'--output',str(out)]),2)
        run.assert_called_once()
        self.assertLessEqual(run.call_args.kwargs['timeout'],900)
        self.assertTrue((out/'deadline-stop.json').exists())
    def test_consumed_grant_cannot_restart(self):
        grant=self.grant();out=self.root/'Results/Hardware_Final'
        with patch.object(m,'ROOT',self.root), patch.object(m.g,'vendor_runtime'), patch.object(m.subprocess,'run',return_value=SimpleNamespace(returncode=1)) as run, patch('builtins.print'):
            m.main(['--execute','--approval',str(grant),'--output',str(out/'A2')])
            with self.assertRaises(FileExistsError): m.main(['--execute','--approval',str(grant),'--output',str(out/'again')])
        run.assert_called_once()
    def test_direct_worker_requires_consumption(self):
        grant=m.authority(self.grant());out=self.root/'Results/Hardware_Final/A2';out.mkdir(parents=True)
        with patch.object(m,'ROOT',self.root), patch.object(m,'ManualDevice') as device:
            with self.assertRaises(PermissionError):m.worker(SimpleNamespace(output=out),grant,b'',[])
        device.assert_not_called()
    def fake_rom(self):
        return SimpleNamespace(_port=Mock(),flush_input=Mock(),sync=Mock(),sync_stub_detected=False,
                               read_reg=Mock(return_value=123),CHIP_DETECT_MAGIC_REG_ADDR=456,MAGIC_VALUE=123)
    def test_settle_precedes_single_sync_without_reset(self):
        rom=self.fake_rom();events=[]
        rom.sync.side_effect=lambda:events.append('sync')
        with patch.object(m.time,'sleep',side_effect=lambda n:events.append(('wait',n))):m.synchronize(rom)
        self.assertEqual(events,[('wait',2),'sync'])
        rom.sync.assert_called_once();rom._port.setDTR.assert_not_called();rom._port.setRTS.assert_not_called()
        with self.assertRaises(PermissionError):m.synchronize(rom)
    def test_sync_failure_no_retry_or_identity_read(self):
        rom=self.fake_rom();rom.sync.side_effect=OSError('no response')
        with patch.object(m.time,'sleep'), self.assertRaises(OSError):m.synchronize(rom)
        rom.sync.assert_called_once();rom.read_reg.assert_not_called()
    def test_wrong_chip_or_resident_stub_stops(self):
        for stub,magic in ((True,123),(False,999)):
            rom=self.fake_rom();rom.sync_stub_detected=stub;rom.read_reg.return_value=magic
            with patch.object(m.time,'sleep'),self.assertRaises(RuntimeError):m.synchronize(rom)
    def test_constructor_sync_failure_closes_once_without_reset(self):
        class Port:
            def __init__(self,**kwargs):self.is_open=False;self.opens=0;self.closes=0;self.kwargs=kwargs
            def open(self):self.is_open=True
            def close(self):self.closes+=1;self.is_open=False
        ports=[]
        class SavedPort(Port):
            def __init__(self,**kwargs):super().__init__(**kwargs);ports.append(self)
        rom=Mock();reset=Mock()
        runtime=(SimpleNamespace(Serial=SavedPort),Mock(),Mock(),Mock(return_value=rom),reset)
        with patch.object(m.g,'vendor_runtime',return_value=runtime),patch.object(m,'restrict_runtime'),patch.object(m,'synchronize',side_effect=OSError('sync failed')),patch('builtins.print'):
            with self.assertRaises(OSError):m.ManualDevice(time.monotonic()+10)
        self.assertEqual((ports[0].opens,ports[0].closes,ports[0].is_open),(1,1,False))
        self.assertEqual((ports[0].dtr,ports[0].rts),(False,False))
        self.assertEqual(ports[0].kwargs['baudrate'],115200)
        reset.assert_not_called();rom.connect.assert_not_called();rom.run_stub.assert_not_called()
    def test_com3_and_second_open_rejected(self):
        class Base:
            port='COM3'
            def open(self):raise OSError('disconnected')
        port=m.g.one_open_class(Base)()
        with self.assertRaises(PermissionError):port.open()
        port.port='COM12'
        with self.assertRaises(OSError):port.open()
        with self.assertRaises(PermissionError):port.open()
    def test_backup_write_rejected(self):
        device=object.__new__(m.ManualDevice);device.stage='backup'
        with self.assertRaises(PermissionError):device.write([])

class ActualPinnedRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,cls.loader,_,cls.ROM,_=m.g.vendor_runtime()
        cls.original_command=cls.loader.ESPLoader.command
        cls.original_mem_finish=cls.loader.ESPLoader.mem_finish
        cls.original_sync_timeout=cls.loader.SYNC_TIMEOUT
        m.restrict_runtime(cls.loader)
    @classmethod
    def tearDownClass(cls):
        cls.loader.ESPLoader.command=cls.original_command
        cls.loader.ESPLoader.mem_finish=cls.original_mem_finish
        cls.loader.SYNC_TIMEOUT=cls.original_sync_timeout
    def test_delayed_sync_response_old_window_fails_new_window_passes(self):
        # Exercise actual sync/command parsing with a simulated 250 ms response.
        rom=object.__new__(self.ROM);rom._port=Mock(timeout=3)
        rom.write=Mock();rom.trace=Mock()
        def response():
            if rom._port.timeout<0.25:raise self.loader.FatalError('No serial data received.')
            return struct.pack('<BBHI',1,8,0,1)
        rom.read=Mock(side_effect=response)
        with patch.object(self.loader,'SYNC_TIMEOUT',.1),self.assertRaises(self.loader.FatalError):rom.sync()
        self.assertEqual(rom.write.call_count,1)
        rom.write.reset_mock();rom.read.reset_mock()
        rom.sync()
        self.assertEqual(rom.write.call_count,1);self.assertEqual(rom.read.call_count,8)
        self.assertEqual(self.loader.SYNC_TIMEOUT,3)
    def test_program_erase_boot_baud_commands_blocked_before_io(self):
        rom=object.__new__(self.ROM);rom.write=Mock();rom._port=Mock()
        for opcode in (2,3,4,0x10,0x11,0x12,0xD0,0xD1,0xD3,0xD4,0x0F):
            with self.subTest(opcode=opcode),self.assertRaises(PermissionError):rom.command(opcode)
        rom.write.assert_not_called()
    def test_ram_start_error_is_not_suppressed_or_retried(self):
        fake=SimpleNamespace(ESP_CMDS={'MEM_END':6},check_command=Mock(side_effect=self.loader.FatalError('RAM ACK missing')))
        with self.assertRaises(self.loader.FatalError):self.loader.ESPLoader.mem_finish(fake,0x40090000)
        fake.check_command.assert_called_once()
        self.assertEqual(fake.check_command.call_args.kwargs['timeout'],3)
    def test_zero_ram_entrypoint_forbidden(self):
        fake=SimpleNamespace(check_command=Mock())
        with self.assertRaises(PermissionError):self.loader.ESPLoader.mem_finish(fake,0)
        fake.check_command.assert_not_called()
    def test_no_metadata_port_enumeration(self):
        with patch('serial.tools.list_ports.comports',side_effect=AssertionError('enumeration')):
            self.assertEqual(self.loader.ESPLoader.get_usb_vid_pid(None),(None,None))

if __name__=='__main__':unittest.main()
