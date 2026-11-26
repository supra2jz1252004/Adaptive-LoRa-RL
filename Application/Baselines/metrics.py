"""Session-level statistics, explicit censoring and attempt-based cost accounting."""
from collections import Counter
from statistics import mean, median, stdev
from Application.Simulation.environment import REGIMES
from . import labels


def longest(values):
    count=best=0
    for value in values:
        count=count+1 if value else 0
        best=max(best,count)
    return best


def recovery_events(rows, required=2, target=.90):
    """Two target windows confirm recovery; unrecovered episodes stay censored."""
    events=[]
    for start in range(1,len(rows)):
        before,after=rows[start-1],rows[start]
        if before['regime']==after['regime']:
            continue
        kinds=[]
        if REGIMES[after['regime']][0]<REGIMES[before['regime']][0]:
            kinds.append('AFTER_DEGRADATION_WITHIN_REGIME')
        if before['regime']=='OUTAGE' and after['regime']!='OUTAGE':
            kinds.append('AFTER_OUTAGE_UNTIL_NEXT_OUTAGE_OR_END')
        for kind in kinds:
            end=start+1
            while end<len(rows) and (rows[end]['regime']==after['regime'] if kind.startswith('AFTER_DEGRADATION') else rows[end]['regime']!='OUTAGE'):
                end+=1
            streak=0;latency=None
            for offset,r in enumerate(rows[start:end],1):
                streak=streak+1 if r['meets_target'] else 0
                if streak>=required:
                    latency=offset;break
            events.append(dict(**labels(),session_id=after['session_id'],split=after['split'],seed=after['seed'],
                controller=after['controller'],window_size=after['window_size'],scenario=after['scenario'],
                regime=after['regime'],event_kind=kind,start_window=after['window_index'],
                horizon_windows=end-start,recovered=latency is not None,right_censored=latency is None,
                recovery_windows=latency,recovery_attempts=None if latency is None else latency*after['window_size'],
                confirmation_target=target,confirmation_windows=required,
                interpretation='Observed simulated window recovery, not physical confidence or certified control recovery'))
    return events


def summarize_session(rows, recovery=(), high_cost_threshold=.5):
    if not rows:
        raise ValueError('Metrics require at least one completed window')
    if any(r['provenance']!='SIMULATED' or not r['complete'] or r['censored'] for r in rows):
        raise ValueError('Benchmark metrics accept defined SIMULATED windows only')
    attempted=sum(r['attempts'] for r in rows);received=sum(r['received'] for r in rows)
    occupancy=Counter()
    losses=[];outages=[];previous=None
    for r in rows:
        occupancy[str(r['action_id'])]+=r['attempts']
        if previous is not None and r['window_index']!=previous+1:
            losses.append(False);outages.append(False)
        losses.extend(bit=='0' for bit in r['received_mask'])
        outages.append(r['outage'])
        previous=r['window_index']
    toa=sum(r['total_theoretical_airtime_s'] for r in rows)
    high=[r for r in rows if r['normalized_cost']>=high_cost_threshold]
    unknown_energy=sum(r['attempts'] for r in rows if r['estimated_radio_tx_energy_j_per_attempt'] is None)
    known_energy=sum(r['attempts']*(r['estimated_radio_tx_energy_j_per_attempt'] or 0) for r in rows)
    applied=[r for r in rows if r['switch_applied_after']]
    out=dict(attempted_packets=attempted,received_packets=received,simulated_pdr=received/attempted,
             completed_windows=len(rows),target_windows=sum(r['meets_target'] for r in rows),
             target_window_fraction=sum(r['meets_target'] for r in rows)/len(rows),
             below_target_windows=sum(not r['meets_target'] for r in rows),
             below_target_fraction=sum(not r['meets_target'] for r in rows)/len(rows),
             outage_windows=sum(r['outage'] for r in rows),outage_fraction=sum(r['outage'] for r in rows)/len(rows),
             max_consecutive_outage_windows=longest(outages),max_consecutive_lost_packets=longest(losses),
             mean_theoretical_airtime_ms=toa/attempted*1000,total_theoretical_airtime_s=toa,
             normalized_cost_mean=sum(r['normalized_cost']*r['attempts'] for r in rows)/attempted,
             mean_reward=mean(r['reward'] for r in rows),cumulative_reward=sum(r['reward'] for r in rows),
             switches=len(applied),escalations=sum(r['decision_reason']=='ESCALATE' for r in applied),
             downshifts=sum(r['decision_reason']=='DOWNSHIFT' for r in applied),
             fallbacks=sum(r['decision_reason']=='FALLBACK' for r in applied),
             fallback_triggers=sum(r['decision_reason'] in ('FALLBACK','FALLBACK_HOLD') for r in rows),
             occupancy_attempts=dict(sorted(occupancy.items(),key=lambda pair:int(pair[0]))),
             high_cost_windows=len(high),high_cost_attempt_fraction=sum(r['attempts'] for r in high)/attempted,
             high_cost_synthetic_seconds=sum(r['synthetic_duration_s'] for r in high),
             synthetic_elapsed_s=sum(r['synthetic_duration_s'] for r in rows),
             unknown_energy_attempts=unknown_energy,estimated_energy_known_component_j=known_energy,
             estimated_energy_total_j=None if unknown_energy else known_energy,
             energy_classification='PARTIALLY_UNKNOWN_DATASHEET_ESTIMATE' if unknown_energy else 'DATASHEET_TYPICAL_ESTIMATE',
             measured_energy_j=None,switching_overhead_s=None,switching_energy_j=None)
    out['high_cost_synthetic_time_fraction']=out['high_cost_synthetic_seconds']/out['synthetic_elapsed_s']
    for prefix,kind in [('degradation','AFTER_DEGRADATION_WITHIN_REGIME'),('post_outage','AFTER_OUTAGE_UNTIL_NEXT_OUTAGE_OR_END')]:
        events=[e for e in recovery if e['event_kind']==kind]
        observed=[e['recovery_windows'] for e in events if e['recovered']]
        out.update({prefix+'_events':len(events),prefix+'_recovered':len(observed),prefix+'_censored':len(events)-len(observed),
                    prefix+'_recovery_windows_mean':mean(observed) if observed else None,
                    prefix+'_recovery_attempts_mean':mean(e['recovery_attempts'] for e in events if e['recovered']) if observed else None})
    return out


