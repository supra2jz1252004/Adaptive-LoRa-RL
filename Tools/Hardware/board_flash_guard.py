"""Per-board manual-entry backup/segmented install. Preview unless freshly approved."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, re, struct, subprocess, sys, time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MANUAL_HASH = 'c22ecdacceac7fe41112414b3c70fb8d10a64792b1324dfc3019c59f83753c4a'
MANIFEST_HASH = '301105803dfdedb0eb6e81f82796f84f026a3129ac7bab078a7b9bdc00ffd384'
IDENTITY_PATH = ROOT/'Configuration/board_identity.json'
IDENTITY_SHA = '502d3dd02abe1757c26f49d80fcc67d215c8dee319e8c992dc4fbcd8ad26e9c9'
if hashlib.sha256(IDENTITY_PATH.read_bytes()).hexdigest() != IDENTITY_SHA:
    raise RuntimeError('Confirmed board mapping changed; review required')
IDENTITIES = json.loads(IDENTITY_PATH.read_text())['roles']
MACS = {role: identity['expected_mac'] for role, identity in IDENTITIES.items()}
LIMITS = {'backup': 900, 'install': 1200, 'restore': 1200}
sha = lambda data: hashlib.sha256(data).hexdigest()
if sha((HERE/'rx_backup_manual.py').read_bytes()) != MANUAL_HASH:
    raise RuntimeError('Reviewed manual reader changed')
spec = importlib.util.spec_from_file_location('reviewed_manual_reader', HERE/'rx_backup_manual.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
g = m.g

def package(role):
    if role not in MACS: raise ValueError('RX or TX required')
    _, table, _ = m.package()
    manifest = json.loads((g.FIRMWARE/'manifest.json').read_text())
    if sha((g.FIRMWARE/'manifest.json').read_bytes()) != MANIFEST_HASH: raise ValueError('Candidate manifest changed')
    for name, digest in manifest['source_sha256'].items():
        if sha((g.FIRMWARE/name).read_bytes()) != digest: raise ValueError('Candidate source changed')
    images = manifest['offline_compile'][role]['images']
    segments = []
    for offset, name in [(0x1000,f'{role}.ino.bootloader.bin'),(0xE000,'boot_app0.bin'),(0x10000,f'{role}.ino.bin')]:
        relative=f'Builds/{role}/{name}'; data=(g.FIRMWARE/relative).read_bytes()
        if sha(data) != images[relative]: raise ValueError('Candidate image changed')
        if offset != 0xE000 and (data[0] != 0xE9 or struct.unpack_from('<H',data,12)[0] != 0): raise ValueError('Expected ESP32 image')
        end=offset+((len(data)+4095)//4096)*4096
        if (offset == 0x1000 and end>0x8000) or (offset == 0xE000 and end!=0x10000) or (offset == 0x10000 and end>0x150000): raise ValueError('Segment outside approved partitions')
        segments.append((offset,data))
    if (g.FIRMWARE/f'Builds/{role}/{role}.ino.partitions.bin').read_bytes()!=table: raise ValueError('Different partition map')
    return table, segments

def authority(path, args):
    if sha(IDENTITY_PATH.read_bytes()) != IDENTITY_SHA: raise PermissionError('Board mapping changed')
    doc=json.loads(Path(path).read_text()); now=time.time()
    fields={'schema','approval_id','stage','role','port','usb_identity','expected_mac','baud','expires_utc','max_seconds',
            'operator_approved','physical_checks_confirmed','manual_boot_confirmed','software_reset',
            'runner_sha256','manifest_sha256','backup_receipt_sha256'}
    if set(doc)!=fields or doc['schema']!='board-flash-approval-1': raise PermissionError('Fresh per-board approval required; A2 is obsolete')
    if (doc['stage'],doc['role'],doc['port'],doc['baud'])!=(args.stage,args.role,args.port,115200): raise PermissionError('Approval scope mismatch')
    if not re.fullmatch(r'COM[1-9][0-9]{0,2}',doc['port']): raise PermissionError('Exact Windows COM port required')
    if not isinstance(doc['approval_id'],str) or not re.fullmatch(r'[A-Za-z0-9]{8,80}',doc['approval_id']): raise PermissionError('Invalid approval ID')
    if doc['operator_approved'] is not True or doc['physical_checks_confirmed'] is not True or doc['software_reset'] is not False: raise PermissionError('Human checks/no software reset required')
    if doc['manual_boot_confirmed'] is not (args.stage=='backup'): raise PermissionError('Manual entry required only for backup; no new reset included in install/restore')
    if doc['expected_mac']!=MACS[args.role]: raise PermissionError('Wrong expected board identity')
    if args.port != IDENTITIES[args.role]['port']: raise PermissionError('Port does not match confirmed physical role')
    usb=doc['usb_identity']
    if usb != IDENTITIES[args.role]['usb_identity']: raise PermissionError('USB identity does not match confirmed physical role')
    if not isinstance(usb,dict) or set(usb)!={'vid','pid','serial_number','location'} or (usb['vid'],usb['pid'])!=(0x10C4,0xEA60) or not usb['location']: raise PermissionError('Current CP210x identity/location required')
    if type(doc['max_seconds']) is not int or not 0<doc['max_seconds']<=LIMITS[args.stage] or type(doc['expires_utc']) not in (int,float) or not now<doc['expires_utc']<=now+86400: raise PermissionError('Expired/unbounded authority')
    if doc['runner_sha256']!=sha(Path(__file__).read_bytes()) or doc['manifest_sha256']!=MANIFEST_HASH: raise PermissionError('Approval build changed')
    backup_hash=sha(Path(args.backup).read_bytes()) if args.backup else None
    if doc['backup_receipt_sha256']!=backup_hash or (args.stage=='backup')!=(args.backup is None): raise PermissionError('Backup binding required only for install/restore')
    return doc

def identify_usb(port):
    # Windows metadata discovery only; does not open a serial handle.
    from serial.tools import list_ports
    matches=[p for p in list_ports.comports() if p.device==port]
    if len(matches)!=1: raise PermissionError('Approved port missing or ambiguous')
    p=matches[0]
    return dict(vid=p.vid,pid=p.pid,serial_number=p.serial_number or '',location=p.location)

def check_usb(grant):
    if identify_usb(grant['port'])!=grant['usb_identity']: raise PermissionError('USB identity/location changed; stop before open')

def backup_record(path, role, port):
    p=Path(path);r=json.loads(p.read_text());data=(p.parent/'full_flash.bin').read_bytes()
    if any(r.get(k)!=v for k,v in dict(stage='backup',role=role,port=port,success=True,backup_verified=True,serial_closed=True).items()): raise ValueError('Successful same-board backup required')
    if bytes(r['mac']).hex()!=MACS[role] or len(data)!=g.SIZE or sha(data)!=r['backup_sha256'] or hashlib.md5(data).hexdigest()!=r['backup_md5']: raise ValueError('Backup identity/integrity mismatch')
    return r,data

def single_open(base, port_name):
    class Port(base):
        opens=0
        def open(self):
            if self.port!=port_name or self.opens: raise PermissionError('Wrong port or reopen forbidden')
            self.opens+=1
            return super().open()
    return Port

def restrict(loader, stage):
    g.restrict_library(loader);loader.SYNC_TIMEOUT=3
    original=loader.ESPLoader.command
    allowed={None,0x05,0x06,0x07,0x08,0x09,0x0A,0x0B,0x0D,0x13,0xD2}
    if stage!='backup': allowed|={0x10,0x11,0x12}
    def command(self,op=None,*args,**kwargs):
        if op not in allowed: raise PermissionError('Protocol operation outside approved stage')
        if op==0x12 and (kwargs.get('data',args[0] if args else b'')!=b'\x01\0\0\0' or not self.IS_STUB): raise PermissionError('Application boot forbidden')
        return original(self,op,*args,**kwargs)
    loader.ESPLoader.command=command
    def mem_finish(self,entrypoint=0):
        if not entrypoint: raise PermissionError('Only RAM helper entry allowed')
        return self.check_command('start RAM reader',self.ESP_CMDS['MEM_END'],data=struct.pack('<II',0,entrypoint),timeout=3)
    loader.ESPLoader.mem_finish=mem_finish

class Device(g.Device):
    def __init__(self,grant,deadline):
        self.stage=grant['stage'];self.deadline=deadline;self.port=None;self.esp=None;self.starts=set()
        serial,loader,self.cmds,ROM,_=g.vendor_runtime();restrict(loader,self.stage)
        check_usb(grant)
        Port=single_open(serial.Serial,grant['port'])
        self.port=Port(port=None,baudrate=115200,bytesize=8,parity='N',stopbits=1,timeout=3,write_timeout=10,rtscts=False,dsrdtr=False,xonxoff=False)
        self.port.dtr=False;self.port.rts=False;self.port.port=grant['port']
        try:
            self.check();self.port.open()
            print(f"Opened {grant['role']} {grant['port']} once; no software reset; settling 2 seconds.",flush=True)
            rom=ROM(self.port);time.sleep(2);rom.flush_input();self.port.flush();rom.sync()
            if self.stage=='backup' and rom.sync_stub_detected: raise ValueError('Expected manual ROM entry, found existing stub')
            if rom.read_reg(ROM.CHIP_DETECT_MAGIC_REG_ADDR)!=ROM.MAGIC_VALUE: raise ValueError('Not the expected classic ESP32')
            if rom.get_secure_boot_enabled() or rom.get_flash_encryption_enabled(): raise PermissionError('Protected flash; stop')
            self.mac=list(rom.read_mac())
            if bytes(self.mac).hex()!=grant['expected_mac']: raise ValueError('Physical board MAC differs from approved role')
            print('Matched ESP32 MAC '+bytes(self.mac).hex()+'; RAM helper only.',flush=True)
            self.esp=rom.run_stub()
            if self.cmds.detect_flash_size(self.esp)!='4MB': raise ValueError('Flash is not 4 MiB; prepare a different backup before proceeding')
            self.esp.WRITE_FLASH_ATTEMPTS=1
            self._original_begin=self.esp.flash_defl_begin;self.esp.flash_defl_begin=self._begin
        except BaseException:self.close();raise

def worker(args,grant,table,segments):
    folder=Path(args.output).resolve();consumed=ROOT/'Results/Hardware_Final/consumed'/(grant['approval_id']+'.json')
    if not consumed.exists() or json.loads(consumed.read_text())!=grant: raise PermissionError('Parent must consume grant')
    g.save(folder/'worker-started',b'one per-board worker\n');device=None
    try:
        deadline=time.monotonic()+min(grant['max_seconds'],grant['expires_utc']-time.time())
        device=Device(grant,deadline)
        # Reuse verified storage, exact-layout comparison, range-bound writes and full readback.
        previous_port=g.PORT
        try:
            g.PORT=args.port
            result=g.perform(args.stage,folder,device,table,segments,args.backup)
        finally:g.PORT=previous_port
        device.close();device=None
        result.update(role=args.role,serial_closed=True,usb_identity=grant['usb_identity'],approval_id=grant['approval_id'],
                      runner_sha256=sha(Path(__file__).read_bytes()),manifest_sha256=MANIFEST_HASH,completed_utc=time.time(),software_reset=False)
        g.record(folder/'receipt.json',result)
    except BaseException as error:
        if device is not None:device.close();device=None
        g.record(folder/'failure.json',dict(stage=args.stage,role=args.role,port=args.port,error=type(error).__name__,detail=str(error),success=False,no_retry=True))
        raise
    finally:
        if device is not None:device.close()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=LIMITS)
    p.add_argument('--role',choices=MACS,required=True);p.add_argument('--port',required=True)
    p.add_argument('--execute',action='store_true');p.add_argument('--approval');p.add_argument('--output');p.add_argument('--backup')
    p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS);args=p.parse_args(argv)
    if args.port != IDENTITIES[args.role]['port']: raise PermissionError('Port does not match confirmed physical role')
    table,segments=package(args.role)
    if not args.execute:
        print(json.dumps(dict(preview=True,hardware_access=False,role=args.role,port=args.port,stage=args.stage,baud=115200,
              max_seconds=LIMITS[args.stage],opens=1,sync_requests=1,sync_timeout_seconds=3,settle_seconds=2,
              software_reset=False,automatic_reconnect=False,expected_mac=MACS[args.role],
              runner_sha256=sha(Path(__file__).read_bytes()),manifest_sha256=MANIFEST_HASH,
              segments=[dict(offset=o,size=len(d),erase_end=o+((len(d)+4095)//4096)*4096,sha256=sha(d)) for o,d in segments] if args.stage=='install' else []),indent=2));return 0
    if not args.approval or not args.output: raise PermissionError('Fresh authority and new output required')
    grant=authority(args.approval,args);folder=Path(args.output).resolve()
    if not folder.is_relative_to(ROOT/'Results/Hardware_Final'): raise ValueError('Output outside hardware evidence folder')
    if args.stage!='backup':
        prior,before=backup_record(args.backup,args.role,args.port)
        if args.stage=='install':
            if not prior.get('rollback_compression_supported'): raise ValueError('Backup restore path not supported')
            g.expected_image(before,table,segments)
    if args.worker:worker(args,grant,table,segments);return 0
    g.vendor_runtime();check_usb(grant)
    consumed=ROOT/'Results/Hardware_Final/consumed';consumed.mkdir(parents=True,exist_ok=True)
    folder.mkdir(parents=True,exist_ok=False);g.record(consumed/(grant['approval_id']+'.json'),grant);g.record(folder/'approval.json',grant)
    command=[sys.executable,'-B','-u',str(Path(__file__).resolve()),args.stage,'--role',args.role,'--port',args.port,'--execute','--worker','--approval',str(Path(args.approval).resolve()),'--output',str(folder)]
    if args.backup:command+=['--backup',str(Path(args.backup).resolve())]
    duration=min(grant['max_seconds'],grant['expires_utc']-time.time())
    with (folder/'operation.log').open('xb') as log:
        try:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=max(.01,duration))
        except subprocess.TimeoutExpired:g.record(folder/'deadline-stop.json',dict(success=False,worker_killed=True,retry=False,timeout_seconds=duration));return 2
    print('Stopped; no further stage/reset/reconnect:',folder);return result.returncode

if __name__=='__main__':raise SystemExit(main())
