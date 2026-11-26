"""Pure offline TX/RX join. It cannot certify physical evidence or open a device."""
from collections import defaultdict
from copy import deepcopy
from . import DOMAIN,LABEL
from .events import (PROTOCOL,FLAGS,COVERAGE_SCHEMA,checked,validate,digest,check_config,CATALOG_SHA256)

RECEIVED='RECEIVED'
MISSED='ELIGIBLE_ATTEMPT_NOT_RECEIVED_WITH_VALID_COVERAGE'
UNKNOWN='UNKNOWN_TX_ATTEMPT'
UNCOVERED='UNKNOWN_CAPTURE_COVERAGE'
CENSORED='CENSORED'
DUPLICATE='DUPLICATE_RX_OBSERVATION'
UNMATCHED='UNMATCHED_RX'
PRESTART='NOT_ELIGIBLE_CONFIRMED_PRESTART_FAILURE'


def txkey(r):return (r['node_id'],r['boot_id'],r['attempt_id'])
def rxkey(r):return (r['tx_node'],r['tx_boot'],r['attempt_id'])


def unknown_result(reasons):
    return dict(protocol=PROTOCOL,evidence_domain=DOMAIN,evidence_label=LABEL,gate_pass=False,
        missing_reasons=sorted(set(reasons)),accounting_pdr=None,verified_eligible_attempts=None,matched_received=None,
        verified_physical_pdr=None,physical_missing_reasons=['SYNTHETIC_PROTOTYPE_NOT_PHYSICALLY_QUALIFIED'],
        segments=[],classifications=[],windows=[],duplicates=[],invalid_records=[],hardware_access=False,
        radio_control=False,training=False,model_updates=False)


def _unique(records,kind,errors):
    seen={};result=[];duplicates=[]
    for i,raw in enumerate(records):
        try:r=checked(raw,kind)
        except (ValueError,KeyError,TypeError,OverflowError) as exc:
            errors.append(f'INVALID_{kind.upper()}_RECORD[{i}]: {exc}');continue
        key=(r['node_id'],r['boot_id'],r['event_sequence']) if kind=='tx' else (r['rx_node'],r['rx_boot'],r['rx_event_id'])
        if key in seen:
            if seen[key]!=r: errors.append('CONFLICTING_'+kind.upper()+'_EVENT_ID:'+str(key))
            else:duplicates.append(dict(classification=DUPLICATE if kind=='rx' else 'DUPLICATE_TX_EVENT',identity=list(key),basis='IDENTICAL_LEDGER_RECORD'))
            continue
        seen[key]=r;result.append(r)
    return result,duplicates


def _continuous(values,first,last):
    first,last=int(first),int(last)
    # An explicitly empty RX ledger uses [1,0]; no range expansion is needed.
    if first<1 or last<first-1:return False
    return len(values)==last-first+1 and (not values or min(values)==first and max(values)==last)


def _attempt(events):
    ordered=sorted(events,key=lambda e:int(e['event_sequence']))
    reason=[];kinds=[e['event_type'] for e in ordered]
    times=[int(e['device_time_us']) for e in ordered]
    if times!=sorted(times): reason.append('TX_CLOCK_REGRESSION')
    first=ordered[0]
    immutable=['packet_id','configuration','payload_length','payload_sha256','firmware_id','catalog_sha256']
    if any(any(e[k]!=first[k] for k in immutable) for e in ordered):reason.append('CONFLICTING_ATTEMPT_METADATA')
    if kinds and kinds[0]=='SCHEDULED':kinds=kinds[1:]
    if kinds==['ATTEMPT_RESERVED','TX_FAILED'] and ordered[-1]['status']=='BEFORE_START':
        return dict(eligible=False,known_prestart=True,start=None,end=None,record=first,reasons=reason)
    expected=['ATTEMPT_RESERVED','TX_REQUESTED','TX_STARTED']
    eligible=kinds[:3]==expected
    if not eligible:reason.append('NO_VERIFIED_TX_STARTED_TRANSITION')
    if len(kinds)!=4 or kinds[:3]!=expected or kinds[-1] not in {'TX_COMPLETED','TX_FAILED','UNKNOWN_AFTER_RESET'}:
        reason.append('INCOMPLETE_OR_INVALID_TX_TRANSITION_CHAIN')
    if kinds and kinds[-1]=='TX_FAILED' and ordered[-1]['status']!='AFTER_START':reason.append('CONTRADICTORY_FAILURE_STAGE')
    if kinds and kinds[-1]=='UNKNOWN_AFTER_RESET':reason.append('UNKNOWN_AFTER_RESET')
    start=next((int(e['device_time_us']) for e in ordered if e['event_type']=='TX_STARTED'),None)
    end=int(ordered[-1]['device_time_us']) if kinds and kinds[-1] in {'TX_COMPLETED','TX_FAILED'} else None
    return dict(eligible=eligible,known_prestart=False,start=start,end=end,record=first,reasons=reason)


