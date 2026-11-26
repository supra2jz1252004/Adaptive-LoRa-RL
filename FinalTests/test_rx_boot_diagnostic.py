import io,json,struct,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from Tools.Hardware import rx_boot_diagnostic as d

class FakeSerial:
    def __init__(self, data=b''):
        self.data=data;self.port='COM3';self.is_open=False;self.timeout=3;self.write_timeout=1;self.sent=[]
    def open(self):self.is_open=True
    def close(self):self.is_open=False
    def read(self,n=1):result=self.data[:n];self.data=self.data[n:];return result
    def inWaiting(self):return len(self.data)
    def write(self,data):self.sent.append(data);return len(data)

DOWNLOAD=b'rst:0x1 (POWERON_RESET),boot:0x3 (DOWNLOAD_BOOT(UART0/UART1/SDIO_REI_REO_V2))\r\nwaiting for download\r\n'
FLASH=b'rst:0x1 (POWERON_RESET),boot:0x13 (SPI_FAST_FLASH_BOOT)\r\n'

class BootDiagnosticTests(unittest.TestCase):
    def test_latest_boot_banner_wins(self):
        self.assertEqual(d.boot_mode(FLASH+DOWNLOAD)['mode'],'download')
        self.assertEqual(d.boot_mode(DOWNLOAD+FLASH)['mode'],'SPI_FAST_FLASH_BOOT')
    def test_application_after_download_blocks_sync(self):
        self.assertEqual(d.boot_mode(DOWNLOAD+b'--- TRANSMITTER DATA ---\r\n')['mode'],'application telemetry')
    def test_tx_telemetry_is_recognized_and_does_not_allow_sync(self):
        self.assertEqual(d.boot_mode(b'Sending Packet: 1955\r\nPacket sent successfully.\r\n')['mode'],'application telemetry')
        self.assertEqual(d.boot_mode(DOWNLOAD+b'Sending Packet: 1955')['mode'],'application telemetry')
    def test_rx_diagnostic_rejects_tx_port(self):
        p=d.traced_port(FakeSerial,io.StringIO(),time.monotonic())();p.port='COM11'
        with self.assertRaises(PermissionError):p.open()
    def test_silence_and_incomplete_banner_are_not_boot_proof(self):
        self.assertEqual(d.boot_mode(b'')['mode'],'unknown')
        self.assertNotEqual(d.boot_mode(DOWNLOAD+b'rst:')['mode'],'download')
    def test_one_open_and_exact_two_safe_packets_only(self):
        p=d.traced_port(FakeSerial,io.StringIO(),time.monotonic())();p.open()
        with self.assertRaises(PermissionError):p.open()
        with self.assertRaises(PermissionError):p.write(d.READ_MAGIC)
        p.write(d.SYNC)
        with self.assertRaises(PermissionError):p.write(d.SYNC)
        with self.assertRaises(PermissionError):p.write(d.wire(0xD0,b''))
        p.write(d.READ_MAGIC)
        with self.assertRaises(PermissionError):p.write(d.READ_MAGIC)
        self.assertEqual(p.sent,[d.SYNC,d.READ_MAGIC])
    def test_actual_esptool_reproduces_2d_and_preserves_raw_bytes(self):
        _,loader,_,_,_=d.b.g.vendor_runtime()
        log=io.StringIO();p=d.traced_port(FakeSerial,log,time.monotonic())(b'--- TRANSMITTER DATA ---\r\n')
        with self.assertRaisesRegex(loader.FatalError,'Invalid head of packet .*2D'):
            next(loader.slip_reader(p,lambda *a:None))
        self.assertEqual(bytes.fromhex(json.loads(log.getvalue().splitlines()[0])['hex']),b'--- TRANSMITTER DATA ---\r\n')
        self.assertEqual(p.sent,[])
    def test_real_sync_parser_accepts_eight_replies_one_transmission(self):
        _,loader,_,ROM,_=d.b.g.vendor_runtime()
        raw=struct.pack('<BBHI',1,8,4,0x55201207)+b'\0'*4
        reply=b'\xc0'+raw+b'\xc0'
        p=d.traced_port(FakeSerial,io.StringIO(),time.monotonic())(reply*8)
        rom=ROM(p);rom.sync()
        self.assertFalse(rom.sync_stub_detected);self.assertEqual(p.sent,[d.SYNC])
    def test_preview_has_no_hardware_calls(self):
        with patch.object(d.b,'identify_usb',side_effect=AssertionError('Discovery')),patch.object(d.b.g,'vendor_runtime',side_effect=AssertionError('Serial')),patch('builtins.print'):
            self.assertEqual(d.main([]),0)
    def test_parent_timeout_kills_once_without_second_child(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);approval=dict(schema='rx-boot-diagnostic-1',approval_id='OfflineDiagnosticOnly123',port='COM3',baud=115200,max_seconds=60,expires_utc=time.time()+300,runner_sha256=d.sha(Path(d.__file__)),operator_approved=True,manual_reset_during_capture_approved=True)
            grant=root/'approval.json';grant.write_text(json.dumps(approval))
            with patch.object(d,'ROOT',root),patch.object(d.b,'identify_usb',return_value=d.USB),patch.object(d.b.g,'vendor_runtime'),patch.object(d.subprocess,'run',side_effect=d.subprocess.TimeoutExpired('fake',60)) as run:
                self.assertEqual(d.main(['--execute','--approval',str(grant),'--output',str(root/'Results/Hardware_Final/diag')]),2)
                run.assert_called_once();self.assertLessEqual(run.call_args.kwargs['timeout'],60)
                with self.assertRaises(FileExistsError):d.main(['--execute','--approval',str(grant),'--output',str(root/'Results/Hardware_Final/diag')])
                self.assertEqual(run.call_count,1)

if __name__=='__main__':unittest.main()
