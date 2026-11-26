"""RX-only guarded installer. Preview by default; human receipts are created separately.

Installed esptool is never invoked or edited. The pinned local library is adapted
IN MEMORY: one open, one reset/sync attempt, one block/image attempt. A parent
deadline terminates a stuck worker. Closing never runs/reset-boots the application.
"""
from pathlib import Path
import argparse, hashlib, json, os, struct, subprocess, sys, time, zlib

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PORT='COM12'
SIZE=0x400000
LIMITS={'backup':900,'install':1200,'restore':1200}
FIRMWARE=ROOT/'Firmware/Final_Demo_1_0_1'
PLAN=HERE/'rx_install_plan.json'

def sha(data): return hashlib.sha256(data).hexdigest()
def save(path, data):
    path=Path(path)
    with path.open('xb') as f: f.write(data);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=data: raise RuntimeError('Disk readback mismatch')
def record(path, doc): save(path, (json.dumps(doc,indent=2)+'\n').encode())

def partition_table(data):
    if len(data)<0xC00: raise ValueError('Short partition table')
    entries=[];md5_found=False
    for offset in range(0,0xC00,32):
        block=data[offset:offset+32]
        if block[:2]==b'\xff\xff': break
        if block[:2]==b'\xeb\xeb':
            if block[16:]!=hashlib.md5(data[:offset]).digest(): raise ValueError('Partition MD5 mismatch')
            md5_found=True;break
        magic,kind,subtype,start,length,label,flags=struct.unpack('<HBBII16sI',block)
        if magic!=0x50AA or not length or start<0x9000 or start+length>SIZE or flags:
            raise ValueError('Unsupported partition entry')
        if any(start<e['offset']+e['size'] and e['offset']<start+length for e in entries): raise ValueError('Overlapping partitions')
        entries.append(dict(name=label.split(b'\0')[0].decode('ascii'),type=kind,subtype=subtype,offset=start,size=length,flags=flags))
    if not md5_found or not entries: raise ValueError('Partition integrity metadata missing')
    return entries

