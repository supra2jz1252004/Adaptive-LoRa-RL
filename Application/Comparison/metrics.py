"""Recompute descriptive metrics from existing outcomes; no channel generation."""
from collections import Counter,defaultdict
from statistics import mean,median,stdev
import math,re
from . import labels

def near(a,b,tolerance=1e-9):
    if isinstance(a,bool) or isinstance(b,bool):return a==b
    if a is None or b is None:return a is b
    return math.isclose(a,b,rel_tol=tolerance,abs_tol=tolerance)
def distribution(values):
    v=[x for x in values if x is not None]
    if any(not math.isfinite(x) for x in v):raise ValueError('Nonfinite statistic')
    return dict(n=len(v),mean=mean(v) if v else None,median=median(v) if v else None,
                sd=stdev(v) if len(v)>1 else None,minimum=min(v) if v else None,maximum=max(v) if v else None)
def verify_window(r):
    if r['provenance']!='SIMULATED' or not r['complete'] or r['censored']:raise ValueError('Unsupported outcome evidence')
    n=r['attempts'];rx=r['received'];p=rx/n
    if n<=0 or rx!=r['received_mask'].count('1') or len(r['received_mask'])!=n:raise ValueError('Window denominator/count differs')
    if not near(p,r['pdr']) or r['meets_target']!=(p>=.9) or r['outage']!=(rx==0):raise ValueError('PDR/target/outage disagreement')
    cost=r['theoretical_airtime_ms']/2269.184
    reward=(1-cost) if p>=.9 else -1-4*(.9-p)/.9-cost
    if not near(cost,r['normalized_cost']) or not near(reward,r['reward']) or not near(r['total_theoretical_airtime_s'],n*r['theoretical_airtime_ms']/1000):raise ValueError('Frozen cost/reward inconsistency')
    if r['action']['tx_power_dbm'] in [10,14] and r['estimated_radio_tx_energy_j_per_attempt'] is not None:raise ValueError('Unknown electrical energy was filled')
