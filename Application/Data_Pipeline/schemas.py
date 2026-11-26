"""Executable, documented table schemas. CSV empty cells mean null, never zero."""
import math
from . import PIPELINE_VERSION, SCHEMA_VERSION

EVIDENCE = {'DIRECT_RECEIVED', 'SEQUENCE_GAP_INFERRED', 'TIMING_INFERRED',
            'EXPLICIT_ATTEMPT_MISSED', 'LEGACY_INFERRED_UNVERIFIED',
            'UNKNOWN_CENSORED', 'REJECTED_INPUT', 'DUPLICATE', 'DISCONTINUITY', 'PRESTART_EXCLUDED'}
MISSED = {'SEQUENCE_GAP_INFERRED', 'TIMING_INFERRED', 'EXPLICIT_ATTEMPT_MISSED', 'LEGACY_INFERRED_UNVERIFIED'}
QUALITY = {'ACCEPT_EXPLORATORY', 'QUARANTINE_PILOT', 'CENSORED', 'MIXED_LOCATION',
           'REVIEW_REQUIRED', 'FORMAL_EVALUATION_ELIGIBLE'}

def fields(spec):
    return {name: {'type': typ.rstrip('?'), 'nullable': typ.endswith('?'), 'description': desc}
            for name, typ, desc in spec}

COMMON = fields([
 ('schema_name','str','Table schema name.'), ('schema_version','str','Table schema version.'),
 ('pipeline_version','str','Producer pipeline version.'), ('record_id','str','Stable content-derived row identifier.'),
 ('generated_utc','str','UTC generation time; retained on an identical rerun.'),
 ('source_file','str','Primary project-relative source file; additional sources are in lineage.'),
 ('source_sha256','str','SHA-256 of exact original primary source bytes.'),
 ('source_session_id','str','Original session ID, or explicitly synthetic historical file container ID.'),
 ('source_run_id','str?','Original run ID; null for session-only records.'),
 ('source_ref','str','Primary reference: csv physical line, JSONL physical line, or document.'),
 ('config_hash','str?','SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple.'),
 ('pipeline_config_hash','str','SHA-256 of canonical pipeline policy JSON.'),
 ('evidence_domain','str','HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports.'),
 ('lineage','list','Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references.'),
])
RADIO = fields([(k,'int?',d) for k,d in [
 ('config_id','Legacy configuration index 1..72, not an RL action.'), ('sf','Spreading factor.'),
 ('bandwidth_khz','Bandwidth in kHz.'), ('coding_rate_denominator','Denominator of coding rate 4/N.'),
 ('tx_power_dbm','Configured transmit power dBm; not a measured power.')]])
TABLES = {}
def table(name, spec, radio=False):
    TABLES[name] = COMMON | (RADIO if radio else {}) | fields(spec)

table('attempt_evidence', [
 ('segment_id','str','Stable safe-continuity segment; label changes also split segments.'),
 ('packet_id','int?','Original or explicitly inferred uint32 ID; null for unknown intervals.'),
 ('evidence_type','str','Classification; UNKNOWN_CENSORED is never an attempt or a loss.'),
 ('is_attempt','bool','Whether admitted to the recorded-attempt denominator.'),
 ('legacy_received','int?','Unchanged original CSV 0/1 designation; null for new sessions.'),
 ('timestamp','str?','Original observation timestamp, unconverted; no timestamps invented for losses.'),
 ('floor','str','Original recorded label; not a verified physical position.'), ('place','str','Original place label.'),
 ('gps_fix','int?','Original/decoded GPS fix 0/1; null if unavailable.'),
 ('latitude','float?','Original/decoded latitude degrees; retained even if questionable.'),
 ('longitude','float?','Original/decoded longitude degrees; retained even if questionable.'),
 ('satellites','int?','Original/decoded satellite count.'),
 ('rssi_dbm','float?','Decoded RSSI dBm; null on all non-reception records.'),
 ('snr_db','float?','Decoded SNR dB; null on all non-reception records.'),
 ('gps_quality','str','NO_FIX, GPS_REVIEW_REQUIRED, UNVERIFIED_FIX, or NOT_AVAILABLE. No distance admission.'),
 ('quarantined','bool','Inherited pilot quarantine, based on protocol adequacy, never PDR.'),
 ('window_admissible','bool','Admitted attempt outside pilot quarantine; does not imply learning eligibility.'),
 ('reason','str','Evidence admission or exclusion explanation.'),
 ('original_row','dict?','All original CSV strings unchanged; null for journal-derived evidence.'),
], True)
table('transport_event', [('event_kind','str','Original event kind, including accounting/diagnostic records.'),
 ('observed_monotonic','float','Original finite monotonic observation time.'),
 ('epoch_id','str','Original host observation epoch, not proof of a physical boot.'),
 ('payload','dict','Original event payload; raw bytes retained as hex by the Phase 1 producer.')])
