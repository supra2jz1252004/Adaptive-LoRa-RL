"""One RX COM3 low-baud ROM SYNC diagnostic; preview by default. No flash/RAM helper."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, re, struct, subprocess, sys, time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GUARD_SHA = 'b44a4e52360da1d6674eb3f9868000e9b2485be2e07175ae9c47a94cc7e71265'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
if sha(HERE/'board_flash_guard.py') != GUARD_SHA:
    raise RuntimeError('Reviewed guard changed')
spec = importlib.util.spec_from_file_location('boot_diag_guard', HERE/'board_flash_guard.py')
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
PORT = b.IDENTITIES['RX']['port']
USB = b.IDENTITIES['RX']['usb_identity']

def wire(op, data):
    raw = struct.pack('<BBHI', 0, op, len(data), 0) + data
    return b'\xc0' + raw.replace(b'\xdb', b'\xdb\xdd').replace(b'\xc0', b'\xdb\xdc') + b'\xc0'

SYNC = wire(8, b'\x07\x07\x12\x20' + b'\x55'*32)
READ_MAGIC = wire(10, struct.pack('<I', 0x40001000))

def boot_mode(raw):
    banners = list(re.finditer(rb'rst:0x[^\r\n]*boot:0x[0-9a-fA-F]+[^\r\n]*', raw))
    latest = banners[-1].group() if banners else b''
    tail = raw[banners[-1].end():] if banners else raw
    app = any(s in tail for s in (b'LoRa ', b'Packet ID:', b'DATA,', b'--- TRANSMITTER', b'--- RECEIVER', b'CONFIG_STATUS,', b'Sending Packet:', b'Packet sent successfully.'))
    if b'rst:' in tail: mode = 'incomplete/new reset banner'
    elif app: mode = 'application telemetry'
    elif b'SPI_FAST_FLASH_BOOT' in latest: mode = 'SPI_FAST_FLASH_BOOT'
    elif b'DOWNLOAD_BOOT(' in latest or b'DOWNLOAD(' in latest: mode = 'download'
    else: mode = 'unknown'
    return dict(mode=mode, latest_banner=latest.decode('ascii', 'replace'), boot_banners=len(banners))

def traced_port(base, log, start):
    class Port(b.single_open(base, PORT)):
        writes = 0
        traced_bytes = 0
        def event(self, direction, data):
            self.traced_bytes += len(data)
            if self.traced_bytes > 1024*1024: raise ValueError('Diagnostic trace limit exceeded')
            log.write(json.dumps(dict(seconds=time.monotonic()-start, direction=direction, hex=data.hex()))+'\n'); log.flush()
        def read(self, size=1):
            data = super().read(size)
            if data: self.event('RX', data)
            return data
        def write(self, data):
            expected = (SYNC, READ_MAGIC)
            if self.writes >= 2 or data != expected[self.writes]: raise PermissionError('Only one SYNC followed by one chip-magic read allowed')
            self.writes += 1; self.event('TX', data)
            count = super().write(data)
            if count != len(data): raise IOError('Incomplete serial write; no retry')
            return count
    return Port

def grant(path):
    doc = json.loads(Path(path).read_text())
    fields = {'schema','approval_id','port','baud','sync_baud','max_seconds','expires_utc','runner_sha256','operator_approved','manual_reset_during_capture_approved'}
    if set(doc) != fields or doc['schema'] != 'rx-lowbaud-sync-1': raise PermissionError('Fresh diagnostic approval required')
    if (doc['port'],doc['baud'],doc['sync_baud'],doc['max_seconds']) != (PORT,115200,9600,60): raise PermissionError('Diagnostic scope mismatch')
    if doc['operator_approved'] is not True or doc['manual_reset_during_capture_approved'] is not True: raise PermissionError('Human approval required')
    if not re.fullmatch(r'[A-Za-z0-9]{8,80}',doc['approval_id']): raise PermissionError('Invalid approval ID')
    if not time.time() < doc['expires_utc'] <= time.time()+3600 or doc['runner_sha256'] != sha(Path(__file__)): raise PermissionError('Expired/changed diagnostic')
    return doc

def worker(folder, approval):
    b.g.save(folder/'worker-started', b'one diagnostic; no backup\n')
    port = None; outcome = dict(success=False, port=PORT, backup_attempted=False)
    start = time.monotonic()
    try:
        serial, loader, _, ROM, _ = b.g.vendor_runtime()
        if b.identify_usb(PORT) != USB: raise PermissionError('RX USB identity changed')
        with (folder/'serial.jsonl').open('x', encoding='utf-8') as log:
            Port = traced_port(serial.Serial, log, start)
            port = Port(port=None,baudrate=115200,bytesize=8,parity='N',stopbits=1,timeout=.05,write_timeout=1,rtscts=False,dsrdtr=False,xonxoff=False)
            port.dtr=False; port.rts=False; port.port=PORT; port.open()
            rom=ROM(port,trace_enabled=True); port.timeout=.05; port.write_timeout=1
            print('CAPTURING: RX COM3 only. Hold BOOT; press/release EN ONCE; hold BOOT 1 second more, then release. Complete within 35 seconds.',flush=True)
            raw=bytearray(); capture_start=time.monotonic(); last_rx=capture_start
            while time.monotonic()-capture_start < 45:
                data=port.read(min(4096,max(1,port.in_waiting)))
                if data: raw.extend(data); last_rx=time.monotonic()
            b.g.save(folder/'startup.bin',bytes(raw))
            outcome.update(boot_mode(bytes(raw)),capture_baud=115200,sync_baud=approval['sync_baud'])
            outcome['quiet_seconds']=time.monotonic()-last_rx
            if outcome['mode']!='download': raise ValueError('No unambiguous current ROM download banner; no SYNC sent')
            if outcome['quiet_seconds'] < 1: raise ValueError('Serial input not quiet for 1 second; no SYNC sent')
            # Capture drained startup bytes without deleting them. Never call connect/reset/flush_input.
            port.baudrate=approval['sync_baud']; port.timeout=.05
            time.sleep(.25)
            loader.SYNC_TIMEOUT=3
            original=rom.command
            def command(op=None,*args,**kwargs):
                if op not in (None,8,10): raise PermissionError('Diagnostic opcode forbidden')
                kwargs['timeout']=min(kwargs.get('timeout',3),1 if op is None else 3)
                return original(op,*args,**kwargs)
            rom.command=command
            print('Download banner confirmed; sync baud is 9600. Sending ONE SYNC.',flush=True)
            rom.sync()
            if rom.sync_stub_detected: raise ValueError('Unexpected RAM stub, not fresh ROM')
            magic=rom.read_reg(ROM.CHIP_DETECT_MAGIC_REG_ADDR)
            if magic != ROM.MAGIC_VALUE: raise ValueError('Not the expected classic ESP32 ROM')
            outcome.update(success=True,sync_verified=True,chip_magic=hex(magic))
    except BaseException as error:
        outcome.update(error=type(error).__name__,detail=str(error))
        print(type(error).__name__+': '+str(error),flush=True)
    finally:
        if port is not None:
            if port.is_open: port.close()
            outcome.update(serial_closed=not port.is_open,serial_writes=port.writes,sync_requests=min(port.writes,1))
        outcome['elapsed_seconds']=time.monotonic()-start
        b.g.record(folder/'outcome.json',outcome)
    return 0 if outcome['success'] else 1

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--execute',action='store_true');p.add_argument('--approval');p.add_argument('--output');p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=p.parse_args(argv)
    if not args.execute:
        print(json.dumps(dict(preview=True,hardware_access=False,port=PORT,capture_baud=115200,sync_baud=9600,max_seconds=60,capture_seconds=45,manual_reset_after_open=True,max_sync_requests=1,chip_magic_reads=1,ram_upload=False,flash_access=False,automatic_reset=False,automatic_retry=False,runner_sha256=sha(Path(__file__))),indent=2));return 0
    if not args.approval or not args.output: raise PermissionError('Fresh approval and new evidence folder required')
    approval=grant(args.approval);folder=Path(args.output).resolve()
    if not folder.is_relative_to(ROOT/'Results/Hardware_Final'): raise ValueError('Wrong evidence folder')
    consumed=ROOT/'Results/Hardware_Final/consumed'/(approval['approval_id']+'.json')
    if args.worker:
        if not consumed.exists() or json.loads(consumed.read_text())!=approval: raise PermissionError('Approval must be consumed')
        return worker(folder,approval)
    b.g.vendor_runtime()
    if b.identify_usb(PORT) != USB: raise PermissionError('RX USB identity changed')
    folder.mkdir(parents=True,exist_ok=False);consumed.parent.mkdir(parents=True,exist_ok=True)
    b.g.record(consumed,approval);b.g.record(folder/'approval.json',approval)
    cmd=[sys.executable,'-B','-u',str(Path(__file__).resolve()),'--execute','--worker','--approval',str(Path(args.approval).resolve()),'--output',str(folder)]
    with (folder/'operation.log').open('xb') as log:
        try: return subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=min(60,approval['expires_utc']-time.time())).returncode
        except subprocess.TimeoutExpired:
            b.g.record(folder/'deadline-stop.json',dict(success=False,worker_killed=True,timeout_seconds=60,retry=False));return 2

if __name__=='__main__':raise SystemExit(main())
