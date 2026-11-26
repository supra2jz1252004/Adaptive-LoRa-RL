"""OFFLINE ONLY: verify Adaptive LoRa FULL72 backups before any flash approval.

Reads existing immutable backup/candidate files. No serial access; no writes.
Uses ESP32 image and OTA layout. Does not approve installation or RF operation.
"""
from pathlib import Path
import hashlib
import struct
import sys
import zlib

ROOT = Path.cwd()
EVIDENCE = ROOT / 'Results' / 'Portable72_20261020' / 'Physical_Backups' / '20261020T100515Z'
BUILDS = ROOT / 'Results' / 'Portable72_20261020'
EXPECTED = {
    'RX': ('51f3cb5dc5a48dcaeec220702ead5a8ae56185cc60f35eaf0f0fdb08e399f918',
           'fdf7381080b7b5c13b6ad2b5ef2e8ae6d45c31eb5c21a2096332928ef1b4bae1',
           'Build_RX/Receiver_Portable.ino.bin'),
    'TX': ('c39e510a477f3de2ae48b7536cd35e07f0aa51c4667f945db08fc49287e5a530',
           'e69a13bc07f020c6a753d9cc189441d61ef5566e0cd8939e4dce60251442d8bb',
           'Build_TX/Transmitter_Portable.ino.bin'),
}


def require(test, msg):
    if not test:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def decode_image(data, label, limit=None):
    """Validate ESP32 raw image header, segment bounds, XOR checksum, optional SHA256.

    data starts at image offset; limit bounds how much of containing partition may be used.
    """
    limit = len(data) if limit is None else min(len(data), limit)
    require(limit >= 32 and data[0] == 0xE9, label + ': no ESP32 image magic')
    segments = data[1]
    require(1 <= segments <= 16, label + ': invalid segment count')
    require(data[2] <= 3, label + ': unrecognized flash mode')
    require(data[23] in (0, 1), label + ': invalid appended-hash flag')
    flash_size_code, flash_speed_code = data[3] >> 4, data[3] & 0xf
    require(flash_size_code == 2, label + ': header flash size not 4 MB')
    require(flash_speed_code in (0, 1, 2, 0xf), label + ': unrecognized SPI flash speed')
    chip_id = struct.unpack_from('<H', data, 12)[0]
    # Chip ID 0 denotes original ESP32; ESP32-D0WD-V3 is original ESP32.
    require(chip_id == 0, label + f': unexpected chip ID {chip_id}')
    pos, xor_value = 24, 0xEF
    segment_sizes = []
    for n in range(segments):
        require(pos + 8 <= limit, label + f': segment {n} header out of bounds')
        address, length = struct.unpack_from('<II', data, pos)
        pos += 8
        require(length <= limit - pos, label + f': segment {n} data out of bounds')
        require(length <= 0x400000, label + f': implausibly large segment {n}')
        for value in data[pos:pos+length]:
            xor_value ^= value
        pos += length
        segment_sizes.append(length)
    checksum_at = pos + (15 - pos % 16)
    require(checksum_at < limit, label + ': checksum outside image/partition')
    require(all(b == 0 for b in data[pos:checksum_at]), label + ': padding not zero')
    require(data[checksum_at] == xor_value,
            label + f': XOR checksum mismatch (actual {data[checksum_at]:02x}, computed {xor_value:02x})')
    actual_end = checksum_at + 1
    appended = data[23] == 1
    if appended:
        require(actual_end + 32 <= limit, label + ': appended SHA256 outside image')
        stored = data[actual_end:actual_end+32]
        require(stored == hashlib.sha256(data[:actual_end]).digest(), label + ': appended SHA256 mismatch')
        actual_end += 32
    return {'segments': segments, 'actual_image_bytes': actual_end,
            'flash_mode': data[2], 'flash_size_speed': f'0x{data[3]:02X}',
            'chip_id': chip_id, 'checksum': 'PASS', 'appended_sha256': 'PASS' if appended else 'not appended',
            'min_rev_full': struct.unpack_from('<H', data, 15)[0],
            'max_rev_full': struct.unpack_from('<H', data, 17)[0]}


def partition_table(data):
    table = data[0x8000:0x9000]
    require(len(table) == 4096, 'Partition table truncated')
    parts = []
    md5_ok = False
    for pos in range(0, 0xC00, 32):
        entry = table[pos:pos+32]
        if entry == b'\xff' * 32:
            break
        if entry[:2] == b'\xeb\xeb':
            require(entry[16:32] == hashlib.md5(table[:pos]).digest(), 'Partition-table MD5 mismatch')
            md5_ok = True
            continue
        require(entry[:2] == b'\xaa\x50', f'Bad partition magic at 0x{0x8000+pos:X}')
        _, kind, subtype, offset, size, name, flags = struct.unpack('<2sBBII16sI', entry)
        name = name.partition(b'\0')[0].decode('ascii', errors='replace')
        require(size > 0 and offset+size <= len(data), f'Partition {name} outside flash')
        parts.append({'name': name, 'type': kind, 'subtype': subtype, 'offset': offset, 'size': size, 'flags': flags})
    else:
        raise ValueError('Partition-table end not found')
    require(md5_ok, 'Partition-table MD5 record missing')
    sorted_parts = sorted(parts, key=lambda p:p['offset'])
    for a, b in zip(sorted_parts, sorted_parts[1:]):
        require(a['offset']+a['size'] <= b['offset'], f"Overlap {a['name']}/{b['name']}")
    return parts


