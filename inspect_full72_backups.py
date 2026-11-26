"""Offline, read-only inspection of Adaptive LoRa FULL72 backups.

Reads ONLY local backup and candidate .bin files; no serial or flash operations.
This is a preliminary gate, NOT an instruction/approval to flash.
"""
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path.cwd()
EVIDENCE = ROOT / "Results" / "Portable72_20261020" / "Physical_Backups" / "20261020T100515Z"
ARTIFACTS = ROOT / "Results" / "Portable72_20261020"
EXPECTED = {
    "RX": {
        "backup": "51f3cb5dc5a48dcaeec220702ead5a8ae56185cc60f35eaf0f0fdb08e399f918",
        "candidate": "fdf7381080b7b5c13b6ad2b5ef2e8ae6d45c31eb5c21a2096332928ef1b4bae1",
        "binary": "Build_RX/Receiver_Portable.ino.bin",
    },
    "TX": {
        "backup": "c39e510a477f3de2ae48b7536cd35e07f0aa51c4667f945db08fc49287e5a530",
        "candidate": "e69a13bc07f020c6a753d9cc189441d61ef5566e0cd8939e4dce60251442d8bb",
        "binary": "Build_TX/Transmitter_Portable.ino.bin",
    },
}
FLASH_BYTES = 4 * 1024 * 1024
TABLE_OFFSET = 0x8000  # ESP32 conventional offset; fail closed if table is not here.
TABLE_LENGTH = 0x1000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse_table(data):
    table = data[TABLE_OFFSET:TABLE_OFFSET + TABLE_LENGTH]
    if len(table) != TABLE_LENGTH:
        raise ValueError("Missing full 4KB partition table sector")
    entries = []
    checksum_status = "missing (old-style table)"
    found_end = False
    for pos in range(0, 0xC00, 32):
        chunk = table[pos:pos + 32]
        if chunk == b"\xff" * 32:
            found_end = True
            break
        if chunk[:2] == b"\xeb\xeb":
            expected = hashlib.md5(table[:pos]).digest()
            if chunk[16:32] != expected:
                raise ValueError("Partition table MD5 MISMATCH")
            checksum_status = "valid"
            continue
        if chunk[:2] != b"\xaa\x50":
            raise ValueError(f"Bad partition-table entry magic at 0x{TABLE_OFFSET+pos:05x}: {chunk[:2].hex()}")
        _magic, typ, sub, off, size, name, flags = struct.unpack('<2sBBII16sI', chunk)
        name = name.split(b'\0')[0].decode('ascii', errors='replace')
        if not size or off + size > len(data):
            raise ValueError(f"Partition {name!r} outside flash or zero-sized")
        entries.append(dict(name=name, type=typ, subtype=sub, offset=off, size=size, flags=flags))
    if not found_end:
        raise ValueError("Partition table has no end marker")
    sorted_entries = sorted(entries, key=lambda x: x['offset'])
    for earlier, later in zip(sorted_entries, sorted_entries[1:]):
        if earlier['offset'] + earlier['size'] > later['offset']:
            raise ValueError(f"Overlapping partitions: {earlier['name']} and {later['name']}")
    return entries, checksum_status


def image_info(data, at):
    hdr = data[at:at + 8]
    if len(hdr) < 8 or hdr[0] != 0xe9:
        return "NO ESP32 IMAGE MAGIC"
    modes = {0: 'QIO', 1: 'QOUT', 2: 'DIO', 3: 'DOUT'}
    return f"magic E9; segments={hdr[1]}; flash_mode={modes.get(hdr[2],str(hdr[2]))}; flash_speed_size_byte=0x{hdr[3]:02x}"


def report(role, e):
    paths = EXPECTED[role]
    path = EVIDENCE / role / f"{role}_full_flash.bin"
    candidate = ARTIFACTS / paths['binary']
    print(f"\n========== {role} BACKUP / CANDIDATE ==========")
    if not path.is_file() or not candidate.is_file():
        raise ValueError(f"Missing file(s): {path} or {candidate}")
    flash = path.read_bytes()
    app = candidate.read_bytes()
    if len(flash) != FLASH_BYTES:
        raise ValueError(f"Backup size {len(flash)}, expected {FLASH_BYTES}")
    if digest(flash) != paths['backup']:
        raise ValueError(f"Backup SHA-256 mismatch: {digest(flash)}")
    if digest(app) != paths['candidate']:
        raise ValueError(f"Candidate SHA-256 mismatch: {digest(app)}")
    if app[:1] != b'\xe9':
        raise ValueError("Candidate is not an ESP32 app image (no E9 magic)")
    print(f"Backup verified: {len(flash)} bytes; SHA-256 {digest(flash)}")
    print(f"Candidate verified: {len(app)} bytes; SHA-256 {digest(app)}")
    print("Backup bootloader @0x01000:", image_info(flash, 0x1000))
    print("FULL72 candidate:", image_info(app, 0))
    entries, table_md5 = parse_table(flash)
    print("Partition table @0x08000: parsed; MD5", table_md5)
    for p in entries:
        desc = 'app' if p['type'] == 0 else ('data' if p['type'] == 1 else f"type{p['type']}")
        print(f"  {p['name']:<16} {desc:5s} subtype=0x{p['subtype']:02X} "
              f"offset=0x{p['offset']:06X} size=0x{p['size']:X} flags=0x{p['flags']:08X}")
    slots = [p for p in entries if p['type'] == 0]
    if not slots:
        raise ValueError("No application partition")
    for p in slots:
        print(f"  APP {p['name']}: installed_header={image_info(flash, p['offset'])}; "
              f"FULL72_candidate_fits={'YES' if len(app)<=p['size'] else 'NO'}")
    ota = [p for p in entries if p['type'] == 1 and p['subtype'] == 0]
    if ota:
        p = ota[0]
        if p['size'] < 0x2000:
            raise ValueError("OTA data partition unexpectedly smaller than two sectors")
        for n in (0, 1):
            o = p['offset'] + n * 0x1000
            sample = flash[o:o+32]
            if sample == b'\xff' * 32:
                print(f"  OTA copy {n}: ERASED (all FF)")
            else:
                seq, label, state, crc = struct.unpack('<I20sII', sample)
                print(f"  OTA copy {n}: raw_seq=0x{seq:08X}; state=0x{state:08X}; stored_crc=0x{crc:08X}; "
                      "selection requires CRC/state and bootloader review")
    else:
        print("  OTA: no data/ota partition in table")
    print("STATUS: LOCAL STRUCTURE READABLE. NOT A FLASH INSTALLATION APPROVAL.")


def main():
    print("OFFLINE INSPECTION ONLY: no COM ports opened; no hardware access; no files written")
    print("Project root:", ROOT)
    if not (ROOT / 'Results' / 'Portable72_20261020').is_dir():
        print('ERROR: Run this script from the Adaptive-LoRa-Project root directory')
        return 2
    try:
        for role in ('RX', 'TX'):
            report(role, EXPECTED[role])
    except Exception as exc:
        print('STOP / NEED REVIEW:', type(exc).__name__ + ':', str(exc))
        return 1
    print('\nIMPORTANT: Active boot choice, image checksum, bootloader compatibility and install offset require final human review before any flashing.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
