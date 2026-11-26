"""Strict offline observation contract. Missing historical fields stay null."""
from copy import deepcopy
import math
from Application.Environment.actions import action
from . import MOCK, HISTORICAL, LABELS, SCHEMA

FIELDS = {'event_schema','source_mode','evidence_label','event_index','record_id',
    'source_session_id','source_run_id','segment_id','boot_id','timestamp','logical_time_s',
    'packet_id','payload_bytes','observed_configuration','configuration','is_attempt','received',
    'evidence_type','denominator_status','rssi_dbm','snr_db','quarantined','window_admissible',
    'censored','quality','regime','source_record','closed_window'}

def validate(event):
    if not isinstance(event,dict) or set(event)!=FIELDS: raise ValueError('Invalid event fields')
    e=deepcopy(event); mode=e['source_mode']
    if mode not in LABELS or e['evidence_label']!=LABELS[mode] or e['event_schema']!=SCHEMA:
        raise ValueError('Invalid event schema/provenance')
    for key in ['event_index','packet_id','payload_bytes']:
        value=e[key]
        if value is None and key!='event_index': continue
        if type(value) is not int or value<0: raise ValueError('Invalid '+key)
    for key in ['record_id','source_session_id','source_run_id','segment_id']:
        if not isinstance(e[key],str) or not e[key]: raise ValueError('Required identity: '+key)
    for key in ['boot_id','timestamp','regime']:
        if e[key] is not None and not isinstance(e[key],str): raise ValueError('Invalid '+key)
    for key in ['is_attempt','quarantined','window_admissible','censored']:
        if type(e[key]) is not bool: raise ValueError('Explicit boolean '+key)
    if e['received'] is not None and type(e['received']) is not bool: raise ValueError('Invalid received')
    cfg=e['observed_configuration']
    if cfg is not None:
        if e['configuration']!=action(cfg): raise ValueError('Catalog tuple mismatch')
    elif e['configuration'] is not None or e['is_attempt']: raise ValueError('Attempt needs observed catalog configuration')
    for key,lo,hi in [('rssi_dbm',-164,91),('snr_db',-32,31.75),('logical_time_s',0,1e15)]:
        value=e[key]
        if value is not None and (type(value) not in (float,int) or not math.isfinite(value) or not lo<=value<=hi):
            raise ValueError('Invalid '+key)
    if e['received'] is not True and (e['rssi_dbm'] is not None or e['snr_db'] is not None):
        raise ValueError('Only receptions may carry RX signals')
    allowed=({'DIRECT_RECEIVED','EXPLICIT_ATTEMPT_MISSED'} if mode==MOCK else
             {'DIRECT_RECEIVED','SEQUENCE_GAP_INFERRED','LEGACY_INFERRED_UNVERIFIED','DISCONTINUITY','UNKNOWN_CENSORED'})
    if e['evidence_type'] not in allowed: raise ValueError('Unsupported evidence type')
    attempt=e['evidence_type'] in {'DIRECT_RECEIVED','EXPLICIT_ATTEMPT_MISSED','SEQUENCE_GAP_INFERRED','LEGACY_INFERRED_UNVERIFIED'}
    if e['is_attempt']!=attempt or e['received']!=(e['evidence_type']=='DIRECT_RECEIVED' if attempt else None):
        raise ValueError('Outcome contradicts evidence')
    if e['window_admissible'] and (not attempt or e['quarantined']): raise ValueError('Unsafe window admission')
    if mode==MOCK:
        if e['denominator_status']!='EXPLICIT_SYNTHETIC_ATTEMPTS' or e['censored']: raise ValueError('Invalid mock denominator')
    elif e['denominator_status']!='UNVERIFIED_CENSORED' or not e['censored']:
        raise ValueError('Historical uncertainty must remain explicit')
    if not isinstance(e['quality'],dict) or not isinstance(e['source_record'],dict): raise ValueError('Provenance required')
    closure=e['closed_window']
    if closure is not None:
        if not isinstance(closure,dict) or not e['window_admissible']: raise ValueError('Invalid closure')
        if not isinstance(closure.get('window_id'),str) or not closure['window_id']: raise ValueError('Closure identity required')
        if type(closure.get('complete')) is not bool: raise ValueError('Closure completeness must be explicit')
        if type(closure.get('attempts')) is not int or not 1<=closure['attempts']<=10: raise ValueError('Invalid closure size')
        if type(closure.get('received')) is not int or not 0<=closure['received']<=closure['attempts']: raise ValueError('Invalid closure counts')
        if closure['complete'] and closure['attempts']!=10: raise ValueError('Complete closure requires 10 attempts')
    return e

def from_record(row, index, mode, *, closed_window=None):
    mock=mode==MOCK; cfg=row.get('config_id'); attempt=row['is_attempt']
    return validate(dict(event_schema=SCHEMA,source_mode=mode,evidence_label=LABELS[mode],event_index=index,
        record_id=row['record_id'],source_session_id=row.get('source_session_id','mock_seed_8100'),
        source_run_id=row.get('source_run_id','mock_run'),segment_id=row.get('segment_id','mock_segment'),
        boot_id=None,timestamp=row.get('timestamp'),logical_time_s=row.get('time_s'),packet_id=row.get('packet_id'),
        payload_bytes=32 if mock else None,observed_configuration=cfg,configuration=action(cfg) if cfg is not None else None,
        is_attempt=attempt,received=(row['evidence_type']=='DIRECT_RECEIVED') if attempt else None,
        evidence_type=row['evidence_type'],denominator_status='EXPLICIT_SYNTHETIC_ATTEMPTS' if mock else 'UNVERIFIED_CENSORED',
        rssi_dbm=row.get('rssi_dbm'),snr_db=row.get('snr_db'),quarantined=row['quarantined'],
        window_admissible=row.get('window_admissible',attempt and not row['quarantined']),censored=not mock,
        quality=dict(reason=row.get('reason'),gps_quality=row.get('gps_quality'),
                     missing_rssi=row.get('rssi_dbm') is None,missing_snr=row.get('snr_db') is None),
        regime=row.get('regime'),source_record=deepcopy(row),closed_window=deepcopy(closed_window)))
