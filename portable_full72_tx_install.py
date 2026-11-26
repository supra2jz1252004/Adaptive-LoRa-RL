"""One-shot FULL72 TX app0 installer for the verified 20-Oct-2026 Adaptive-LoRa project.

DEFAULT IS OFFLINE PREVIEW. --execute requires the user's specific TX-flash authorization.
Writes ONLY app0 at 0x10000 if preflight, chip identity, and full-flash MD5 agree
with original verified backup. Always verifies 4MiB readback before normal boot.
One COM3 open/reset, <=5 ROM SYNC, one programming pass, no retry/reconnect/restore.
Only use with the pinned hardware/vendor project from this conversation.
"""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import time
import traceback
import zlib

ROOT = Path(r"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project")
BACKUP_FOLDER = ROOT / 'Results/Portable72_20261020/Physical_Backups/20261020T100515Z'
INSTALL_ROOT = ROOT / 'Results/Portable72_20261020/Physical_Installs'
APP = ROOT / 'Results/Portable72_20261020/Build_TX/Transmitter_Portable.ino.bin'
FLASH_BACKUP = BACKUP_FOLDER / 'TX/TX_full_flash.bin'
RECEIPT = BACKUP_FOLDER / 'TX/receipt.json'
PREFLIGHT = BACKUP_FOLDER / 'COM3_identity.json'
RX_RECEIPT = BACKUP_FOLDER / 'RX/receipt.json'
RX_BACKUP = BACKUP_FOLDER / 'RX/RX_full_flash.bin'
TX_SHA = 'c39e510a477f3de2ae48b7536cd35e07f0aa51c4667f945db08fc49287e5a530'
RX_SHA = '51f3cb5dc5a48dcaeec220702ead5a8ae56185cc60f35eaf0f0fdb08e399f918'
APP_SHA = 'e69a13bc07f020c6a753d9cc189441d61ef5566e0cd8939e4dce60251442d8bb'
APP_OFFSET = 0x10000
APP_PARTITION_BYTES = 0x140000
FLASH_BYTES = 4194304
READ_CHUNK = 256 * 1024
EXPECTED_MAC = '78:1c:3c:b7:9e:90'
PORT = 'COM3'
CHIP_MAGIC = 0xF01D83


