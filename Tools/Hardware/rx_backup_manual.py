"""Approval A2 only: manually entered ROM, one open/SYNC, no flash programming."""
from pathlib import Path
import argparse
import importlib.util
import json
import subprocess
import sys
import time
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE_HASH = 'e2f6907810a6a3879a415cc7f3f4aa8c47f1883c96ee251862fc8146cb6c2ee9'
PLAN_HASH = 'd97197d4699601821e2fe5c7e756a7a37d7ea08838d0ca2124399dadea021314'
import hashlib
sha = lambda data: hashlib.sha256(data).hexdigest()
if sha((HERE / 'rx_flash_guard.py').read_bytes()) != BASE_HASH:
    raise RuntimeError('Reviewed base guard changed')
spec = importlib.util.spec_from_file_location('rx_backup_verified_base', HERE / 'rx_flash_guard.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
SETTLE_SECONDS = 2
SYNC_SECONDS = 3

def package():
    if sha(g.PLAN.read_bytes()) != PLAN_HASH:
        raise RuntimeError('Reviewed base plan changed')
    return g.package()

def authority(path, now=None):
    doc = json.loads(Path(path).read_text())
    now = time.time() if now is None else now
    fields = {'schema', 'approval_id', 'stage', 'port', 'baud', 'expires_utc', 'max_seconds',
              'operator_approved', 'physical_checks_confirmed', 'manual_boot_confirmed',
              'reset_to_bootloader', 'runner_sha256', 'base_plan_sha256'}
    if set(doc) != fields or doc['schema'] != 'rx-manual-backup-1':
        raise PermissionError('Fresh manual-backup approval required')
    if (doc['stage'], doc['port'], doc['baud']) != ('backup', 'COM12', 115200):
        raise PermissionError('Backup on COM12 only')
    if any(doc[key] is not True for key in ('operator_approved', 'physical_checks_confirmed', 'manual_boot_confirmed')) or doc['reset_to_bootloader'] is not False:
        raise PermissionError('Manual entry must be confirmed; software reset forbidden')
    if not isinstance(doc['approval_id'], str) or not doc['approval_id'].isalnum() or not 8 <= len(doc['approval_id']) <= 80:
        raise PermissionError('Invalid approval ID')
    if type(doc['max_seconds']) is not int or not 0 < doc['max_seconds'] <= 900 or type(doc['expires_utc']) not in (int, float) or not now < doc['expires_utc'] <= now + 86400:
        raise PermissionError('Expired or unbounded approval')
    if doc['runner_sha256'] != sha(Path(__file__).read_bytes()) or doc['base_plan_sha256'] != PLAN_HASH:
        raise PermissionError('Approval does not match reviewed software')
    return doc

def restrict_runtime(loader):
    """In-memory only. Protect protocol layer as well as the backup-only CLI."""
    g.restrict_library(loader)
    loader.SYNC_TIMEOUT = SYNC_SECONDS
    original = loader.ESPLoader.command
    if getattr(original, '_manual_backup_guard', False):
        return
    allowed = {None, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0D, 0x13, 0xD2}
    def command(self, op=None, *args, **kwargs):
        if op not in allowed:
            raise PermissionError('Command outside RAM-helper/flash-read scope')
        return original(self, op, *args, **kwargs)
    command._manual_backup_guard = True
    loader.ESPLoader.command = command
    # Stock ROM mem_finish suppresses FatalError. A2 must stop on the first error.
    def mem_finish(self, entrypoint=0):
        if not entrypoint:
            raise PermissionError('Application boot forbidden')
        return self.check_command('start RAM reader', self.ESP_CMDS['MEM_END'],
                                  data=struct.pack('<II', 0, entrypoint), timeout=3)
    loader.ESPLoader.mem_finish = mem_finish

def synchronize(rom):
    if getattr(rom, '_manual_sync_attempted', False):
        raise PermissionError('Second synchronization forbidden')
    rom._manual_sync_attempted = True
    time.sleep(SETTLE_SECONDS)
    rom.flush_input()
    rom._port.flush()
    rom.sync()  # One request; stock sync consumes its eight response packets.
    if rom.sync_stub_detected:
        raise RuntimeError('Expected manually entered ROM; found existing RAM stub')
    # ESP32 uses this magic register. Avoid connect() fallback/probing/retry paths.
    if rom.read_reg(rom.CHIP_DETECT_MAGIC_REG_ADDR) != rom.MAGIC_VALUE:
        raise RuntimeError('Chip is not the expected ESP32')

class ManualDevice(g.Device):
    def __init__(self, deadline):
        self.stage = 'backup'
        self.deadline = deadline
        self.port = None
        self.esp = None
        serial, loader, self.cmds, ROM, _ = g.vendor_runtime()
        restrict_runtime(loader)
        OneOpen = g.one_open_class(serial.Serial)
        self.port = OneOpen(port=None, baudrate=115200, bytesize=8, parity='N', stopbits=1,
                            timeout=3, write_timeout=10, rtscts=False, dsrdtr=False, xonxoff=False)
        self.port.dtr = False
        self.port.rts = False
        self.port.port = 'COM12'
        try:
            self.check()
            self.port.open()
            print('COM12 open; settling 2 seconds; one ROM SYNC, no software reset.', flush=True)
            rom = ROM(self.port)
            synchronize(rom)
            if rom.get_secure_boot_enabled() or rom.get_flash_encryption_enabled():
                raise PermissionError('Protected device: stop')
            self.mac = list(rom.read_mac())
            print('ESP32 ROM identified; loading RAM-only reading helper.', flush=True)
            self.esp = rom.run_stub()
            if self.cmds.detect_flash_size(self.esp) != '4MB':
                raise ValueError('Expected exactly 4 MiB flash')
        except BaseException:
            self.close()
            raise

def worker(args, grant, table, segments):
    folder = Path(args.output).resolve()
    consumed = ROOT / 'Results/Hardware_Final/consumed' / (grant['approval_id'] + '.json')
    if not consumed.exists() or json.loads(consumed.read_text()) != grant:
        raise PermissionError('Parent must consume approval first')
    g.save(folder / 'worker-started', b'one manual-backup worker\n')
    device = None
    try:
        deadline = time.monotonic() + min(grant['max_seconds'], grant['expires_utc'] - time.time())
        device = ManualDevice(deadline)
        result = g.perform('backup', folder, device, table, segments)
        device.close()
        device = None
        result.update(serial_closed=True, approval_id=grant['approval_id'], completed_utc=time.time(),
                      plan_sha256=PLAN_HASH, runner_sha256=sha(Path(__file__).read_bytes()),
                      manual_boot=True, software_reset=False, sync_timeout_seconds=SYNC_SECONDS)
        g.record(folder / 'receipt.json', result)
    except BaseException as error:
        if device is not None:
            device.close()
            device = None
        g.record(folder / 'failure.json', dict(stage='backup', success=False, error=type(error).__name__,
                 detail=str(error), no_retry=True, software_reset=False))
        raise
    finally:
        if device is not None:
            device.close()

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--approval')
    parser.add_argument('--output')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    _, table, segments = package()
    if not args.execute:
        print(json.dumps(dict(preview=True, hardware_access=False, stage='backup', port='COM12',
              baud=115200, framing='8N1', max_seconds=900, serial_open_attempts=1,
              sync_requests=1, sync_timeout_seconds=SYNC_SECONDS, settle_seconds=SETTLE_SECONDS,
              software_reset=False, automatic_reconnect=False, flash_write=False,
              runner_sha256=sha(Path(__file__).read_bytes()), base_plan_sha256=PLAN_HASH), indent=2))
        return 0
    if not args.approval or not args.output:
        raise PermissionError('Fresh approval and new output required')
    grant = authority(args.approval)
    folder = Path(args.output).resolve()
    if not folder.is_relative_to(ROOT / 'Results/Hardware_Final'):
        raise ValueError('Output must be in Results/Hardware_Final')
    if args.worker:
        worker(args, grant, table, segments)
        return 0
    g.vendor_runtime()  # Integrity/import checks only; no device construction.
    consumed = ROOT / 'Results/Hardware_Final/consumed'
    consumed.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=False)
    g.record(consumed / (grant['approval_id'] + '.json'), grant)
    g.record(folder / 'approval.json', grant)
    command = [sys.executable, '-B', '-u', str(Path(__file__).resolve()), '--execute', '--worker',
               '--approval', str(Path(args.approval).resolve()), '--output', str(folder)]
    duration = min(grant['max_seconds'], grant['expires_utc'] - time.time())
    with (folder / 'operation.log').open('xb') as log:
        try:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=max(.01, duration))
        except subprocess.TimeoutExpired:
            g.record(folder / 'deadline-stop.json', dict(success=False, worker_killed=True, retry=False, timeout_seconds=duration))
            return 2
    print('Stopped. No reconnect, reset or installation. Records:', folder)
    return result.returncode

if __name__ == '__main__':
    raise SystemExit(main())