def _windows(rows,segment_id,gate_reasons,size=10):
    windows=[];pending=[];burst=0
    def finish(boundary=False):
        nonlocal pending
        if not pending:return
        missing=sorted(set(gate_reasons+[reason for r in pending for reason in r['reasons']]))
        count=len(pending);complete=count==size and not missing and not boundary
        if count<size:missing.append('INCOMPLETE_'+str(size)+'_ATTEMPT_WINDOW')
        windows.append(dict(window_id=segment_id+':window:'+str(len(windows)+1),segment_id=segment_id,
            evidence_label=LABEL,attempt_keys=[r['key'] for r in pending],candidate_attempts=count,
            attempts=count if complete else None,received=sum(r['classification']==RECEIVED for r in pending) if complete else None,
            complete=complete,censored=not complete,missing_reasons=sorted(set(missing)),
            accounting_pdr=sum(r['classification']==RECEIVED for r in pending)/count if complete else None,
            verified_physical_pdr=None,trailing_loss_burst=burst if complete else None,
            configuration=pending[0]['configuration'],chronology='TX_EVENT_SEQUENCE_WITHIN_VERIFIED_BOOT_SEGMENT'))
        pending=[]
    for row in rows:
        if row['classification']==PRESTART:continue
        if row['classification'] not in {RECEIVED,MISSED}:
            finish(True);pending=[row];finish(True);burst=0;continue
        burst=0 if row['classification']==RECEIVED else burst+1
        pending.append(row)
        if len(pending)==size:finish()
    finish()
    return windows