def insist(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def open_new(path, data):
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    insist(path.read_bytes() == data, f'Disk readback failed: {path}')


def json_new(path, document):
    open_new(path, (json.dumps(document, indent=2, sort_keys=True) + '\n').encode())


def local_preflight():
    insist(Path.cwd().resolve() == ROOT.resolve(), 'Run from the intended Adaptive-LoRa-Project root')
    insist(ROOT.is_dir() and APP.is_file() and RECEIPT.is_file(), 'Missing project candidate or backup')
    original = FLASH_BACKUP.read_bytes()
    candidate = APP.read_bytes()
    insist(len(original) == FLASH_BYTES and sha(original) == TX_SHA, 'TX recovery backup differs')
    insist(len(candidate) == 289216 and sha(candidate) == APP_SHA, 'TX FULL72 application differs')
    insist(candidate[0] == 0xe9, 'Candidate is not ESP32 image')
    tx_rec = json.loads(RECEIPT.read_text())
    insist(tx_rec.get('success') and tx_rec.get('backup_verified') and tx_rec.get('serial_closed'), 'TX backup receipt not successful')
    insist(tx_rec.get('sha256') == TX_SHA and tx_rec.get('bytes') == FLASH_BYTES, 'TX receipt identity differs')
    insist(tx_rec.get('mac') == EXPECTED_MAC and tx_rec.get('port') == PORT, 'TX backup MAC/port differs')
    insist(tx_rec.get('md5') == hashlib.md5(original).hexdigest() and
           tx_rec.get('device_md5') == tx_rec['md5'], 'TX independent device MD5 evidence missing')
    rx_rec = json.loads(RX_RECEIPT.read_text())
    insist(rx_rec.get('success') and rx_rec.get('backup_verified') and rx_rec.get('serial_closed'), 'RX backup not verified')
    insist(rx_rec.get('sha256') == RX_SHA and sha(RX_BACKUP.read_bytes()) == RX_SHA, 'RX recovery hash differs')
    # The RX board must have completed physical FULL72 installation and readback.
    rx_install = INSTALL_ROOT / 'RX_20261020T105207Z' / 'receipt.json'
    insist(rx_install.is_file(), 'Verified RX FULL72 installation receipt missing')
    installed_rx = json.loads(rx_install.read_text())
    insist(installed_rx.get('success') is True and
           installed_rx.get('flash_verified') is True and
           installed_rx.get('status_verified') is True and
           installed_rx.get('serial_closed') is True and
           installed_rx.get('role') == 'RX' and installed_rx.get('port') == 'COM8' and
           installed_rx.get('profile') == 'PORTABLE_V2_FULL72' and
           installed_rx.get('candidate_sha256') ==
             'fdf7381080b7b5c13b6ad2b5ef2e8ae6d45c31eb5c21a2096332928ef1b4bae1' and
           installed_rx.get('whole_flash_sha256') ==
             '9c3faf1b5d15e3db9fad1d82879dd6272420d04e243fa7712deadd72c74af80c' and
           installed_rx.get('readback_bytes') == FLASH_BYTES and
           any('PORTABLE_V2_FULL72,RX,0,1,' in s.get('raw','')
               for s in installed_rx.get('statuses_after', [])),
           'RX FULL72 result missing or does not match verified successful installation')
    pre = json.loads(PREFLIGHT.read_text())
    insist(pre.get('success') and pre.get('serial_closed') and pre.get('statuses'), 'TX preflight missing')
    s = pre['statuses'][-1]
    insist(s['role']=='TX' and s['profile']=='PORTABLE_V2' and not s['armed'] and s['config']==1,
           'Old transmitter was not confirmed disarmed #1')
    roles = json.loads((BACKUP_FOLDER/'confirmed_roles.json').read_text())
    insist(roles=={'RX':'COM8','TX':'COM3'}, 'Preflight bound to different roles/ports')
    # Earlier offline structural check is checked again, not treated as a write approval.
    sys.path.insert(0, str(ROOT))
    try:
        from verify_full72_preflash import check_board
    except ImportError as error:
        raise ValueError('Missing prior offline preflash verifier') from error
    insist(check_board('TX') and check_board('RX'), 'Structural checks failed')
    # FLASH_WRITE_SIZE is 16 KiB; last ESP32 block must be completely filled.
    # Padding to 18 full blocks erases 72 whole 4 KiB sectors in app0.
    erase_len = ((len(candidate)+16383)//16384)*16384
    insist(erase_len == 294912 and APP_OFFSET+erase_len < APP_OFFSET+APP_PARTITION_BYTES,
           'Wrong erase boundary: risk to other partitions')
    planned = candidate + b'\xff'*(erase_len-len(candidate))
    expected = original[:APP_OFFSET] + planned + original[APP_OFFSET+erase_len:]
    insist(len(expected)==FLASH_BYTES, 'Predicted image wrong size')
    insist(expected[:APP_OFFSET]==original[:APP_OFFSET] and
           expected[APP_OFFSET+erase_len:]==original[APP_OFFSET+erase_len:], 'Non-app flash modified')
    return dict(original=original, candidate=candidate, planned=planned, expected=expected,
                prior=pre, old_md5=hashlib.md5(original).hexdigest(),
                new_md5=hashlib.md5(expected).hexdigest())


def verify_read_range(payload, next_range, sector_size):
    insist(next_range is not None, 'Unplanned flash read')
    off, length = next_range
    insist(payload == struct.pack('<IIII', off, length, sector_size, 64), 'Unexpected flash-read range')


def verify_write_begin(payload, size, block_size, offset):
    insist(len(payload)>=16, 'Missing write/erase parameters')
    erase_len, nblocks, actual_block, actual_offset = struct.unpack_from('<IIII', payload)
    insist(actual_offset == offset and erase_len == size and actual_block == block_size and
           nblocks == (size+block_size-1)//block_size, 'Write may erase outside selected app0 sectors')


def verify_write_block(payload, expected, block_size, next_seq):
    insist(len(payload)>=16, 'Invalid flash block')
    data_len, seq, zero1, zero2 = struct.unpack_from('<IIII', payload)
    insist(data_len == block_size and seq == next_seq and zero1==0 and zero2==0,
           'Unexpected block size/sequence')
    chunk = payload[16:]
    insist(len(chunk)==data_len and chunk == expected[seq*block_size:(seq+1)*block_size],
           'Unplanned flash data')


def sync_bounded(rom, FatalError, result):
    for attempt in range(1, 6):
        rom.flush_input()
        try:
            rom.sync()
            return attempt
        except FatalError as e:
            if 'No serial data received' not in str(e) or attempt == 5:
                raise
            print(f'SYNC {attempt}/5 unanswered; next bounded handshake request', flush=True)
            time.sleep(.05)


def valid_status(line):
    try:
        if not line.startswith(b'P2,'):
            return None
        body, raw_crc = line.rsplit(b',', 1)
        insist(zlib.crc32(body) == int(raw_crc,16), 'CRC mismatch in startup status')
        words=body.decode('ascii').split(',')
        if len(words)>=8 and words[3]=='STATUS':
            insist(words[4:8] == ['PORTABLE_V2_FULL72','TX','0','1'], 'Unexpected FULL72 TX startup status')
            return {'raw':line.decode('ascii'),'boot':words[2]}
    except (ValueError, IndexError, UnicodeDecodeError):
        raise
    return None


def worker(out):
    v=local_preflight()
    result = dict(success=False, role='TX', port=PORT, profile='PORTABLE_V2_FULL72',
                  flash_verified=False, status_verified=False, serial_closed=False,
                  flash_writes=0, flash_begins=0, flash_ends=0, erase_flash_commands=0,
                  sync_requests=0, opens=0, resets_to_bootloader=0, resets_to_normal=0,
                  reconnects=0, retries=0, intended_offset=APP_OFFSET,
                  candidate_sha256=APP_SHA, backup_sha256=TX_SHA)
    start=time.monotonic()
    deadline=start+1180
    commands=Counter()
    from importlib import import_module
    sys.path.insert(0, str(ROOT/'Tools/Hardware'))
    guard=import_module('rx_flash_guard')
    serial,loader,cmds,ROM,ClassicReset=guard.vendor_runtime()
    from esptool.reset import HardReset
    from esptool.util import flash_size_bytes,FatalError
    from serial.tools.list_ports import comports
    existing=next((x for x in comports() if x.device == PORT),None)
    insist(existing is not None, 'COM3 absent')
    meta = v['prior']['metadata']
    insist(dict(port=existing.device,vid=existing.vid,pid=existing.pid,
                serial=existing.serial_number,location=existing.location)==meta,
           'USB connection changed; do not flash')
    def check():
        if time.monotonic()>=deadline:
            raise TimeoutError('Installation deadline')
    class OnceSerial(serial.Serial):
        def open(self):
            check()
            if result['opens']!=0 or self.port!=PORT:
                raise PermissionError('Additional USB connection not allowed')
            result['opens']+=1
            super().open()
        def read(self,size=1):
            check()
            return super().read(size)
        def write(self,data):
            check()
            count=super().write(data)
            insist(count==len(data),'Short serial write')
            return count
    port=OnceSerial(port=None,baudrate=115200,bytesize=8,parity='N',stopbits=1,
                    timeout=.1,write_timeout=3,rtscts=False,dsrdtr=False)
    port.dtr=False;port.rts=False;port.port=PORT
    original_cmd=loader.ESPLoader.command
    allowed={None,0x05,0x06,0x07,0x08,0x09,0x0A,0x0B,0x0D,0x13,0xD2,0x02,0x03,0x04}
    phase=['preflight']; next_read=[None]; written_blocks=[0]; write_started=[False]
    def guarded_cmd(self,op=None,*args,**kwargs):
        check()
        insist(op in allowed, f'Forbidden flash/ROM command {op}')
        data=kwargs.get('data',args[0] if args else b'')
        if op==0x08:
            insist(result['sync_requests']<5,'More than five SYNC forbidden')
            result['sync_requests']+=1
        if op==0x02:
            insist(phase[0]=='writing' and not write_started[0], 'Unplanned second flash erase')
            verify_write_begin(data,len(v['planned']),self.FLASH_WRITE_SIZE,APP_OFFSET)
            write_started[0]=True
            result['flash_begins']+=1
        if op==0x03:
            insist(phase[0]=='writing' and write_started[0], 'Unplanned flash block')
            verify_write_block(data,v['planned'],self.FLASH_WRITE_SIZE,written_blocks[0])
            written_blocks[0]+=1
            result['flash_writes']+=1
        if op==0x04:
            insist(phase[0]=='writing' and write_started[0] and
                   written_blocks[0]==len(v['planned'])//self.FLASH_WRITE_SIZE,
                   'Flash finish before planned blocks')
            insist(result['flash_ends']==0 and data==struct.pack('<I',1),
                   'Reboot or repeat FLASH_END forbidden')
            result['flash_ends']+=1
        if op==0xD2:
            insist(phase[0]=='verify', 'Flash read outside verification stage')
            verify_read_range(data,next_read[0],self.FLASH_SECTOR_SIZE)
            next_read[0]=None
        if op==0x13:
            insist(phase[0] in ('preflight','verify'), 'Flash digest during write stage')
        name=next((k for k,val in self.ESP_CMDS.items() if val==op),'RESPONSE')
        commands[name]+=1
        return original_cmd(self,op,*args,**kwargs)
    def strict_mem_finish(self,entrypoint=0):
        insist(entrypoint!=0, 'Unapproved RAM entrypoint')
        return self.check_command('start RAM helper',self.ESP_CMDS['MEM_END'],
                                  data=struct.pack('<II',0,entrypoint),timeout=3)
    loader.ESPLoader.command=guarded_cmd
    loader.ESPLoader.mem_finish=strict_mem_finish
    loader.ESPLoader.get_usb_vid_pid=lambda self:(None,None)
    loader.WRITE_BLOCK_ATTEMPTS=1
    loader.ESPLoader.WRITE_FLASH_ATTEMPTS=1
    loader.SYNC_TIMEOUT=3
    try:
        print('TX COM3: one bounded app0-only installation; no RX or RF commands',flush=True)
        port.open()
        rom=ROM(port,baud=115200)
        result['resets_to_bootloader']+=1
        ClassicReset(port,reset_delay=.05,flow_control=False).reset()
        settle=time.monotonic()+.3
        boot=bytearray()
        while time.monotonic()<settle:
            boot.extend(port.read(1024))
        open_new(out/'bootloader_startup.bin',bytes(boot))
        result['successful_sync_attempt']=sync_bounded(rom,FatalError,result)
        insist(not rom.sync_stub_detected, 'Expected original ROM loader')
        insist(rom.read_reg(rom.CHIP_DETECT_MAGIC_REG_ADDR)==ROM.MAGIC_VALUE==CHIP_MAGIC, 'Not expected ESP32 chip')
        insist(not rom.get_secure_boot_enabled() and not rom.get_flash_encryption_enabled()
               and not rom.secure_download_mode, 'Security mode prevents this installation')
        mac=':'.join(f'{b:02x}' for b in rom.read_mac())
        insist(mac==EXPECTED_MAC,'Unexpected chip MAC; refusing to flash')
        esp=rom.run_stub()
        insist(flash_size_bytes(cmds.detect_flash_size(esp))==FLASH_BYTES,'Flash capacity changed')
        insist(esp.flash_id()==0x16405e,'Unexpected SPI flash identity')
        esp.flash_set_parameters(FLASH_BYTES)
        actual_before=esp.flash_md5sum(0,FLASH_BYTES).lower()
        insist(actual_before==v['old_md5'],'Live flash changed since original backup; refusing to flash')
        print('LIVE PREFLASH CHECK PASS: TX MAC, JEDEC, capacity, entire 4MiB digest match backed-up device',flush=True)
        phase[0]='writing'
        nblocks=esp.flash_begin(len(v['planned']),APP_OFFSET)
        insist(nblocks==len(v['planned'])//esp.FLASH_WRITE_SIZE, 'Unexpected number of flash blocks')
        for seq in range(nblocks):
            check()
            block=v['planned'][seq*esp.FLASH_WRITE_SIZE:(seq+1)*esp.FLASH_WRITE_SIZE]
            esp.flash_block(block,seq)
            if seq==nblocks-1 or (seq+1)%8==0:
                print(f'TX app0 written {seq+1}/{nblocks} blocks',flush=True)
        esp.flash_finish(reboot=False)
        insist(result['flash_ends']==1,'No flash-finish confirmation')
        phase[0]='verify'
        digest=hashlib.md5(); new_sha=hashlib.sha256(); read_bytes=0
        for offset in range(0,FLASH_BYTES,READ_CHUNK):
            check()
            length=min(READ_CHUNK,FLASH_BYTES-offset)
            next_read[0]=(offset,length)
            actual=esp.read_flash(offset,length)
            insist(next_read[0] is None and len(actual)==length, 'Readback invalid length')
            insist(actual==v['expected'][offset:offset+length],f'Readback mismatch at 0x{offset:X}')
            digest.update(actual);new_sha.update(actual);read_bytes+=length
            print(f'TX verified full flash {read_bytes}/{FLASH_BYTES} bytes',flush=True)
        insist(digest.hexdigest()==v['new_md5'] and
               esp.flash_md5sum(0,FLASH_BYTES).lower()==v['new_md5'],
               'Full-flash TX device digest differs after write')
        result.update(flash_verified=True,whole_flash_sha256=new_sha.hexdigest(),
                      whole_flash_md5=v['new_md5'],readback_bytes=read_bytes)
        print('FULL FLASH READBACK PASS: only TX app0 sectors changed',flush=True)
        port.dtr=False
        result['resets_to_normal']+=1
        HardReset(port,uses_usb=False,flow_control=False).reset()
        phase[0]='boot'
        port.timeout=.1
        status=[]; boot_output=bytearray(); lines=b''
        t=time.monotonic()
        while time.monotonic()-t<12:
            item=port.read(1024)
            boot_output.extend(item)
            if len(boot_output)>65536:
                raise ValueError('Startup output exceeded 64KB')
            lines+=item
            while b'\n' in lines:
                one,_,lines=lines.partition(b'\n');one=one.rstrip(b'\r')
                parsed=valid_status(one)
                if parsed:
                    status.append(parsed)
                upper=one.upper()
                if any(term in upper for term in (b'PANIC',b'GURU MEDITATION',b'BROWNOUT',b'RADIO INIT FAIL',b'REGISTER MISMATCH')):
                    raise ValueError('Startup reported an error: '+one[:120].decode(errors='replace'))
            if not status and time.monotonic()-t>4 and not result.get('status_queries'):
                result['status_queries']=1
                port.write(b'STATUS\n')  # USB UART only; no RF commands.
        open_new(out/'normal_boot.bin',bytes(boot_output))
        insist(status and len({s['boot'] for s in status})==1,'No stable disarmed FULL72 TX status')
        result.update(status_verified=True,statuses_after=status,success=True)
    except BaseException as error:
        result.update(error=f'{type(error).__name__}: {error}',traceback=traceback.format_exc())
        print(result['traceback'],flush=True)
    finally:
        port.close()
        result.update(serial_closed=not port.is_open,command_counts=dict(commands),
                      elapsed_seconds=time.monotonic()-start)
        json_new(out/'receipt.json',result)
        print('RESULT',json.dumps(result),flush=True)
    return 0 if result['success'] else 1


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--execute',action='store_true')
    ap.add_argument('--approval-reference',default='')
    ap.add_argument('--worker',type=Path)
    args=ap.parse_args()
    if args.worker:
        insist(args.worker.parent.resolve() == INSTALL_ROOT.resolve() and
               args.worker.name.startswith('TX_') and
               (args.worker/'operation.json').is_file() and
               (args.worker/'install_runner.py').is_file() and
               sha((args.worker/'install_runner.py').read_bytes()) == sha(Path(__file__).read_bytes()),
               'Unapproved worker path or runner mismatch')
        return worker(args.worker)
    try:
        v=local_preflight()
    except Exception as e:
        print('STOP - OFFLINE CHECK:',type(e).__name__,str(e))
        return 1
    print('OFFLINE TX INSTALLATION PREVIEW PASS')
    print('TX COM3 MAC',EXPECTED_MAC,'app0 offset',hex(APP_OFFSET),'binary bytes',len(v['candidate']))
    print('Write/erase bytes',len(v['planned']),'range [0x10000,0x58000); entire 4MiB verify afterwards')
    print('Original TX full flash MD5:',v['old_md5'])
    print('Candidate SHA256:',APP_SHA)
    print('Predicted post-flash SHA256:',sha(v['expected']))
    print('No COM port touched in preview; no RX or TX hardware flash writes')
    if not args.execute:
        return 0
    insist(args.approval_reference.strip() in ('APPROVE TX FLASH', 'Ok go on'), 'Specific TX approval missing')
    INSTALL_ROOT.mkdir(parents=True,exist_ok=True)
    out=INSTALL_ROOT / ('TX_'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime()))
    out.mkdir(exist_ok=False)
    json_new(out/'operation.json',dict(operation='TX-FULL72-app-only',port=PORT,
       approved_reference=args.approval_reference,worker_script_sha256=sha(Path(__file__).read_bytes()),
       source_backup_sha256=TX_SHA,source_candidate_sha256=APP_SHA,
       predicted_new_flash_sha256=sha(v['expected']),write_offset=APP_OFFSET,
       erase_bytes=len(v['planned']),write_full_chip=False,flash_bootloader=False,
       flash_partition_table=False,flash_otadata=False,flash_nvs=False,rf_authorized=False,
       max_seconds=1200,auto_retry=False))
    open_new(out/'install_runner.py',Path(__file__).read_bytes())
    print('EVIDENCE',out,flush=True)
    with (out/'operation.log').open('xb') as log:
        process=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),
                                  '--worker',str(out)],stdout=log,stderr=subprocess.STDOUT)
        try:
            exitcode=process.wait(timeout=1200)
        except subprocess.TimeoutExpired:
            process.kill();process.wait()
            json_new(out/'timeout.json',dict(error='1200 second maximum exceeded; no retries or reset',
                                             may_have_modified_app=True))
            exitcode=1
    print((out/'operation.log').read_text(errors='replace'),flush=True)
    return exitcode

if __name__=='__main__':
    raise SystemExit(main())