def session_metrics(rows,source,desc,recovery):
    rows=sorted(rows,key=lambda r:r['window_index']);size=desc['window_size']
    for r in rows:verify_window(r)
    n=sum(r['attempts'] for r in rows);rx=sum(r['received'] for r in rows);count=len(rows)
    actions=[r['action_id'] for r in rows];switches=sum(a!=b for a,b in zip(actions,actions[1:]))
    if sum(r['switch_applied_after'] for r in rows)!=switches or rows[-1]['switch_applied_after']:raise ValueError('Applied switching chronology differs')
    for before,after in zip(rows,rows[1:]):
        if before['switch_applied_after']!=(before['action_id']!=after['action_id']):raise ValueError('Incorrect switch location')
    toa=sum(r['total_theoretical_airtime_s'] for r in rows);reward=sum(r['reward'] for r in rows)
    target=sum(r['meets_target'] for r in rows);zero=sum(r['received']==0 for r in rows)
    checks=dict(attempted_packets=n,received_packets=rx,simulated_pdr=rx/n,completed_windows=count,target_windows=target,
        target_window_fraction=target/count,outage_windows=zero,mean_theoretical_airtime_ms=toa/n*1000,
        total_theoretical_airtime_s=toa,normalized_cost_mean=sum(r['normalized_cost']*r['attempts'] for r in rows)/n,
        mean_reward=reward/count,cumulative_reward=reward,switches=switches)
    for k,v in checks.items():
        if not near(v,source[k]):raise ValueError('Frozen session metric differs: '+k)
    if n!=360 or count!=360//size:raise ValueError('Wrong session size')
    if source['measured_energy_j'] is not None or source['switching_overhead_s'] is not None:raise ValueError('Unexpected measurement claim')
    for prefix in ['post_outage','degradation']:
        events=[e for e in recovery if e['event_kind'].startswith('AFTER_OUTAGE' if prefix=='post_outage' else 'AFTER_DEGRADATION')]
        recovered=[e for e in events if e['recovered']]
        if source[prefix+'_events']!=len(events) or source[prefix+'_recovered']!=len(recovered) or source[prefix+'_censored']!=len(events)-len(recovered):raise ValueError('Recovery counts differ')
        for e in events:
            if e['recovered']:
                if e['right_censored'] or e['recovery_windows']<2 or e['recovery_attempts']!=e['recovery_windows']*size:raise ValueError('Invalid recovery latency')
            elif not e['right_censored'] or e['recovery_windows'] is not None or e['recovery_attempts'] is not None:raise ValueError('Censored recovery changed')
        for suffix,field in [('windows','recovery_windows'),('attempts','recovery_attempts')]:
            if not near(source[f'{prefix}_recovery_{suffix}_mean'],mean(e[field] for e in recovered) if recovered else None):raise ValueError('Recovery average differs')
    occupancy=Counter()
    for r in rows:occupancy[str(r['action_id'])]+=r['attempts']
    if dict(occupancy)!=source['occupancy_attempts']:raise ValueError('Action occupancy differs')
    mask=''.join(r['received_mask'] for r in rows);bursts=[len(x) for x in re.findall('0+',mask)]
    if max(bursts,default=0)!=source['max_consecutive_lost_packets']:raise ValueError('Loss burst differs')
    return dict(**labels(),**{k:v for k,v in desc.items() if k not in ['sessions','windows','recovery']},
                session_id=source['session_id'],seed=source['seed'],scenario=source['scenario'],channel_sha256=source['channel_sha256'],
                attempts=n,received=rx,windows=count,target_windows=target,zero_rx_windows=zero,pdr=rx/n,target_fraction=target/count,
                zero_rx_fraction=zero/count,mean_airtime_ms=toa/n*1000,total_airtime_s=toa,normalized_cost=checks['normalized_cost_mean'],
                mean_reward=reward/count,cumulative_reward=reward,switches=switches,decision_count=count-1,
                repeated_action_decisions=count-1-switches,mean_dwell_windows=count/(switches+1),
                immediate_reversals=sum(a==c and a!=b for a,b,c in zip(actions,actions[1:],actions[2:])),
                high_cost_attempts=sum(r['attempts'] for r in rows if r['normalized_cost']>=.5),occupancy_attempts=dict(occupancy),
                loss_burst_count=len(bursts),mean_loss_burst_packets=mean(bursts) if bursts else None,max_loss_burst_packets=max(bursts,default=0),
                estimated_energy_total_j=source['estimated_energy_total_j'],measured_energy_j=None,
                **{k:source[k] for k in source if k.startswith(('post_outage_','degradation_'))})
def summarize(records):
    if not records:raise ValueError('Empty group')
    first=records[0];n=sum(r['attempts'] for r in records);rx=sum(r['received'] for r in records);w=sum(r['windows'] for r in records)
    result=dict(**labels(),controller=first['controller'],variant=first['variant'],source_phase=first['source_phase'],source_model_id=first['source_model_id'],
                window_size=first['window_size'],primary=first['primary'],learner_seed=first['learner_seed'],epoch=first['epoch'],gamma=first['gamma'],discount=first['discount'],
                independent_sessions=len(records),attempts=n,received=rx,windows=w,pdr=rx/n,target_windows=sum(r['target_windows'] for r in records),
                target_fraction=sum(r['target_windows'] for r in records)/w,zero_rx_windows=sum(r['zero_rx_windows'] for r in records),
                below_target_windows=w-sum(r['target_windows'] for r in records),total_airtime_s=sum(r['total_airtime_s'] for r in records),
                mean_airtime_ms=sum(r['total_airtime_s'] for r in records)/n*1000,normalized_cost=sum(r['normalized_cost']*r['attempts'] for r in records)/n,
                mean_reward=sum(r['cumulative_reward'] for r in records)/w,cumulative_reward=sum(r['cumulative_reward'] for r in records),
                switches=sum(r['switches'] for r in records),switches_per_session=mean(r['switches'] for r in records),
                high_cost_attempt_share=sum(r['high_cost_attempts'] for r in records)/n,
                mean_session_max_loss_burst_packets=mean(r['max_loss_burst_packets'] for r in records),max_loss_burst_packets=max(r['max_loss_burst_packets'] for r in records),
                estimated_energy_total_j=None if any(r['estimated_energy_total_j'] is None for r in records) else sum(r['estimated_energy_total_j'] for r in records),
                measured_energy_j=None,switching_overhead_measured_ms=None,uncertainty_unit='INDEPENDENT_SIMULATED_TEST_SESSION')
    for metric in ['pdr','target_fraction','zero_rx_windows','mean_airtime_ms','switches','mean_reward']:
        result.update({metric+'_session_'+k:v for k,v in distribution([r[metric] for r in records]).items()})
    for prefix in ['post_outage','degradation']:
        for name in ['events','recovered','censored']:result[prefix+'_'+name]=sum(r[prefix+'_'+name] for r in records)
        result[prefix+'_recovered_fraction']=result[prefix+'_recovered']/result[prefix+'_events'] if result[prefix+'_events'] else None
        for suffix in ['windows','attempts']:
            # Preserve original equal-session conditional mean, explicitly named.
            result[f'{prefix}_recovery_{suffix}_conditional_mean']=distribution([r[f'{prefix}_recovery_{suffix}_mean'] for r in records])['mean']
    return result