table('session', [('session_kind','str','PHASE1_JOURNAL or HISTORICAL_FILE_CONTAINER (not a physical session).'),
 ('started_utc','str?','Original start timestamp; null if historical physical start is unknown.'),
 ('completion_status','str','Completed, absent, invalid, interrupted, or historical unknown.'),
 ('recovery_required','bool','Whether journal/completion defects require explicit recovery.'),
 ('issues','list','Inspection findings; source evidence is never overwritten.')])
table('run', [('segment_ids','list','Ordered derived segments, retaining this original run ID.'),
 ('attempts','int','Recorded admitted attempts including quarantined rows.'), ('received','int','Direct receptions.'),
 ('inferred_lost','int','Recorded missed attempts, with type distinctions in evidence table.'),
 ('unknown_interval_count','int','Number of explicit unknown markers; not number of lost packets.'),
 ('denominator_complete','bool','False: total physical transmissions cannot be certified by this pipeline.'),
 ('floor_labels','list','Recorded floor labels in encounter order.'), ('flags','list','Evidence-quality limitations.')])
table('boundary', [('segment_before','str?','Segment ending at this boundary.'),
 ('segment_after','str?','Segment beginning at this boundary.'), ('reason','str','Reason inference/windows must stop.'),
 ('physical_boot_confirmed','bool','True only for an explicit simulated boot, never an ID heuristic.'),
 ('unknown_cardinality','bool','Whether unobserved attempts have unknown cardinality.')])
table('run_quality', [('status','str','Protocol/evidence status, independent of PDR.'),
 ('reasons','list','Decision reasons and limitations.'), ('quarantine_source','dict?','Exact prior decision source reference.'),
 ('usable_for_learning','bool','False until a separately approved experimental admission policy exists.'),
 ('usable_for_evaluation','bool','False; no formal evaluation admission in Phase 2.')])
table('split_metadata', [('group_run','str','All segments from one run must remain grouped.'),
 ('group_session','str','Physical session where known, otherwise historical file container.'),
 ('group_day','str?','Original recorded calendar day; historical timezone not certified.'),
 ('group_route','str?','Explicit route if recorded; null otherwise, never inferred from floor.'),
 ('assignment','str','UNASSIGNED: no training or splitting performed.')])