def package():
    plan=json.loads(PLAN.read_text())
    if sha(Path(__file__).read_bytes())!=plan['guard_sha256'] or sha((HERE/'vendor_manifest.json').read_bytes())!=plan['vendor_manifest_sha256'] or sha((HERE/'guard-esptool.cfg').read_bytes())!=plan['config_sha256']: raise ValueError('Execution tool differs from reviewed plan')
    if plan['flash_size']!=SIZE or plan['port']!=PORT: raise ValueError('Unexpected deployment scope')
    if sha((FIRMWARE/'manifest.json').read_bytes())!=plan['firmware_manifest_sha256']: raise ValueError('Firmware manifest changed')
    table=(FIRMWARE/'Builds/RX/RX.ino.partitions.bin').read_bytes()
    if sha(table)!=plan['partition_sha256'] or partition_table(table)!=plan['partitions']: raise ValueError('Partition plan mismatch')
    segments=[]
    for item in plan['segments']:
        data=(FIRMWARE/item['file']).read_bytes()
        if len(data)!=item['size'] or sha(data)!=item['sha256']: raise ValueError('Image changed')
        start=item['offset'];end=start+((len(data)+4095)//4096)*4096
        if start%4096 or end!=item['erase_end'] or end>SIZE: raise ValueError('Invalid erase bounds')
        if any(start<b and a<end for a,b in ((0x8000,0x9000),(0x9000,0xE000))): raise ValueError('Partition/NVS overlap')
        if any(start<old_start+((len(old_data)+4095)//4096)*4096 and old_start<end for old_start,old_data in segments): raise ValueError('Segment overlap')
        segments.append((start,data))
    if [s for s,_ in segments]!=[0x1000,0xE000,0x10000]: raise ValueError('Unexpected segment selection')
    ota=segments[1][1]
    if len(ota)!=8192 or struct.unpack_from('<I',ota,0)[0]!=1 or struct.unpack_from('<I',ota,28)[0]!=zlib.crc32(ota[:4],0xffffffff): raise ValueError('OTA selection does not select app0 with valid CRC')
    return plan,table,segments

def expected_image(before,table,segments):
    if len(before)!=SIZE or before[0x8000:0x8000+len(table)]!=table: raise ValueError('Current partition table is incompatible; no write permitted')
    partition_table(before[0x8000:0x9000])
    after=bytearray(before)
    for start,data in segments:
        end=start+((len(data)+4095)//4096)*4096
        after[start:end]=b'\xff'*(end-start);after[start:start+len(data)]=data
    if after[0x8000:0xE000]!=before[0x8000:0xE000]: raise ValueError('NVS/table preservation failed')
    return bytes(after)

def backup_record(path):
    path=Path(path).resolve();r=json.loads(path.read_text())
    if r.get('stage')!='backup' or r.get('success') is not True or r.get('backup_verified') is not True or r.get('serial_closed') is not True or r.get('port')!=PORT:
        raise ValueError('Successful Approval A receipt required')
    data=(path.parent/'full_flash.bin').read_bytes()
    if len(data)!=SIZE or sha(data)!=r['backup_sha256'] or hashlib.md5(data).hexdigest()!=r['backup_md5']: raise ValueError('Backup damaged')
    return r,data

def authority(path,stage,backup=None,now=None):
    doc=json.loads(Path(path).read_text());now=time.time() if now is None else now
    expected={'schema','approval_id','stage','port','baud','expires_utc','max_seconds','operator_approved','physical_checks_confirmed','reset_to_bootloader','plan_sha256','backup_receipt_sha256'}
    if set(doc)!=expected or doc['schema']!='rx-flash-approval-1' or doc['stage']!=stage or doc['port']!=PORT or doc['baud']!=115200:
        raise PermissionError('Wrong approval scope')
    if doc['operator_approved'] is not True or doc['physical_checks_confirmed'] is not True: raise PermissionError('Fresh human confirmation required')
    if not isinstance(doc['approval_id'],str) or not doc['approval_id'].isalnum() or not 8<=len(doc['approval_id'])<=80: raise PermissionError('Invalid approval identity')
    if type(doc['expires_utc']) not in (int,float) or not now<doc['expires_utc']<=now+86400 or type(doc['max_seconds']) is not int or not 0<doc['max_seconds']<=LIMITS[stage]: raise PermissionError('Expired/unbounded authority')
    if doc['reset_to_bootloader'] is not (stage=='backup'): raise PermissionError('Reset scope mismatch')
    if doc['plan_sha256']!=sha(PLAN.read_bytes()): raise PermissionError('Approval is for another build/plan')
    expected_backup=sha(Path(backup).read_bytes()) if backup else None
    if doc['backup_receipt_sha256']!=expected_backup or (stage!='backup' and backup is None): raise PermissionError('Approval B/restore must bind successful A')
    return doc

def vendor_runtime():
    manifest=json.loads((HERE/'vendor_manifest.json').read_text())
    vendor=HERE/'vendor'
    for name,digest in manifest['files'].items():
        if sha((vendor/name).read_bytes())!=digest: raise RuntimeError('Vendor integrity mismatch: '+name)
    actual={p.relative_to(vendor).as_posix() for p in vendor.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc'}
    if actual!=set(manifest['files']): raise RuntimeError('Unexpected vendor files')
    # Ignore user/global esptool.cfg. No changes to that file or installed tools.
    os.environ['ESPTOOL_CFGFILE']=str(HERE/'guard-esptool.cfg')
    sys.path.insert(0,str(vendor));sys.dont_write_bytecode=True
    import esptool,serial
    from esptool import loader,cmds
    from esptool.targets.esp32 import ESP32ROM
    from esptool.reset import ClassicReset
    if esptool.__version__!='5.3.1' or not Path(esptool.__file__).resolve().is_relative_to(vendor): raise RuntimeError('Wrong esptool runtime')
    return serial,loader,cmds,ESP32ROM,ClassicReset

def restrict_library(loader):
    loader.WRITE_BLOCK_ATTEMPTS=1
    loader.DEFAULT_CONNECT_ATTEMPTS=1
    loader.ESPLoader.WRITE_FLASH_ATTEMPTS=1
    # The stock connection has five SYNC transmissions even with attempts=1.
    # Replace only this in-process method; its source file remains unmodified.
    def once(self,reset_strategy,mode='default-reset'):
        if getattr(self,'_guard_sync_attempted',False): raise RuntimeError('SYNC retry forbidden')
        self._guard_sync_attempted=True
        if mode not in ('default-reset','no-reset'): raise RuntimeError('Unexpected reset mode')
        if mode=='default-reset':
            self._port.reset_input_buffer();reset_strategy()
            self._port.read(self._port.in_waiting)
        self.flush_input();self._port.flush();self.sync()
        return None
    loader.ESPLoader._connect_attempt=once
    # Metadata enumeration in stock get_usb_vid_pid would inspect other ports.
    loader.ESPLoader.get_usb_vid_pid=lambda self:(None,None)

def one_open_class(base):
    class OneOpen(base):
        opens=0
        def open(port):
            if port.port!=PORT or port.opens: raise PermissionError('Port/reopen forbidden')
            port.opens+=1;return super().open()
    return OneOpen

class Device:
    """Constructed ONLY in the explicitly authorized child, never for previews/tests."""
    def __init__(self,stage,deadline):
        serial,loader,self.cmds,ROM,ClassicReset=vendor_runtime();restrict_library(loader)
        self.stage=stage;self.deadline=deadline;self.port=None;self.esp=None;self.starts=set()
        OneOpen=one_open_class(serial.Serial)
        self.port=OneOpen(port=None,baudrate=115200,bytesize=8,parity='N',stopbits=1,timeout=3,write_timeout=10,rtscts=False,dsrdtr=False)
        self.port.dtr=False;self.port.rts=False;self.port.port=PORT
        try:
            self.port.open()
            rom=ROM(self.port)
            # Call reset() directly: ResetStrategy.__call__ has its own retry loop.
            rom._construct_reset_strategy_sequence=lambda mode:(ClassicReset(self.port,0.05,False).reset,)
            rom.connect(mode='default-reset' if stage=='backup' else 'no-reset',attempts=1)
            if rom.secure_download_mode or rom.get_secure_boot_enabled() or rom.get_flash_encryption_enabled(): raise PermissionError('Secure/encrypted device requires a different recovery plan')
            self.mac=list(rom.read_mac())
            self.esp=rom.run_stub()  # RAM-only helper, not application firmware.
            if self.cmds.detect_flash_size(self.esp)!='4MB': raise ValueError('Expected 4 MiB flash; stop')
            self.esp.WRITE_FLASH_ATTEMPTS=1
            self._original_begin=self.esp.flash_defl_begin
            self.esp.flash_defl_begin=self._begin
        except BaseException:
            self.close();raise
    def _begin(self,size,compressed_size,offset,**kw):
        self.check()
        if self.stage=='backup' or (offset,size) not in self.allowed or offset in self.starts: raise PermissionError('Flash range/retry forbidden')
        self.starts.add(offset)
        return self._original_begin(size,compressed_size,offset,**kw)
    def check(self):
        if time.monotonic()>=self.deadline: raise TimeoutError('Approved deadline elapsed')
    def md5(self): self.check();return self.esp.flash_md5sum(0,SIZE)
    def read(self): self.check();return self.cmds.read_flash(self.esp,0,SIZE,no_progress=True)
    def write(self,segments):
        if self.stage=='backup': raise PermissionError('Approval A cannot write flash')
        self.check();self.allowed={(offset,(len(data)+3)//4*4) for offset,data in segments}
        # All package images compress; reject an uncompressed fallback as well.
        import zlib
        if any(len(zlib.compress(data,9))>=len(data) for _,data in segments): raise ValueError('Unexpected incompressible segment')
        self.esp.flash_begin=lambda *a,**k:(_ for _ in ()).throw(PermissionError('Uncompressed/implicit erase forbidden'))
        self.cmds.write_flash(self.esp,segments,flash_freq='keep',flash_mode='keep',flash_size='keep',compress=True,
                              erase_all=False,force=False,no_progress=True,skip_flashed=False,diff_with=[])
    def close(self):
        # No reset/run/flash_finish here, including on failures. Leave resident stub.
        if self.port is not None and self.port.is_open:self.port.close()

def perform(stage,folder,device,table,segments,backup=None):
    r=dict(stage=stage,port=PORT,baud=115200,mac=device.mac,success=False,application_booted=False,
           intentional_rf=False,automatic_reconnect=False)
    if stage=='backup':
        data=device.read()
        if len(data)!=SIZE: raise ValueError('Incomplete full-flash backup')
        save(folder/'full_flash.bin',data)
        if hashlib.md5(data).hexdigest()!=device.md5(): raise ValueError('Backup/device digest mismatch')
        r.update(backup_verified=True,backup_sha256=sha(data),backup_md5=hashlib.md5(data).hexdigest(),size=len(data),
                 rollback_compression_supported=len(zlib.compress(data,9))<len(data))
        try:
            r['partitions']=partition_table(data[0x8000:0x9000])
            expected=expected_image(data,table,segments)
            r['segmented_install_compatible']=True;r['expected_installed_sha256']=sha(expected)
        except ValueError as e:r['segmented_install_compatible']=False;r['layout_error']=str(e)
    else:
        prior,before=backup_record(backup)
        if device.mac!=prior['mac']: raise ValueError('Board MAC differs from Approval A')
        if stage=='install':
            if prior.get('rollback_compression_supported') is not True: raise ValueError('Current bounded restore path cannot restore this backup; stop before install')
            expected=expected_image(before,table,segments)
            if device.md5()!=prior['backup_md5']: raise ValueError('Flash changed since backup; no write')
            payloads=segments
        else:expected=before;payloads=[(0,before)]
        device.write(payloads)
        after=device.read();save(folder/'full_flash_after.bin',after)
        if after!=expected: raise ValueError('Full readback mismatch; stop without retry/rollback')
        if device.md5()!=hashlib.md5(after).hexdigest(): raise ValueError('Readback/device digest mismatch')
        r.update(readback_sha256=sha(after),backup_sha256=sha(before),nvs_preserved=after[0x9000:0xE000]==before[0x9000:0xE000],
                 partition_table_preserved=after[0x8000:0x9000]==before[0x8000:0x9000],written_segments=[{'offset':o,'size':len(d),'sha256':sha(d)} for o,d in payloads])
    r['success']=True
    return r

def worker(args):
    # Even a direct child invocation must pass an unexpired approval and consumed receipt.
    plan,table,segments=package();grant=authority(args.approval,args.stage,args.backup)
    folder=Path(args.output).resolve()
    consumed=ROOT/'Results/Hardware_Final/consumed'/f"{grant['approval_id']}.json"
    if not consumed.exists() or json.loads(consumed.read_text())!=grant: raise PermissionError('Parent must consume approval first')
    save(folder/'worker-started',b'one worker only\n')
    deadline=min(time.monotonic()+grant['max_seconds'],time.monotonic()+grant['expires_utc']-time.time())
    device=None
    try:
        device=Device(args.stage,deadline)
        result=perform(args.stage,folder,device,table,segments,args.backup)
        device.close();device=None
        result.update(approval_id=grant['approval_id'],plan_sha256=sha(PLAN.read_bytes()),completed_utc=time.time(),serial_closed=True)
        record(folder/'receipt.json',result)
    except BaseException as e:
        record(folder/'failure.json',dict(stage=args.stage,error=type(e).__name__,detail=str(e),success=False,no_retry=True))
        raise
    finally:
        if device is not None:device.close()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=LIMITS)
    p.add_argument('--approval');p.add_argument('--output');p.add_argument('--backup');p.add_argument('--execute',action='store_true');p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=p.parse_args(argv);plan,table,segments=package()
    if not args.execute:
        print(json.dumps(dict(preview=True,hardware_access=False,stage=args.stage,port=PORT,baud=115200,max_seconds=LIMITS[args.stage],
            serial_open_attempts=1,sync_transmissions=1,block_attempts=1,image_attempts=1,automatic_reconnect=False,
            plan_sha256=sha(PLAN.read_bytes()),segments=plan['segments'] if args.stage=='install' else [],
            backup_required=args.stage!='backup'),indent=2));return 0
    if not args.approval or not args.output:raise PermissionError('Explicit approval file and new output directory required')
    grant=authority(args.approval,args.stage,args.backup)
    if args.stage!='backup':
        prior,before=backup_record(args.backup)
        if args.stage=='install':expected_image(before,table,segments)
    if args.worker:worker(args);return 0
    folder=Path(args.output).resolve()
    if not folder.is_relative_to(ROOT/'Results/Hardware_Final'):raise ValueError('Output must be within project Results/Hardware_Final')
    # All checks and authority consumption occur before any device API.
    vendor_runtime()
    consumed=ROOT/'Results/Hardware_Final/consumed';consumed.mkdir(parents=True,exist_ok=True)
    folder.mkdir(parents=True,exist_ok=False)
    record(consumed/f"{grant['approval_id']}.json",grant)
    record(folder/'approval.json',grant)
    command=[sys.executable,'-B',str(Path(__file__).resolve()),args.stage,'--execute','--worker','--approval',str(Path(args.approval).resolve()),'--output',str(folder)]
    if args.backup:command+=['--backup',str(Path(args.backup).resolve())]
    duration=min(grant['max_seconds'],grant['expires_utc']-time.time())
    with (folder/'operation.log').open('xb') as log:
        try:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,timeout=max(.01,duration))
        except subprocess.TimeoutExpired:
            record(folder/'deadline-stop.json',dict(success=False,timeout_seconds=duration,worker_killed=True,retry=False));return 2
    print('Stopped; no reconnect, boot or further stage. Records:',folder)
    return result.returncode

if __name__=='__main__':raise SystemExit(main())