def derive(data):
    all_records=[];aggregates=[]
    for b in data['bundles'].values():
        sessions=[]
        for s in sorted(b['sessions'],key=lambda r:r['session_id']):
            rows=[r for r in b['windows'] if r['session_id']==s['session_id']]
            events=[r for r in b['recovery'] if r['session_id']==s['session_id']]
            sessions.append(session_metrics(rows,s,b,events))
        all_records+=sessions;aggregates.append(summarize(sessions))
    primary=[next(r for r in aggregates if r['primary'] and r['controller']==c) for c in data['config']['controllers']]
    return all_records,aggregates,primary
def regime_metrics(primary_bundles):
    rows=[]
    for b in primary_bundles:
        for regime in ['STRONG','MODERATE','WEAK','VERY_WEAK','OUTAGE','RECOVERY','NON_OUTAGE_DIAGNOSTIC']:
            selected=[r for r in b['windows'] if (r['regime']!='OUTAGE' if regime=='NON_OUTAGE_DIAGNOSTIC' else r['regime']==regime)]
            n=sum(r['attempts'] for r in selected);rx=sum(r['received'] for r in selected);w=len(selected)
            rows.append(dict(**labels(),controller=b['controller'],regime=regime,diagnostic_only=True,
                aggregation='POOLED_COUNTS_NOT_UNWEIGHTED_SESSION_PERCENTAGES',independent_sessions=len({r['session_id'] for r in selected}),
                attempts=n,received=rx,windows=w,pdr=rx/n,target_windows=sum(r['meets_target'] for r in selected),
                target_fraction=sum(r['meets_target'] for r in selected)/w,zero_rx_windows=sum(r['outage'] for r in selected),
                mean_airtime_ms=sum(r['total_theoretical_airtime_s'] for r in selected)/n*1000,
                mean_reward=mean(r['reward'] for r in selected),primary_outages_retained=True))
    return rows
def switching_sensitivity(primary,penalties):
    return [dict(**labels(),controller=r['controller'],scenario='HYPOTHETICAL_NOT_MEASURED',penalty_per_switch_ms=p,
        applied_switches=r['switches'],attempts=r['attempts'],original_mean_airtime_ms=r['mean_airtime_ms'],
        hypothetical_total_overhead_ms=p*r['switches'],hypothetical_overhead_per_attempt_ms=p*r['switches']/r['attempts'],
        airtime_plus_hypothetical_overhead_ms_per_attempt=r['mean_airtime_ms']+p*r['switches']/r['attempts'],
        original_reward_unchanged=True,original_toa_unchanged=True,measured_overhead_ms=None) for r in primary for p in penalties]