table('decision_window', [('window_id','str','Same stable identifier as record_id.'),
 ('segment_id','str','One safe-continuity segment only.'), ('target_attempts','int','Requested window size 5, 10 or 20.'),
 ('attempt_ids','list','Ordered clean evidence record IDs; every admitted row appears once per size.'),
 ('start_attempt','int','First packet ID in this window.'), ('end_attempt','int','Last packet ID in this window.'),
 ('floor','str','One recorded floor label.'), ('place','str','One recorded place label.'),
 ('attempts','int','Received plus recorded missed attempts; unknowns excluded.'),
 ('received','int','DIRECT_RECEIVED count.'), ('inferred_lost','int','Sequence, timing or legacy unverified loss count.'),
 ('explicit_missed','int','Simulator-supported explicit missed attempts.'),
 ('unknown_count','int?','Null when denominator completeness is unknown; never treated as zero losses.'),
 ('unknown_interval_count','int','Unknown markers attached at segment edges; interval cardinality remains unknown.'),
 ('pdr_observed','float','received / attempts; descriptive recorded-evidence ratio, not certified physical PDR.'),
 ('mean_rssi','float?','Mean of direct-reception RSSI only, dBm.'), ('median_rssi','float?','Median received RSSI, dBm.'),
 ('min_rssi','float?','Minimum received RSSI, dBm.'), ('mean_snr','float?','Mean received SNR, dB.'),
 ('median_snr','float?','Median received SNR, dB.'), ('min_snr','float?','Minimum received SNR, dB.'),
 ('maximum_consecutive_loss','int','Longest run of admitted missed attempts within this window.'),
 ('no_reception','bool','Zero receptions among positive admitted attempt count; never a silent unknown interval.'),
 ('complete','bool','Exactly target_attempts recorded attempts; does not certify a physical denominator.'),
 ('partial_reason','str?','Reason fewer than target attempts; null for complete windows.'),
 ('evidence_quality','str','Conditional evidence category; leading legacy/timing assumptions distinguished.'),
 ('evidence_counts','dict','Count by evidence type, including explicit simulator support.'),
 ('censored','bool','True because physical attempt denominator is not certified.'),
 ('usable_for_learning','bool','False pending future admission protocol.'),
 ('usable_for_evaluation','bool','False in Phase 2.')], True)

class PipelineError(Exception):
    """An explicit, actionable offline pipeline failure."""

def validate(name, row):
    spec = TABLES[name]
    if set(row) != set(spec): raise PipelineError(f'{name}: columns differ: {set(row)^set(spec)}')
    types = {'str':str, 'int':int, 'float':(int,float), 'bool':bool, 'dict':dict, 'list':list}
    for key, field in spec.items():
        value = row[key]
        if value is None and field['nullable']: continue
        if (not isinstance(value,types[field['type']]) or
            field['type'] in {'int','float'} and isinstance(value,bool)):
            raise PipelineError(f'{name}.{key}: invalid {value!r}')
        if isinstance(value,float) and not math.isfinite(value): raise PipelineError('Nonfinite number')
    if row['schema_name'] != name or row['schema_version'] != SCHEMA_VERSION or row['pipeline_version'] != PIPELINE_VERSION:
        raise PipelineError('Unsupported schema/version')
    if not row['lineage']: raise PipelineError('Missing lineage')
    for ref in row['lineage']:
        if set(ref) != {'source_file','source_sha256','source_ref','session_id','run_id','packet_id'}:
            raise PipelineError('Invalid lineage shape')
        if len(ref['source_sha256']) != 64: raise PipelineError('Invalid source hash')
    if name == 'attempt_evidence':
        e=row['evidence_type']
        if e not in EVIDENCE or row['is_attempt'] != (e in MISSED | {'DIRECT_RECEIVED'}): raise PipelineError('Evidence/attempt mismatch')
        if e != 'DIRECT_RECEIVED' and any(row[k] is not None for k in ('rssi_dbm','snr_db')): raise PipelineError('Signal on non-reception')
        if e == 'DIRECT_RECEIVED' and (row['rssi_dbm'] is None or row['snr_db'] is None or not -164 <= row['rssi_dbm'] <=91 or not -32 <= row['snr_db'] <=31.75): raise PipelineError('Invalid decoded signal')
        if row['is_attempt'] and (row['packet_id'] is None or not 0<=row['packet_id']<=2**32-1 or row['config_id'] is None): raise PipelineError('Attempt without valid packet/config')
        if row['window_admissible'] != (row['is_attempt'] and not row['quarantined']): raise PipelineError('Window admission mismatch')
    if name == 'run_quality' and row['status'] not in QUALITY: raise PipelineError('Invalid quality')
    if name == 'decision_window':
        if row['attempts'] != row['received']+row['inferred_lost']+row['explicit_missed'] or row['attempts'] != len(row['attempt_ids']) or row['attempts']<=0: raise PipelineError('Window denominator mismatch')
        if row['pdr_observed'] != row['received']/row['attempts']: raise PipelineError('PDR mismatch')
        if row['unknown_count'] is not None or not row['censored']: raise PipelineError('Unsupported complete denominator claim')
