"""Non-overlapping evidence windows within safe segments, including partials."""
from collections import Counter, defaultdict
from statistics import mean, median
from Application.Configuration_Control.catalog import by_id
from .core import merged_refs

def build(ctx):
    groups=defaultdict(list); unknown=Counter()
    for r in ctx.tables['attempt_evidence']:
        key=(r['source_session_id'],r['source_run_id'],r['segment_id'])
        if r['window_admissible']:groups[key].append(r)
        if r['evidence_type']=='UNKNOWN_CENSORED':unknown[key]+=1
    for key,rows in groups.items():
        for size in ctx.policy['window_sizes']:
            for offset in range(0,len(rows),size):
                chunk=rows[offset:offset+size]; first=chunk[0]; counts=Counter(r['evidence_type'] for r in chunk)
                if len({(r['config_hash'],r['floor'],r['place']) for r in chunk})!=1: raise ValueError('Unsafe window grouping')
                lost_streak=maximum=0
                for r in chunk:
                    lost_streak=0 if r['evidence_type']=='DIRECT_RECEIVED' else lost_streak+1; maximum=max(maximum,lost_streak)
                signals={}
                for source,name in [('rssi_dbm','rssi'),('snr_db','snr')]:
                    vals=[r[source] for r in chunk if r['evidence_type']=='DIRECT_RECEIVED']
                    for fn,op in [('mean',mean),('median',median),('min',min)]: signals[fn+'_'+name]=op(vals) if vals else None
                boundaries=[b for b in ctx.tables['boundary'] if b['source_session_id']==key[0] and b['source_run_id']==key[1] and key[2] in (b['segment_before'],b['segment_after'])]
                refs=merged_refs([ref for r in chunk for ref in r['lineage']]+[ref for b in boundaries for ref in b['lineage']])
                quality=('LEGACY_LEADING_METHOD_UNVERIFIED' if counts['LEGACY_INFERRED_UNVERIFIED'] else
                         'NOMINAL_TIMING_ASSUMPTION' if counts['TIMING_INFERRED'] else 'RECORDED_EVIDENCE_CONDITIONAL')
                complete=len(chunk)==size
                result=ctx.record('decision_window',first['lineage'][0],first['evidence_domain'],config=by_id(first['config_id']),refs=refs,
                    key=[key,size,offset],window_id='',segment_id=key[2],target_attempts=size,attempt_ids=[r['record_id'] for r in chunk],
                    start_attempt=first['packet_id'],end_attempt=chunk[-1]['packet_id'],floor=first['floor'],place=first['place'],
                    attempts=len(chunk),received=counts['DIRECT_RECEIVED'],inferred_lost=sum(counts[e] for e in ('SEQUENCE_GAP_INFERRED','TIMING_INFERRED','LEGACY_INFERRED_UNVERIFIED')),
                    explicit_missed=counts['EXPLICIT_ATTEMPT_MISSED'],unknown_count=None,unknown_interval_count=unknown[key] if offset==0 else 0,
                    pdr_observed=counts['DIRECT_RECEIVED']/len(chunk),maximum_consecutive_loss=maximum,no_reception=counts['DIRECT_RECEIVED']==0,
                    complete=complete,partial_reason=None if complete else 'SAFE_SEGMENT_ENDED',evidence_quality=quality,evidence_counts=dict(counts),
                    censored=True,usable_for_learning=False,usable_for_evaluation=False,**signals)
                result['window_id']=result['record_id']

def summarize(ctx):
    result={'by_domain':{},'discrepancies':ctx.discrepancies,'recovered_sessions':len(ctx.recoveries),
            'pdr_definition':'DIRECT_RECEIVED / admitted recorded attempts. Unknown intervals excluded; physical denominator incomplete.',
            'unknown_definition':'Counts are interval markers, not unknown packet cardinalities. Unknown != lost.',
            'learning_performed':False,'formal_evaluation_eligible_runs':0}
    for domain in sorted({r['evidence_domain'] for r in ctx.tables['session']}):
        evidence=[r for r in ctx.tables['attempt_evidence'] if r['evidence_domain']==domain]
        attempts=[r for r in evidence if r['is_attempt']]; received=sum(r['evidence_type']=='DIRECT_RECEIVED' for r in attempts)
        quality=[r for r in ctx.tables['run_quality'] if r['evidence_domain']==domain]
        stats=dict(clean_attempts=len(attempts),received=received,recorded_missed=len(attempts)-received,
                   recorded_attempt_pdr=received/len(attempts) if attempts else None,evidence_types=dict(Counter(r['evidence_type'] for r in evidence)),
                   run_count=len(quality),run_quality=dict(Counter(r['status'] for r in quality)),
                   quarantined_attempts=sum(r['quarantined'] for r in attempts),quarantined_runs=sum(r['status']=='QUARANTINE_PILOT' for r in quality),
                   gps_review_rows=[r['lineage'][0] for r in attempts if r['gps_quality']=='GPS_REVIEW_REQUIRED'],windows={})
        for size in ctx.policy['window_sizes']:
            rows=[w for w in ctx.tables['decision_window'] if w['evidence_domain']==domain and w['target_attempts']==size]
            stats['windows'][str(size)]=dict(total=len(rows),complete=sum(w['complete'] for w in rows),partial=sum(not w['complete'] for w in rows),
                partial_attempts=sum(w['attempts'] for w in rows if not w['complete']),censored=sum(w['censored'] for w in rows),
                zero_reception=sum(w['no_reception'] for w in rows),zero_reception_complete=sum(w['no_reception'] and w['complete'] for w in rows),
                pdr_at_least_90=sum(w['pdr_observed']>=.9 for w in rows),pdr_at_least_90_complete=sum(w['pdr_observed']>=.9 and w['complete'] for w in rows),
                represented_attempts=sum(w['attempts'] for w in rows),configuration_coverage=dict(Counter(str(w['config_id']) for w in rows)),
                location_coverage=dict(Counter(w['floor']+' / '+w['place'] for w in rows)),evidence_quality=dict(Counter(w['evidence_quality'] for w in rows)))
        result['by_domain'][domain]=stats
    return result