def distribution(values):
    values=[v for v in values if v is not None]
    return dict(n=len(values),mean=mean(values) if values else None,median=median(values) if values else None,
                sd=stdev(values) if len(values)>1 else None,minimum=min(values) if values else None,maximum=max(values) if values else None)


NUMERIC_METRICS=(
    'attempted_packets','received_packets','simulated_pdr','completed_windows','target_windows','target_window_fraction',
    'below_target_windows','below_target_fraction','outage_windows','outage_fraction','max_consecutive_outage_windows',
    'max_consecutive_lost_packets','mean_theoretical_airtime_ms','total_theoretical_airtime_s','normalized_cost_mean',
    'mean_reward','cumulative_reward','switches','escalations','downshifts','fallbacks','fallback_triggers',
    'high_cost_attempt_fraction','high_cost_synthetic_seconds','high_cost_synthetic_time_fraction','synthetic_elapsed_s',
    'unknown_energy_attempts','estimated_energy_known_component_j','estimated_energy_total_j',
    'degradation_events','degradation_recovered','degradation_censored','degradation_recovery_windows_mean',
    'post_outage_events','post_outage_recovered','post_outage_censored','post_outage_recovery_windows_mean',
    'degradation_recovery_attempts_mean','post_outage_recovery_attempts_mean')


def aggregate(summaries, group_keys):
    groups={}
    for row in summaries:
        groups.setdefault(tuple(row[k] for k in group_keys),[]).append(row)
    result=[]
    for key,rows in sorted(groups.items()):
        out=dict(**labels(),**dict(zip(group_keys,key)),independent_sessions=len(rows))
        for metric in NUMERIC_METRICS:
            out.update({metric+'_'+stat:value for stat,value in distribution([r[metric] for r in rows]).items()})
        for metric in ('attempted_packets','received_packets','completed_windows','target_windows','outage_windows','switches','escalations','downshifts','fallbacks','total_theoretical_airtime_s','cumulative_reward'):
            out[metric+'_total']=sum(r[metric] for r in rows)
        occupancy=Counter()
        for r in rows:occupancy.update(r['occupancy_attempts'])
        out['occupancy_attempts']=dict(sorted(occupancy.items(),key=lambda pair:int(pair[0])))
        out['energy_total_j']=None if any(r['estimated_energy_total_j'] is None for r in rows) else sum(r['estimated_energy_total_j'] for r in rows)
        out['energy_scope']='RADIO_TX_ONLY_DATASHEET_ESTIMATE_OR_UNKNOWN'
        out['switch_overhead']='UNKNOWN_NOT_INCLUDED_IN_REWARD'
        out['uncertainty_unit']='INDEPENDENT_SIMULATED_SESSION_SEED_NOT_PACKET'
        result.append(out)
    return result
