#!/usr/bin/env python3
"""Read-only cross-profile evidence audit for the adaptive LoRa project.

Does not import the controller, open a COM port, change a firmware image, modify
its databases, or create authorization/commissioning records. Evidence is scoped
to the exact recorded radio pairing and firmware profile.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

WIRE = struct.Struct('<HBBIQQIIIIBBBBiiB3sI')
PAIRS = {'PORTABLE_V2': 0x56495432, 'PORTABLE_V2_FULL72': 0x56495434}


def examine_line(line, profile):
    if not line.startswith(b'P2,'):
        return None
    try:
        raw = line.rstrip(b'\r\n').decode('ascii')
        message, checksum = raw.rsplit(',', 1)
        if zlib.crc32(message.encode('ascii')) != int(checksum, 16):
            return None
        parts = message.split(',')
        if len(parts) < 5 or len(parts[2]) != 16:
            return None
        int(parts[2], 16)
        kind = parts[3]
        if kind == 'EVENT' and len(parts) == 7:
            return {'type': kind, 'event': parts[4], 'txn': int(parts[5]), 'config': int(parts[6]), 'rx_boot': parts[2]}
        if kind == 'STATUS' and len(parts) == 8 and parts[4] == profile and parts[5] == 'RX':
            return {'type': kind, 'config': int(parts[7]), 'rx_boot': parts[2]}
        if kind != 'DATA' or len(parts) != 9:
            return None
        payload = bytes.fromhex(parts[4]); regs = bytes.fromhex(parts[6])
        if len(payload) != 60 or len(regs) != 9 or zlib.crc32(payload[:-4]) != struct.unpack_from('<I', payload, 56)[0]:
            return None
        v = WIRE.unpack(payload)
        magic, version, packet_kind, pairing, tx_boot, peer, seq, epoch, counter, txn, cfg, target, flags = v[:13]
        if (magic, version, packet_kind, pairing) != (0x5032, 2, 1, PAIRS[profile]):
            return None
        rx_config = int(parts[5])
        sf = 7 + (cfg-1)//12
        bw = 250 if (cfg-1)%12 >= 6 else 125
        cr = 7 if (cfg-1)%6 >= 3 else 5
        power = (10, 14, 17)[(cfg-1)%3]
        phy_ok = (
            cfg == rx_config and 1 <= cfg <= 72 and flags == 7
            and regs[0]&0x87 == 0x85
            and regs[1] == (((7 if bw==125 else 8)<<4) | ((cr-4)<<1))
            and regs[2]&0xf4 == (sf<<4)|4
            and bool(regs[3]&8) == (2**sf/(bw*1000) > .016)
            and regs[4] == (0x80 | (power-2))
            and regs[5]&7 == 4 and regs[6:] == bytes.fromhex('6c7ae1')
        )
        return dict(type='DATA', rx_boot=parts[2], tx_boot=f'{tx_boot:016x}', peer=f'{peer:016x}',
                    epoch=epoch, counter=counter, txn=txn, config=cfg, phy_ok=phy_ok, flags=flags)
    except (ValueError, UnicodeDecodeError, IndexError, struct.error):
        return None


def inspect_session(folder, profile):
    result_path = folder/'result.json'
    raw_path = folder/'raw.jsonl'
    if not result_path.is_file() or not raw_path.is_file():
        return None
    try:
        result = json.loads(result_path.read_text(encoding='utf-8'))
        if result.get('profile') != profile or result.get('synthetic') is not False:
            return None
        data = raw_path.read_bytes()
        records = []
        bad_hashes = 0
        for line in data.splitlines():
            rec = json.loads(line)
            rb = bytes.fromhex(rec['raw_hex'])
            if hashlib.sha256(rb).hexdigest() != rec['sha256']:
                bad_hashes += 1
                continue
            p = examine_line(rb, profile)
            if p:
                records.append(p)
        packets = [r for r in records if r['type']=='DATA' and r['phy_ok']]
        csv_path = folder/'observations.csv'
        csv_count = None
        if csv_path.exists():
            with csv_path.open(encoding='utf-8-sig', newline='') as f:
                csv_count = sum(1 for _ in csv.DictReader(f))
        detected_switch = None
        if profile == 'PORTABLE_V2':
            events = [r for r in records if r['type']=='EVENT' and r['event']=='SYNCED' and r['config']==25]
            for event in events:
                sources = [r for r in packets if r['config']==1 and r['txn']==0 and r['rx_boot']==event['rx_boot']]
                targets = [r for r in packets if r['config']==25 and r['txn']==event['txn'] and r['rx_boot']==event['rx_boot'] and r['peer']==event['rx_boot']]
                for source in sources[-3:]:
                    qualified = [r for r in targets if r['tx_boot']==source['tx_boot'] and r['epoch']>source['epoch']]
                    unique = {(r['epoch'],r['counter']) for r in qualified}
                    if len(unique)>=3:
                        detected_switch = {'source':1,'target':25,'txn':event['txn'],'verified_target_counters':len(unique)}
                        break
                if detected_switch:
                    break
        return dict(profile=profile,session=folder.name,folder=str(folder),raw_sha256=hashlib.sha256(data).hexdigest(),
                    raw_integrity_ok=bad_hashes==0,verified_data=len(packets),data_by_config={str(i):sum(r['config']==i for r in packets) for i in (1,25)},
                    csv_count=csv_count,reported_received=result.get('received_records'),reported_windows=result.get('windows'),
                    reported_updates=result.get('updates'),reported_pdr=result.get('pdr'),
                    physical_switch=detected_switch,
                    evidence_consistent=(bad_hashes==0 and len(packets)==result.get('received_records') and (csv_count is None or csv_count==len(packets))))
    except (OSError, ValueError, KeyError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def scan(root):
    base = root/'Runtime'/'LegacyLive'/'portable-v2'
    sessions=[]
    for profile in PAIRS:
        livebase = base if profile == 'PORTABLE_V2' else base/profile
        folder = livebase/'live'/'sessions'
        if folder.is_dir():
            for child in sorted(folder.iterdir()):
                if child.is_dir():
                    result=inspect_session(child,profile)
                    if result:sessions.append(result)
    full = [s for s in sessions if s['profile']=='PORTABLE_V2_FULL72' and s['evidence_consistent'] and s['verified_data']>=11 and s['data_by_config']['1']>=11 and (s['reported_windows'] or 0)>=1]
    old = [s for s in sessions if s['profile']=='PORTABLE_V2' and s['evidence_consistent'] and s['physical_switch']]
    report=dict(version='FULL72_HISTORICAL_EVIDENCE_AUDIT_1',read_only=True,hardware_operations=0,
                installed_firmware_changed=False,learning_data_changed=False,
                sessions_scanned=len(sessions),full72_baseline_evidence=max(full,key=lambda s:s['verified_data']) if full else None,
                earlier_manual_v2_switch_evidence=max(old,key=lambda s:s['verified_data']) if old else None,
                conclusion=dict(full72_baseline_received=bool(full),old_v2_manual_switch_verified=bool(old),
                                full72_autonomous_switch_verified=False,
                                old_firmware_switch_not_current_full72_commissioning=True,
                                rf_qualification_not_inferred=True))
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args()
    if not (args.project_root/'Start_Portable_LoRa.bat').is_file():
        print('ERROR: Run this script in the Adaptive-LoRa-Project folder, or pass --project-root.',file=sys.stderr)
        return 2
    report=scan(args.project_root)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return 0

if __name__=='__main__':raise SystemExit(main())