def check_board(role):
    expected_flash_hash, expected_app_hash, rel = EXPECTED[role]
    flash_path = EVIDENCE / role / f'{role}_full_flash.bin'
    app_path = BUILDS / rel
    flash, app = flash_path.read_bytes(), app_path.read_bytes()
    require(len(flash) == 4194304 and sha(flash)==expected_flash_hash, role+': backup size/SHA256 differs')
    require(sha(app)==expected_app_hash, role+': candidate SHA256 differs')
    parts = partition_table(flash)
    apps = sorted([p for p in parts if p['type']==0 and 0x10 <= p['subtype'] <=0x1f], key=lambda p:p['subtype'])
    require([p['subtype'] for p in apps] == [0x10,0x11], role+': OTA partition layout differs from app0/app1')
    require(apps[0]['offset']==0x10000 and apps[0]['size']>=len(app), role+': app0 offset/size unsuitable')
    require(apps[1]['offset']==0x150000, role+': unexpected app1 offset')
    nvs = [p for p in parts if p['type']==1 and p['subtype']==2]
    require(len(nvs)==1, role+': unusual NVS layout')
    ota = [p for p in parts if p['type']==1 and p['subtype']==0]
    require(len(ota)==1 and ota[0]['size']>=0x2000, role+': unexpected OTA metadata layout')
    copies=[]
    for n in (0,1):
        block=flash[ota[0]['offset']+0x1000*n:ota[0]['offset']+0x1000*n+32]
        seq,label,state,crc=struct.unpack('<I20sII',block)
        calculated=zlib.crc32(block[:4],0xffffffff)&0xffffffff
        valid_seq=seq not in (0,0xffffffff)
        valid=valid_seq and crc==calculated and state not in (3,4)
        copies.append({'seq':seq, 'state':state, 'stored_crc':crc, 'computed_crc':calculated, 'valid':valid})
    active=[i for i,c in enumerate(copies) if c['valid']]
    require(active, role+': No valid OTA selection')
    require(all(copies[i]['state'] in (2,0xffffffff) for i in active), role+': OTA state requires bootloader review')
    selected_copy=max(active,key=lambda i:copies[i]['seq'])
    seq=copies[selected_copy]['seq']
    index=(seq-1)%len(apps)
    require(index==0, role+f': OTA indicates app{index}, not app0')
    selected=apps[index]
    require(flash[apps[1]['offset']]!=0xE9, role+': app1 unexpectedly contains image magic')
    boot_info=decode_image(flash[0x1000:0x8000],role+' installed bootloader')
    installed_info=decode_image(flash[selected['offset']:selected['offset']+selected['size']],role+' installed app0')
    candidate_info=decode_image(app,role+' candidate FULL72')
    require(candidate_info['actual_image_bytes']==len(app), role+': candidate trailing bytes / unexpected image size')
    require(candidate_info['flash_mode']==boot_info['flash_mode'] and candidate_info['flash_size_speed']==boot_info['flash_size_speed'],role+': bootloader flash mode/speed mismatch')
    # This verifies binary structure, not complete behavior of an installed bootloader.
    print(f'{role}: BACKUP SHA256 PASS, CANDIDATE SHA256 PASS, PARTITION MD5 PASS')
    for n,c in enumerate(copies):
        print(f"  OTA copy{n}: sequence={c['seq']} state=0x{c['state']:08X} stored_crc=0x{c['stored_crc']:08X} computed_crc=0x{c['computed_crc']:08X} valid={c['valid']}")
    print(f"  Selected: OTA copy{selected_copy} -> app{index} @ 0x{selected['offset']:X}, partition size {selected['size']} bytes")
    for label, info in [('BOOTLOADER',boot_info),('INSTALLED APP0',installed_info),('CANDIDATE',candidate_info)]:
        print(f"  {label}: {info['segments']} segments; image_bytes={info['actual_image_bytes']}; XOR={info['checksum']}; SHA256={info['appended_sha256']}; chip_id={info['chip_id']}; flash={info['flash_size_speed']}; min_rev_full={info['min_rev_full']}; max_rev_full={info['max_rev_full']}")
    print(f"  OFFLINE STRUCTURAL CHECK: PASS. Candidate can fit app0 without overwriting partition/NVS/OTA/bootloader sectors.")
    return True


def main():
    print('READ-ONLY PREFLASH REVIEW; NO COM PORT OPEN, NO FILE WRITES, NO FLASHING')
    print('Root:', ROOT)
    try:
        for role in ('RX','TX'):
            print('\n===',role,'===')
            check_board(role)
    except (ValueError, OSError, struct.error) as exc:
        print('STOP: '+str(exc))
        return 1
    print('\nRESULT: LOCAL STRUCTURE PASS FOR BOTH; hardware installation still requires independent RX/TX approvals and readback verification.')
    return 0

if __name__=='__main__':
    sys.exit(main())
