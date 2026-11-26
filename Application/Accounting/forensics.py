"""Read saved bytes/journals only; independent full-line classification, no repairs."""
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import math
from pathlib import Path
import json
import re
from Application.Shadow.receiver_parser import ReceiverTelemetryParser, TelemetryError

CAPTURES = {
    'earlier': ('Tests/Phase8B/fixtures/receiver_com11_20261013', 9742,
        '2d825289b3e3f97c00eb3c8764a1dcd41ac35565a9253586ed083eb553433dd6'),
    'live_8b1': ('Results/Phase8B_Live_Validation/20261013_parser8B1_once', 424161,
        '890cfc35e418e964a54e502cd17b77d1e58cf8919782be06d9ceff8ef3bf032a'),
}
LINE = re.compile(rb'([^\r\n]*)(\r\n|\r|\n|$)')


def sha(data): return hashlib.sha256(data).hexdigest()


def classify(data, terminated=True):
    if not terminated: return 'UNTERMINATED_FRAGMENT'
    if not data: return 'EMPTY'
    if set(data) == {61}: return 'SEPARATOR'
    try:
        record=ReceiverTelemetryParser().parse(data)
        return 'ACCEPTED_'+record['kind']
    except TelemetryError: pass
    if re.fullmatch(rb'-?\d+(?:\.\d+)?',data): return 'STANDALONE_NUMERIC'
    if data.startswith(b'125,'): return 'CSV_TAIL_STARTING_125'
    if re.fullmatch(rb'Packet ID: \d+',data): return 'PACKET_HEADING'
    if data==b'--- TRA====': return 'PARTIAL_DIAGNOSTIC_HEADER'
    if data.startswith(b'DATA,'): return 'INVALID_DATA'
    if data.startswith((b'--- ',b'Spreading Factor:',b'Bandwidth:',b'Coding Rate:',b'TX Power:',
        b'GPS Status:',b'Latitude:',b'Longitude:',b'Satellites:',b'RSSI:',b'SNR:')): return 'HUMAN_DIAGNOSTIC'
    return 'OTHER_UNSUPPORTED'