def account(bundle):
    result=unknown_result([]);errors=[]
    if type(bundle) is not dict or set(bundle)!={'protocol','evidence_domain','tx_events','rx_events','coverage'}:
        return unknown_result(['UNSUPPORTED_INPUT_OR_LEGACY_RX_ONLY: verified TX ledger and coverage are missing'])
    if bundle['protocol']!=PROTOCOL or bundle['evidence_domain']!=DOMAIN:
        return unknown_result(['UNSUPPORTED_PROTOCOL_OR_EVIDENCE_DOMAIN: physical admission is not implemented'])
    if any(type(bundle[k]) is not list or len(bundle[k])>20000 for k in ['tx_events','rx_events']):
        return unknown_result(['BOUNDED_RECORD_ARRAY_REQUIRED'])
    coverage=bundle['coverage']
    try:
        validate(coverage,COVERAGE_SCHEMA)
        if coverage['catalog_sha256']!=CATALOG_SHA256:errors.append('UNRECOGNIZED_CANONICAL_CATALOG')
        if digest(bundle['tx_events'])!=coverage['tx_ledger_sha256']:errors.append('TX_LEDGER_DIGEST_MISMATCH')
        if digest(bundle['rx_events'])!=coverage['rx_ledger_sha256']:errors.append('RX_LEDGER_DIGEST_MISMATCH')
        for segment in coverage['segments']:check_config(segment['configuration'])
    except (ValueError,KeyError,TypeError,OverflowError) as exc:
        return unknown_result(['INVALID_COVERAGE: '+str(exc)])
    tx,txdup=_unique(bundle['tx_events'],'tx',errors)
    rx,rxdup=_unique(bundle['rx_events'],'rx',errors)
    result['invalid_records']=[x for x in errors if x.startswith(('INVALID_TX','INVALID_RX','CONFLICTING'))]
    result['duplicates']=txdup+rxdup
    by_tx=defaultdict(list);by_rx=defaultdict(list)
    for r in tx:by_tx[txkey(r)].append(r)
    for r in rx:by_rx[rxkey(r)].append(r)
    # A boot is a global identity, even when coverage is split into segments.
    for kind,records in [('TX',tx),('RX',rx)]:
        boots=defaultdict(list)
        for r in records:
            key=(r['node_id'],r['boot_id']) if kind=='TX' else (r['rx_node'],r['rx_boot'])
            boots[key].append(r)
        for records_in_boot in boots.values():
            seq='event_sequence' if kind=='TX' else 'rx_event_id'
            ordered=sorted(records_in_boot,key=lambda e:int(e[seq]))
            if any(int(a['device_time_us'])>int(b['device_time_us']) for a,b in zip(ordered,ordered[1:])):
                errors.append(kind+'_CROSS_SEGMENT_BOOT_CLOCK_REGRESSION')
            if len({r['firmware_id'] for r in ordered})!=1:errors.append(kind+'_FIRMWARE_CHANGED_WITHIN_BOOT')
            if kind=='TX':
                attempts=[int(r['attempt_id']) for r in ordered if r['event_type']=='ATTEMPT_RESERVED']
                if attempts!=sorted(set(attempts)):errors.append('TX_CROSS_SEGMENT_ATTEMPT_REUSE_OR_ROLLOVER')
    intervals=defaultdict(list)
    for s in coverage['segments']:
        intervals[(s['rx_node'],s['rx_boot'])].append((int(s['receiver_start_us']),int(s['receiver_end_us'])))
    for ranges in intervals.values():
        ordered=sorted(ranges)
        if any(b[0]<a[1] for a,b in zip(ordered,ordered[1:])):errors.append('OVERLAPPING_RECEIVER_COVERAGE_SEGMENTS')
    assigned={};segment_ids=set();assigned_rx=set()
    for segment in coverage['segments']:
        sid=segment['segment_id'];seg_errors=[];rows=[]
        if sid in segment_ids:seg_errors.append('DUPLICATE_SEGMENT_ID')
        segment_ids.add(sid)
        for flag in FLAGS:
            if not segment['flags'][flag]:seg_errors.append('MISSING_'+flag.upper())
        ids=segment['declared_attempt_ids']
        if not ids:seg_errors.append('NO_DECLARED_ATTEMPTS')
        if list(map(int,ids))!=sorted(map(int,ids)):seg_errors.append('ATTEMPT_COUNTER_ROLLOVER_OR_REORDER_IN_SAME_BOOT')
        keys=[(segment['tx_node'],segment['tx_boot'],a) for a in ids]
        for key in keys:
            if key in assigned:seg_errors.append('AMBIGUOUS_CROSS_SEGMENT_ATTEMPT_IDENTITY')
            assigned[key]=sid
        seg_tx=[e for key in keys for e in by_tx[key]]
        tx_sequences={int(e['event_sequence']) for e in seg_tx}
        if not _continuous(tx_sequences,segment['tx_sequence_first'],segment['tx_sequence_last']):seg_errors.append('TX_JOURNAL_SEQUENCE_GAP_OR_BOUNDARY_MISMATCH')
        # Validate boot clock independently of caller input order.
        chronology=sorted(seg_tx,key=lambda e:int(e['event_sequence']))
        if any(int(a['device_time_us'])>int(b['device_time_us']) for a,b in zip(chronology,chronology[1:])):seg_errors.append('TX_BOOT_CLOCK_REGRESSION')
        firsts=[int(e['attempt_id']) for e in chronology if e['event_type']=='ATTEMPT_RESERVED']
        if firsts!=sorted(set(firsts)):seg_errors.append('TX_ATTEMPT_REUSE_OR_COUNTER_ROLLOVER')
        seg_rx=[e for e in rx if (e['rx_node'],e['rx_boot'])==(segment['rx_node'],segment['rx_boot'])
            and int(segment['rx_sequence_first'])<=int(e['rx_event_id'])<=int(segment['rx_sequence_last'])]
        if not _continuous({int(e['rx_event_id']) for e in seg_rx},segment['rx_sequence_first'],segment['rx_sequence_last']):seg_errors.append('RX_JOURNAL_SEQUENCE_GAP_OR_BOUNDARY_MISMATCH')
        rx_order=sorted(seg_rx,key=lambda e:int(e['rx_event_id']))
        if any(int(a['device_time_us'])>int(b['device_time_us']) for a,b in zip(rx_order,rx_order[1:])):seg_errors.append('RX_BOOT_CLOCK_REGRESSION')
        if int(segment['receiver_start_us'])>=int(segment['receiver_end_us']):seg_errors.append('INVALID_CAPTURE_BOUNDS')
        for key in keys:
            events=by_tx[key]
            if not events:
                rows.append(dict(key=list(key),classification=UNKNOWN,eligible_candidate=False,rx_matched=False,
                    configuration=segment['configuration'],reasons=['MISSING_TX_ATTEMPT_RECORDS']));continue
            attempt=_attempt(events);a=attempt['record'];reasons=list(attempt['reasons']);matched=[];outside=False
            if a['catalog_sha256']!=coverage['catalog_sha256']:reasons.append('CATALOG_IDENTITY_MISMATCH')
            if a['firmware_id']!=segment['tx_firmware_id']:reasons.append('TX_FIRMWARE_IDENTITY_MISMATCH')
            if a['configuration']!=segment['configuration']:reasons.append('AMBIGUOUS_CONFIGURATION_CHANGE')
            if attempt['eligible'] and attempt['end'] is not None:
                low=attempt['start']+segment['tx_to_rx_offset_us']-segment['clock_uncertainty_us']
                high=attempt['end']+segment['tx_to_rx_offset_us']+segment['clock_uncertainty_us']
                if low<int(segment['receiver_start_us']):reasons.append('CAPTURE_START_CENSORED');outside=True
                if high>int(segment['receiver_end_us']):reasons.append('CAPTURE_END_CENSORED');outside=True
            else:low=high=None
            for r in by_rx[key]:
                rid=(r['rx_node'],r['rx_boot'],r['rx_event_id'])
                if (r['rx_node'],r['rx_boot'])!=(segment['rx_node'],segment['rx_boot']):
                    reasons.append('RX_BOOT_OR_NODE_NOT_COVERED');continue
                assigned_rx.add(rid)
                if r not in seg_rx:reasons.append('RX_EVENT_OUTSIDE_DECLARED_JOURNAL')
                if (r['packet_id'],r['payload_length'],r['payload_sha256'])!=(a['packet_id'],a['payload_length'],a['payload_sha256']):
                    reasons.append('RX_PAYLOAD_ID_LENGTH_HASH_MISMATCH')
                if r['payload_reported_configuration']!=a['configuration']:reasons.append('CONFLICTING_PAYLOAD_CONFIGURATION')
                if any(r['receiver_configuration'][k]!=a['configuration'][k] for k in ('sf','bandwidth_khz','coding_rate_denominator')):
                    reasons.append('INCOMPATIBLE_RECEIVER_PHY')
                if r['firmware_id']!=segment['rx_firmware_id'] or r['catalog_sha256']!=coverage['catalog_sha256']:reasons.append('RX_FIRMWARE_OR_CATALOG_MISMATCH')
                if not all(r[k] for k in ('receiver_phy_verified','payload_valid','parser_valid')):reasons.append('RX_VALIDATION_INCOMPLETE')
                if low is None or not low<=int(r['device_time_us'])<=high:reasons.append('RX_TIME_OUTSIDE_MAPPED_ATTEMPT')
                matched.append(r)
            for r in matched[1:]:
                result['duplicates'].append(dict(classification=DUPLICATE,identity=[r['rx_node'],r['rx_boot'],r['rx_event_id']],
                    attempt_key=list(key),basis='ADDITIONAL_RX_EVENT_FOR_SAME_TX_ATTEMPT; NOT_PROOF_OF_RF_RETRANSMISSION'))
            if attempt['known_prestart'] and matched:reasons.append('RX_CONTRADICTS_PRESTART_FAILURE')
            if attempt['known_prestart']:classification=PRESTART
            elif not attempt['eligible'] or attempt['reasons']:classification=UNKNOWN
            elif outside:classification=CENSORED
            elif reasons or seg_errors or errors:classification=UNCOVERED
            else:classification=RECEIVED if matched else MISSED
            rows.append(dict(key=list(key),classification=classification,eligible_candidate=attempt['eligible'],
                rx_matched=bool(matched),rx_observation_count=len(matched),configuration=a['configuration'],
                reasons=sorted(set(reasons)),tx_start_us=attempt['start'],tx_end_us=attempt['end']))
        all_reasons=sorted(set(seg_errors+[reason for row in rows for reason in row['reasons']]+errors))
        candidates=[row for row in rows if row['eligible_candidate']]
        if not candidates:all_reasons.append('NO_ELIGIBLE_ATTEMPTS')
        valid=not all_reasons
        received=sum(row['rx_matched'] for row in candidates)
        result['segments'].append(dict(segment_id=sid,gate_pass=valid,missing_reasons=all_reasons,
            eligible_candidates=len(candidates),verified_eligible_attempts=len(candidates) if valid else None,
            matched_received=received if valid else None,accounting_pdr=received/len(candidates) if valid else None,
            tx_boot=segment['tx_boot'],rx_boot=segment['rx_boot'],classifications=rows))
        result['classifications'].extend(rows)
        result['windows'].extend(_windows(rows,sid,all_reasons))
    for key in set(by_tx)-set(assigned):
        errors.append('TX_ATTEMPT_OUTSIDE_DEFINED_COVERAGE:'+str(key))
        result['classifications'].append(dict(key=list(key),classification=CENSORED,reasons=['UNDECLARED_TX_ATTEMPT']))
    for r in rx:
        rid=(r['rx_node'],r['rx_boot'],r['rx_event_id'])
        if rid not in assigned_rx:
            errors.append('UNMATCHED_RX_IDENTITY:'+str(rid))
            result['classifications'].append(dict(key=list(rxkey(r)),classification=UNMATCHED,reasons=['NO_UNAMBIGUOUS_TX_JOIN']))
    missing=sorted(set(errors+[r for s in result['segments'] for r in s['missing_reasons']]))
    if not result['segments']:missing.append('NO_COVERAGE_SEGMENTS')
    # Cross-segment orphan/conflict discoveries invalidate all window admission.
    if errors:
        for s in result['segments']:
            s.update(gate_pass=False,verified_eligible_attempts=None,matched_received=None,accounting_pdr=None)
            s['missing_reasons']=sorted(set(s['missing_reasons']+errors))
        for w in result['windows']:
            w.update(complete=False,censored=True,accounting_pdr=None,attempts=None,received=None,trailing_loss_burst=None)
            w['missing_reasons']=sorted(set(w['missing_reasons']+errors))
    result['gate_pass']=not missing;result['missing_reasons']=missing
    if result['gate_pass']:
        n=sum(s['verified_eligible_attempts'] for s in result['segments']);r=sum(s['matched_received'] for s in result['segments'])
        result.update(verified_eligible_attempts=n,matched_received=r,accounting_pdr=r/n)
    return result


