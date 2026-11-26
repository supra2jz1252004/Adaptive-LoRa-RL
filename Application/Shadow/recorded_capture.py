"""Pinned saved receiver bytes; disk playback has no serial-device dependency."""
from datetime import datetime
import json
from pathlib import Path
from .integrity import ROOT, digest
from .receiver_transport import ReceiverTransport, ReadResult

RECORDED = 'RECORDED_SERIAL_CAPTURE'
RECORDED_LABEL = 'RECORDED RECEIVER SERIAL CAPTURE — OFFLINE REPLAY'
RECORDED_NOTICE = 'REAL CAPTURED TELEMETRY, NOT A CURRENT LIVE CONNECTION'
CAPTURE_SHA256 = '2d825289b3e3f97c00eb3c8764a1dcd41ac35565a9253586ed083eb553433dd6'
JOURNAL_SHA256 = 'eb99ab83adf17fc5d265e0f1779ec3f98a03e27a0f3648020b44de00a2c7c914'
FIXTURE = 'Tests/Phase8B/fixtures/receiver_com11_20261013'
SESSION_ID = 'host:recorded-com11-20261013-'+CAPTURE_SHA256[:12]


def load_capture(root=ROOT):
    folder=Path(root)/FIXTURE
    raw=(folder/'observed_serial.txt').read_bytes()
    journal=(folder/'raw_serial.jsonl').read_bytes()
    if len(raw)!=9742 or digest(raw)!=CAPTURE_SHA256 or digest(journal)!=JOURNAL_SHA256:
        raise ValueError('Recorded capture integrity mismatch; no hardware fallback is permitted')
    records=[];receipts=[];joined=bytearray();last_time=None;last_elapsed=-1
    for index,line in enumerate(journal.splitlines(),1):
        row=json.loads(line)
        if row['index']!=index or row['evidence_label']!='LIVE RECEIVER OBSERVATION':
            raise ValueError('Capture read provenance differs')
        stamp=datetime.fromisoformat(row['host_received_utc'])
        if stamp.tzinfo is None or (last_time is not None and stamp<last_time):
            raise ValueError('Untrustworthy host receipt chronology')
        record=ReadResult(row['kind'],row['elapsed_s'],bytes.fromhex(row['raw_hex']),row['detail'])
        if record.elapsed_s<last_elapsed: raise ValueError('Untrustworthy host elapsed chronology')
        start=len(joined);joined.extend(record.data)
        receipts.append(dict(original_read_index=index,host_received_utc=row['host_received_utc'],
            timestamp_semantics='HOST RECEIPT TIME OF READ CONTAINING LINE TERMINATOR; NOT RF TIME',
            start_byte=start,end_byte=len(joined)))
        records.append(record);last_time=stamp;last_elapsed=record.elapsed_s
    if bytes(joined)!=raw: raise ValueError('Journal bytes differ from original serial file')
    provenance=dict(capture_id='receiver-com11-20261013',capture_sha256=CAPTURE_SHA256,
        original_journal_sha256=JOURNAL_SHA256,fixture=FIXTURE,captured_port='COM11',baudrate=115200,
        capture_date='2026-10-13',source_bytes=len(raw),source_reads=len(records),
        current_real_serial_connection='DISCONNECTED',hardware_access_in_this_run=False,
        original_parser_accepted=0,original_parser_rejected=1680,
        notice=RECORDED_NOTICE,approval='PREVIOUS HARDWARE APPROVAL CONSUMED; NEW APPROVAL REQUIRED',
        timing='Original host receipt times; presentation speed is not a measured TX interval')
    return tuple(records),tuple(receipts),provenance


class RecordedSerialTransport(ReceiverTransport):
    origin=RECORDED
    def __init__(self, root=ROOT):
        self.records,self.receipts,self.provenance=load_capture(root)
        self.cursor=0;self.active=False;self.opened=False;self.last_receipt=None

    def open(self):
        # This activates already verified file records, never an OS serial handle.
        if self.opened: raise ValueError('Use a fresh file playback instance')
        self.opened=True;self.active=True

    def read(self):
        if not self.active: raise ValueError('File playback is stopped')
        if self.cursor==len(self.records):
            self.last_receipt=None
            return ReadResult('END',self.records[-1].elapsed_s,detail='End of saved capture; no device was connected')
        result=self.records[self.cursor];self.last_receipt=self.receipts[self.cursor];self.cursor+=1
        return result

    def close(self):
        self.active=False