def analyze(root, name):
    rel,expected_size,expected_sha=CAPTURES[name];folder=Path(root)/rel
    raw=(folder/'observed_serial.txt').read_bytes()
    if len(raw)!=expected_size or sha(raw)!=expected_sha: raise ValueError('Immutable capture mismatch: '+name)
    journal_bytes=(folder/'raw_serial.jsonl').read_bytes()
    journal=[json.loads(row) for row in journal_bytes.decode('utf-8').splitlines()]
    if b''.join(bytes.fromhex(row['raw_hex']) for row in journal)!=raw:
        raise ValueError('Raw bytes differ from journal; never repair or capture again')
    reads=[];cursor=0;times=[];last_elapsed=-1.;last_utc=None
    for i,row in enumerate(journal):
        data=bytes.fromhex(row['raw_hex']);elapsed=row['elapsed_s']
        if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<last_elapsed:
            raise ValueError('Invalid/nonchronological read time')
        utc=row.get('host_received_utc');stamp=datetime.fromisoformat(utc) if utc else None
        if stamp is None or stamp.tzinfo is None or last_utc and stamp<last_utc: raise ValueError('Missing/nonchronological host receipt')
        times.append((elapsed,stamp.timestamp()));last_elapsed=elapsed;last_utc=stamp
        reads.append(dict(read_index=i+1,kind=row['kind'],start_byte=cursor,end_byte=cursor+len(data),
            byte_count=len(data),elapsed_s=elapsed,host_received_utc=utc,sha256=sha(data)))
        cursor+=len(data)
    nonempty=[r for r in reads if r['byte_count']];ends=[r['end_byte'] for r in nonempty]
    lines=[];counts=Counter();frequency=Counter();examples=defaultdict(list);by_second=defaultdict(Counter)
    for read in reads: by_second[int(read['elapsed_s'])]['bytes']+=read['byte_count'];by_second[int(read['elapsed_s'])]['reads']+=1
    for match in LINE.finditer(raw):
        data,delimiter=match.groups()
        if not data and not delimiter: continue
        start,end=match.span();cls=classify(data,bool(delimiter));text=data.decode('ascii','backslashreplace')
        first=nonempty[bisect_left(ends,start+1)];last=nonempty[bisect_left(ends,end)]
        item=dict(line_number=len(lines)+1,start_byte=start,content_end_byte=start+len(data),end_byte=end,
            delimiter_hex=delimiter.hex(),classification=cls,text=text,first_read=first['read_index'],last_read=last['read_index'],
            host_received_utc=last['host_received_utc'],elapsed_s=last['elapsed_s'],crosses_reads=first['read_index']!=last['read_index'])
        lines.append(item);counts[cls]+=1;frequency[text]+=1;by_second[int(last['elapsed_s'])][cls]+=1
        if len(examples[cls])<3: examples[cls].append(item)
    accepted=[x for x in lines if x['classification']=='ACCEPTED_DATA']
    records=[ReceiverTelemetryParser().parse(x['text'].encode('ascii')) for x in accepted]
    partial=[x for x in lines if x['classification'] in {'CSV_TAIL_STARTING_125','PARTIAL_DIAGNOSTIC_HEADER','UNTERMINATED_FRAGMENT'}]
    data_offsets=[x['start_byte'] for x in accepted]
    nearest=[]
    for x in partial:
        following=bisect_left(data_offsets,x['start_byte'])
        neighbors=accepted[max(0,following-1):following+1]
        if neighbors:
            close=min(neighbors,key=lambda y:abs(y['start_byte']-x['start_byte']))
            nearest.append(dict(fragment_start=x['start_byte'],data_start=close['start_byte'],
                distance_bytes=abs(close['start_byte']-x['start_byte']),host_receipt_delta_s=abs(close['elapsed_s']-x['elapsed_s'])))
    first_data=accepted[0]['start_byte'] if accepted else len(raw)
    tail_values=[(t,n) for t,n in frequency.items() if t.startswith('125,')]
    note_deltas=[(t-times[0][1])-(e-times[0][0]) for e,t in times]
    duration=journal[-1]['elapsed_s']
    if name=='live_8b1': duration=json.loads((folder/'serial_audit.json').read_text())['open_duration_seconds']
    else:
        meta=json.loads((folder/'capture_report.json').read_text())
        duration=meta['open_duration_s']
    metrics=dict(received=len(records),packet_ids=[r['packet_id'] for r in records],
        mean_rssi_dbm=sum(r['rssi_dbm'] for r in records)/len(records),mean_snr_db=sum(r['snr_db'] for r in records)/len(records),
        verified_pdr=None,verified_tx_attempts=None,confirmed_rf_losses=None)
    class_ranges={c:dict(count=sum(x['classification']==c for x in lines),
        first_byte=next(x['start_byte'] for x in lines if x['classification']==c),
        last_end_byte=next(x['end_byte'] for x in reversed(lines) if x['classification']==c),
        first_elapsed_s=next(x['elapsed_s'] for x in lines if x['classification']==c),
        last_elapsed_s=next(x['elapsed_s'] for x in reversed(lines) if x['classification']==c)) for c in counts}
    return dict(capture=name,source_directory=rel,byte_count=len(raw),sha256=sha(raw),expected_sha256=expected_sha,
        journal_sha256=sha(journal_bytes),journal_reconstructs_exact_bytes=True,line_count=len(lines),
        content_bytes=sum(x['content_end_byte']-x['start_byte'] for x in lines),
        delimiter_bytes=sum(x['end_byte']-x['content_end_byte'] for x in lines),line_classes=dict(counts),
        standalone_literal_125=sum(x['text']=='125' for x in lines),csv_125_tails=sum(n for _,n in tail_values),csv_125_tail_values=tail_values,
        packet_heading_frequency={t:n for t,n in frequency.items() if re.fullmatch('Packet ID: [0-9]+',t)},
        byte_frequency={f'{b:02x}':n for b,n in sorted(Counter(raw).items())},
        line_frequency=[dict(text=t,count=n) for t,n in frequency.most_common()],examples=dict(examples),class_ranges=class_ranges,
        read_count=len(reads),reads=reads,cross_read_lines=sum(x['crosses_reads'] for x in lines),
        cross_read_data_records=sum(x['crosses_reads'] for x in accepted),
        split_crlf_boundaries=sum(0<r['end_byte']<len(raw) and raw[r['end_byte']-1:r['end_byte']+1]==b'\r\n' for r in nonempty[:-1]),
        host_timestamp_elapsed_max_disagreement_s=max(abs(x) for x in note_deltas),
        time_bins=[dict(second=s,**dict(c)) for s,c in sorted(by_second.items())],
        observed_duration_s=duration,host_observed_bytes_per_s=len(raw)/duration,nominal_115200_8n1_max_bytes_per_s=11520,
        host_bytes_over_nominal_capacity_ratio=len(raw)/(duration*11520),
        serial_time_required_at_115200_8n1_s=len(raw)/11520,
        first_data_byte=first_data,bytes_before_first_data=first_data,
        partials_before_first_data=sum(x['start_byte']<first_data for x in partial),partial_count=len(partial),
        partials_within_1024_bytes_of_data=sum(x['distance_bytes']<=1024 for x in nearest),
        partials_within_100ms_of_data_host_receipt=sum(x['host_receipt_delta_s']<=.1 for x in nearest),
        partial_proximity_examples=(nearest[:2]+nearest[-2:]) if nearest else [],
        accepted_records=[dict(**line,decoded=record) for line,record in zip(accepted,records)],metrics=metrics,
        offset_contract='Zero-based [start,end); content_end excludes delimiters. UTC is completing host read, not UART generation or RF time.',
        framing_conclusion='Patterns pre-exist in raw bytes and reconstruct from read journal; downstream parser does not create them. Earlier host/driver/device origin unresolved.',
        physical_cause='UNRESOLVED',hardware_access=False)


