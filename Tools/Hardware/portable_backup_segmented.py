"""Single-session segmented flash backup; no flash writes, erases, or transfer retries."""
from pathlib import Path
import argparse
from collections import Counter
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
sys.path.insert(0, str(ROOT / "Tools/Hardware"))
import rx_flash_guard as guard


def write_new(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != data:
        raise IOError("Disk readback differs")


def json_new(path, doc):
    write_new(path, (json.dumps(doc, indent=2) + "\n").encode())


def synchronize(rom, timeout_error):
    """Bounded ROM handshake, as proven by the RX diagnostic on 20 October.

    Only an unanswered SYNC is retried. No reset, reopen or other command is
    repeated. The caller supplies the vendor's FatalError type.
    """
    for attempt in range(1, 6):
        rom.flush_input()
        try:
            rom.sync()
            return attempt
        except timeout_error as error:
            if "No serial data received" not in str(error) or attempt == 5:
                raise
            print(f"SYNC {attempt}/5 unanswered; next bounded handshake request", flush=True)
            time.sleep(.05)


# The stub READ_FLASH protocol includes an MD5 digest at the end of EACH request.
# Smaller independent requests isolate a malformed transfer without accepting it.
CHUNK_BYTES = 256 * 1024  # 64 flash sectors; 16 reads for a 4 MiB ESP32.


def check_read_payload(payload, planned, sector_size):
    """Reject any unexpected READ_FLASH range/packet parameters before transmission."""
    if planned is None:
        raise PermissionError("Unplanned flash read forbidden")
    offset, length = planned
    expected = struct.pack("<IIII", offset, length, sector_size, 64)
    if payload != expected:
        raise PermissionError("Unexpected READ_FLASH range or packet parameters")


def save_segmented_flash(esp, size, destination, prepare_read, on_chunk=None):
    """Save ONLY individually MD5-validated chunks, then validate full device and disk.

    Each esp.read_flash() checks its own returned size and stub-provided MD5.
    A failed operation keeps a clearly marked .unverified.part file; it is NOT
    a recovery image. No failed transfer is retried and no data is truncated.
    """
    if size <= 0 or size % 4096:
        raise ValueError("Invalid sector-aligned physical flash capacity")
    if destination.exists():
        raise FileExistsError("A full backup already exists")
    partial = destination.with_name(destination.name + ".unverified.part")
    local_md5 = hashlib.md5()
    local_sha256 = hashlib.sha256()
    count_verified = 0
    with partial.open("xb") as f:
        for offset in range(0, size, CHUNK_BYTES):
            length = min(CHUNK_BYTES, size - offset)
            prepare_read(offset, length)
            chunk = esp.read_flash(offset, length)
            if not isinstance(chunk, bytes) or len(chunk) != length:
                raise ValueError("Incomplete or oversized individually verified flash chunk")
            f.write(chunk)
            f.flush()
            os.fsync(f.fileno())
            local_md5.update(chunk)
            local_sha256.update(chunk)
            count_verified += 1
            if on_chunk is not None:
                on_chunk(count_verified, offset, length, size)

    # Independent device-computed digest covers the *entire* original flash.
    # No flash write or erase, and no fallback on disagreement.
    device_md5 = esp.flash_md5sum(0, size).lower()
    if device_md5 != local_md5.hexdigest():
        raise ValueError("Independent whole-device flash digest mismatch")

    # Independently read the persisted backup. Do not trust in-memory chunks.
    disk_md5 = hashlib.md5()
    disk_sha256 = hashlib.sha256()
    disk_bytes = 0
    with partial.open("rb") as f:
        while True:
            block = f.read(256 * 1024)
            if not block:
                break
            disk_bytes += len(block)
            disk_md5.update(block)
            disk_sha256.update(block)
    if (disk_bytes != size or disk_md5.hexdigest() != local_md5.hexdigest()
            or disk_sha256.hexdigest() != local_sha256.hexdigest()):
        raise IOError("Disk readback differs from verified flash chunks")

    # Publish the recovery image only after both device and disk checks pass.
    partial.rename(destination)
    return dict(backup_file=destination.name, bytes=disk_bytes,
                chunks_verified=count_verified, chunk_bytes=CHUNK_BYTES,
                sha256=disk_sha256.hexdigest(), md5=disk_md5.hexdigest(),
                device_md5=device_md5, transfer_digest_verified=True,
                disk_readback_verified=True)


def worker(folder, role):
    roles = json.loads((folder / "confirmed_roles.json").read_text())
    port_name = roles[role]
    prior = json.loads((folder / (port_name + "_identity.json")).read_text())
    if not prior["success"] or prior["statuses"][-1]["role"] != role:
        raise ValueError("Fresh role identity required")
    dest = folder / role
    write_new(dest / "started.once", b"One segmented backup worker; <=5 SYNC; no reopen/transfer retry.\n")
    serial, loader, cmds, ROM, ClassicReset = guard.vendor_runtime()
    from esptool.reset import HardReset
    from esptool.util import flash_size_bytes, FatalError
    from serial.tools.list_ports import comports
    current = next((p for p in comports() if p.device == port_name), None)
    if current is None or dict(port=current.device, vid=current.vid, pid=current.pid,
                               serial=current.serial_number, location=current.location) != prior["metadata"]:
        raise ValueError("USB binding changed since fresh STATUS")
    start = time.monotonic()
    deadline = start + 890
    result = dict(role=role, port=port_name, baud=115200, format="8N1", success=False,
                  backup_verified=False, opens=0, sync_requests=0, bootloader_resets=0,
                  normal_boot_resets=0, erase_commands=0, flash_write_commands=0,
                  reconnects=0, transfer_retries=0, reset_retries=0, status_queries=0, serial_closed=False,
                  installed_identity_before=prior["statuses"][-1])
    commands = Counter()
    intended_read = [None]  # Only the exact next read range is allowed.

    def check():
        if time.monotonic() >= deadline:
            raise TimeoutError("Backup deadline reached")

    class OnceSerial(serial.Serial):
        def open(self):
            check()
            if self.port != port_name or result["opens"]:
                raise PermissionError("Another port/open forbidden")
            result["opens"] += 1
            super().open()

        def read(self, size=1):
            check()
            return super().read(size)

        def write(self, data):
            check()
            count = super().write(data)
            if count != len(data):
                raise IOError("Short serial write")
            return count

    p = OnceSerial(port=None, baudrate=115200, bytesize=8, parity="N", stopbits=1,
                   timeout=.1, write_timeout=3, rtscts=False, dsrdtr=False)
    p.dtr = False
    p.rts = False
    p.port = port_name
    original_command = loader.ESPLoader.command
    allowed = {None, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0D, 0x13, 0xD2}

    def read_only_command(self, op=None, *args, **kwargs):
        check()
        if op not in allowed:
            raise PermissionError(f"Not a backup command: {op!r}")
        if op == 0x08:
            if result["sync_requests"] >= 5:
                raise PermissionError("More than five SYNC requests forbidden")
            result["sync_requests"] += 1
        if op == 0xD2:
            payload = kwargs.get("data", args[0] if args else b"")
            check_read_payload(payload, intended_read[0], self.FLASH_SECTOR_SIZE)
            intended_read[0] = None  # One READ_FLASH for exactly this range.
        key = next((name for name, value in self.ESP_CMDS.items() if value == op), "RESPONSE")
        commands[key] += 1
        return original_command(self, op, *args, **kwargs)

    def strict_mem_finish(self, entrypoint=0):
        if entrypoint == 0:
            raise PermissionError("Only verified RAM helper entry permitted")
        return self.check_command("start RAM helper", self.ESP_CMDS["MEM_END"],
                                  data=struct.pack("<II", 0, entrypoint), timeout=3)

    loader.ESPLoader.command = read_only_command
    loader.ESPLoader.mem_finish = strict_mem_finish
    loader.ESPLoader.get_usb_vid_pid = lambda self: (None, None)
    loader.WRITE_BLOCK_ATTEMPTS = 1
    loader.ESPLoader.WRITE_FLASH_ATTEMPTS = 1
    loader.SYNC_TIMEOUT = 3
    try:
        print(f"{role} {port_name}: one backup connection, 115200, <=900 seconds", flush=True)
        p.open()
        rom = ROM(p, baud=115200)
        # Direct reset(), never ResetStrategy.__call__() with internal reconnects.
        result["bootloader_resets"] = 1
        ClassicReset(p, reset_delay=.05, flow_control=False).reset()
        startup = bytearray()
        settle = time.monotonic() + .3
        p.timeout = .1
        while time.monotonic() < settle:
            startup.extend(p.read(1024))
        write_new(dest / "bootloader_startup.bin", bytes(startup))
        print("BOOT OUTPUT", bytes(startup).decode("ascii", errors="backslashreplace"), flush=True)
        # Preserve/drain startup ASCII and use the proven bounded handshake.
        result["successful_sync_attempt"] = synchronize(rom, FatalError)
        if rom.sync_stub_detected:
            raise ValueError("Expected fresh ROM, got existing RAM helper")
        magic = rom.read_reg(rom.CHIP_DETECT_MAGIC_REG_ADDR)
        if magic != ROM.MAGIC_VALUE:
            raise ValueError(f"Wrong chip magic {magic:#x}")
        secure = rom.get_secure_boot_enabled()
        encrypted = rom.get_flash_encryption_enabled()
        if secure or encrypted or rom.secure_download_mode:
            raise PermissionError("Secure/encrypted chip; stop")
        result.update(chip_magic=hex(magic), chip=rom.get_chip_description(),
                      revision_major=rom.get_major_chip_version(), revision_minor=rom.get_minor_chip_version(),
                      mac=":".join(f"{b:02x}" for b in rom.read_mac()),
                      secure_boot=secure, flash_encryption=encrypted)
        esp = rom.run_stub()  # RAM only. No flash write command is allowed.
        size_name = cmds.detect_flash_size(esp)
        if not size_name:
            raise ValueError("Cannot determine physical flash capacity")
        size = flash_size_bytes(size_name)
        result.update(physical_flash_size=size, flash_size_name=size_name, flash_jedec_id=hex(esp.flash_id()))
        json_new(dest / "device_identity.json", result)
        print("DEVICE", json.dumps(result), flush=True)
        esp.flash_set_parameters(size)
        def prepare_read(offset, length):
            check()
            if intended_read[0] is not None:
                raise PermissionError("Previous flash read was not issued")
            if offset != commands["READ_FLASH"] * CHUNK_BYTES:
                raise PermissionError("Nonsequential flash read forbidden")
            intended_read[0] = (offset, length)

        def report_chunk(number, offset, length, total):
            check()
            if intended_read[0] is not None:
                raise PermissionError("Expected flash read command did not occur")
            result["chunks_verified"] = number
            print(f"{role} verified {offset + length}/{total} bytes "
                  f"({(offset + length) / total:.0%}), chunk {number}", flush=True)

        backup = dest / (role + "_full_flash.bin")
        verified = save_segmented_flash(esp, size, backup, prepare_read, report_chunk)
        result.update(backup_verified=True, **verified)
        # Return normally only after a complete verified backup; never reset on error.
        p.dtr = False
        result["normal_boot_resets"] = 1
        HardReset(p, uses_usb=False, flow_control=False).reset()
        p.timeout = .1
        normal = bytearray()
        buf = b""
        statuses = []
        normal_start = time.monotonic()
        while time.monotonic() - normal_start < 12:
            part = p.read(1024)
            normal.extend(part)
            buf += part
            while b"\n" in buf:
                line, _, buf = buf.partition(b"\n")
                line = line.rstrip(b"\r")
                if not line.startswith(b"P2,"):
                    continue
                body, crc = line.rsplit(b",", 1)
                if zlib.crc32(body) != int(crc, 16):
                    raise ValueError("Post-backup telemetry CRC failure")
                fields = body.decode("ascii").split(",")
                if fields[3] == "STATUS" and len(fields) == 8:
                    if fields[4:8] != ["PORTABLE_V2", role, "0", "1"]:
                        raise ValueError("Post-backup role/profile/armed/config changed")
                    statuses.append(dict(raw=line.decode(), boot=fields[2]))
                if fields[3] == "EVENT" and any(x in fields[4] for x in ("FAILED", "ARMED", "APPLIED", "REGISTERS")):
                    raise ValueError("Unexpected post-backup event: " + line.decode())
            if len(buf) > 4096:
                raise ValueError("Oversized post-backup serial fragment")
            if not statuses and not result["status_queries"] and time.monotonic() - normal_start > 4:
                result["status_queries"] = 1
                p.write(b"STATUS\n")
        write_new(dest / "normal_boot.bin", bytes(normal))
        if not statuses or len({s["boot"] for s in statuses}) != 1:
            raise ValueError("No stable disarmed original-firmware status after normal reset")
        result.update(statuses_after=statuses, success=True)
    except BaseException as error:
        result.update(error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc())
        print(result["traceback"], flush=True)
    finally:
        p.close()
        result.update(serial_closed=not p.is_open, command_counts=dict(commands),
                      elapsed_seconds=time.monotonic() - start)
        json_new(dest / "receipt.json", result)
        print("RESULT", json.dumps(result), flush=True)
    return 0 if result["success"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=["RX", "TX"])
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--approval-reference", default="")
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    permitted_root = ROOT / "Results/Portable72_20261020/Physical_Backups"
    if not folder.is_relative_to(permitted_root):
        raise ValueError("Evidence path outside intended folder")
    if args.worker:
        return worker(folder, args.role)
    if not args.execute:
        print(f"Preview: {args.role} backup only; one open/reset, <=5 SYNC, "
              f"{CHUNK_BYTES}-byte verified chunks, whole device/disk digest, "
              "normal boot. <=900s. Fresh approval required.")
        return 0
    if len(args.approval_reference.strip()) < 8:
        raise ValueError("Record the fresh backup-only operator approval reference")
    if args.role == "TX":
        rx = json.loads((folder / "RX/receipt.json").read_text())
        data = (folder / "RX/RX_full_flash.bin").read_bytes()
        if not (rx.get("success") and rx.get("backup_verified") and rx.get("serial_closed")
                and len(data) == rx["bytes"] and hashlib.sha256(data).hexdigest() == rx["sha256"]):
            raise ValueError("RX backup must pass before starting TX")
    dest = folder / args.role
    dest.mkdir(exist_ok=False)
    json_new(dest / "operation.json", dict(operation="backup-only", role=args.role,
             authorization=args.approval_reference,
             script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             max_seconds=900, serial_opens=1, max_sync_requests=5, automatic_reconnects=0,
             flash_transfer_retries=0, reset_retries=0,
             reset_to_rom=True, reset_to_original_application_only_after_verified_backup=True,
             flash_writes=False, flash_erases=False, rf_commands=False))
    write_new(dest / "backup_runner.py", Path(__file__).read_bytes())
    command = [sys.executable, "-B", str(Path(__file__).resolve()), args.role,
               "--folder", str(folder), "--worker"]
    with (dest / "operation.log").open("xb") as log:
        child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = child.wait(timeout=900)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
            json_new(dest / "timeout.json", dict(error="900 second hard limit", no_retry=True))
            code = 1
    print((dest / "operation.log").read_text(errors="replace"), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