def validity_rules():
    return dict(protocol=PROTOCOL,prototype_domain=DOMAIN,physical_admission_implemented=False,
        evidence_label=LABEL,denominator='Unique durable ATTEMPT_RESERVED -> TX_REQUESTED -> TX_STARTED with MODE_TX readback; complete disposition and covered observation interval required for numeric PDR',
        numerator='Unique exact TX node + TX boot + uint64 attempt identity, matching packet/payload metadata, validated RX event',
        required_coverage_flags=FLAGS,required_structural_checks=['protocol and firmware identities','CRC32 and ledger SHA256',
            'bounded complete TX/RX journal sequences','unique identities or byte-identical duplicate suppression',
            'defined declared attempt list from TX evidence, never RX span','unambiguous boot/capture/config segmentation',
            'valid clock mapping with uncertainty and fully contained attempt observation interval','no unknown/censored/orphan/conflicting records'],
        physical_additional_gate=['separately qualified firmware and durability','independently validated coverage/clock provenance',
            'approved physical source adapter; no self-asserted evidence flags','explicit metric named local-radio-start-confirmed delivery, not independently measured RF emission'],
        on_failure=dict(accounting_pdr=None,verified_physical_pdr=None,display='VERIFIED PDR: UNKNOWN',missing_reasons='ALL_DETECTED_GATE_FAILURES'),
        classifications=[RECEIVED,MISSED,DUPLICATE,UNKNOWN,UNCOVERED,CENSORED,UNMATCHED,PRESTART],
        default_window_eligible_attempts=10,window_boundary='Never crosses transmitter boot, receiver boot, config revision or coverage segment',
        partial_window_pdr=None,synthetic_only_numeric_field='accounting_pdr',physical_pdr_always_null_in_phase8c=True)