def source_findings(root):
    root=Path(root);rx='Firmware/Receiver/Receiver_WirelessConfig/Receiver_WirelessConfig.ino'
    tx='Firmware/Transmitter/Transmitter_WirelessConfig/Transmitter_WirelessConfig.ino'
    library='Firmware/Stable_Backup/Installed_Libraries/LoRa/src/LoRa.cpp'
    paths=[rx,tx,library,'Application/Shadow/receiver_parser.py','Application/Shadow/receiver_transport.py',
        'Results/Phase8B_Live_Validation/20261013_parser8B1_once/runner_used.py',
        'Results/Hardware_Phase3/20261004_validation_01/firmware/PhyProbe/PhyProbe.ino']
    patterns=('Serial.print','Serial.println','Serial.printf','bandwidth','currentBW','Packet ID:','DATA,','parsePacket(',
        'onReceive(','endPacket(','TX_DONE','IRQ_TX_DONE','kind = parts[0]','Unsupported receiver telemetry','read(512)',
        'raw_hex','packetNumber++','setSignalBandwidth','setLdoFlag')
    sources=[]
    for rel in paths:
        data=(root/rel).read_bytes();lines=data.decode('utf-8-sig').splitlines()
        hits=[dict(line_number=i,text=line.strip()) for i,line in enumerate(lines,1) if any(p in line for p in patterns)]
        sources.append(dict(path=rel,sha256=sha(data),line_count=len(lines),hits=hits))
    snapshots=[]
    for board,rel in [('receiver',rx),('transmitter',tx)]:
        stable='Firmware/Stable_Backup/LoRa with RL/'+('Receiver' if board=='receiver' else 'Transmitter')+'_WirelessConfig/'+Path(rel).name
        snapshots.append(dict(role=board,working_source=rel,stable_backup=stable,byte_identical=(root/rel).read_bytes()==(root/stable).read_bytes()))
    return dict(sources=sources,backup_matches=snapshots,claims=[
        dict(classification='CONFIRMED FROM SOURCE AND CAPTURE',claim='Error text truncates unsupported content to first comma token; 125 error bucket is not a literal-line census.',scope='Host diagnostic summarization only; reception parser semantics unchanged'),
        dict(classification='CONFIRMED FROM SOURCE AND CAPTURE',claim='Receiver source prints matching DATA fields, human headings and bandwidth formatting.',scope='String/schema agreement, not binary identity'),
        dict(classification='SUPPORTED HYPOTHESIS',claim='125-prefixed repeated lines are CSV suffix fragments compatible with the receiver DATA bandwidth-to-SNR tail.',scope='Compatible content origin, not an established repetition mechanism'),
        dict(classification='POSSIBLE BUT UNVERIFIED',claim='Pre-existing buffering, USB/driver/host delivery duplication or firmware/runtime output fault could explain anomalous early delivery.',scope='Need separate independently instrumented capture to discriminate'),
        dict(classification='UNSUPPORTED',claim='Installed source contains a deliberate tight loop repeatedly printing only literal 125.',scope='No such source path found in examined saved production sketch/library'),
        dict(classification='UNSUPPORTED',claim='Fragments prove RF retransmission, RF interference, reset or packet loss.',scope='No adequate identity, denominator or physical observation')],
        deployment=dict(source_present='Saved legacy TX/RX sketches, original/candidate library snapshots and diagnostic variants',
            previously_compiled='Phase3 build_identity.json binds diagnostic0.1.1 to original/candidate libraries and binaries',
            previously_flashed_verified='Phase3 hardware report/upload artifacts bind candidate diagnostic0.1.1 to both boards at that time',
            currently_installed='NOT INDEPENDENTLY REVERIFIED; later legacy DATA syntax differs from the documented final diagnostic protocol; no restoration/reflash chain establishes current binary hash',
            legacy_source_matches_running_binary=None,exact_relationship='UNKNOWN'),hardware_access=False,firmware_modified=False)
