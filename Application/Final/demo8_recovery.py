"""DEMO8 efficiency recovery from real counter anchors; no transport or training.

Five consecutive RSSI >= -90 dBm / source margin >= 12 dB observations,
plus eleven consecutive received counter anchors (10/10 inferred attempts).
Target projections require >= 12 dB margin and >= -95 dBm RSSI: respectively
2 dB and 5 dB clear of protective warning thresholds. These are engineering
heuristics, NOT measured target performance or statistical PDR confidence.
Weak observations restart the five-sample streak; gaps/identity changes must
age out of all ten counter intervals. Engine censorship/switching clears both.
"""
import math
from .profiles import DEMO8,config_by_id,catalog_ids
from .hybrid_policy import SNR_REFERENCE,rule_cost
from .timing import packet_fresh_seconds

MODE='EFFICIENCY_LINK_RECOVERY'
STRONG_RSSI=-90.
TARGET_RSSI=-95.
TARGET_MARGIN=12.

def targets(current):
    a=config_by_id(current,DEMO8)
    return sorted((i for i in catalog_ids(DEMO8) if i!=current
                   and config_by_id(i,DEMO8).sf<=a.sf
                   and config_by_id(i,DEMO8).tx_power_dbm<=a.tx_power_dbm
                   and rule_cost(i,DEMO8)<.9*rule_cost(current,DEMO8)),
                  key=lambda i:(rule_cost(i,DEMO8),i))

def assess(samples,current,now,profile):
    out=dict(active=False,reason='NEEDS_FIVE_STRONG_OBSERVATIONS_AND_10_SUCCESSFUL_COUNTER_STEPS',
             count=0,required_count=5,attempts=0,received=0,first_utc=None,last_utc=None,
             span_seconds=0.,anchor_counter=None,last_counter=None,minimum_snr_db=None,
             minimum_rssi_dbm=None,target_margin_db=TARGET_MARGIN,target_rssi_dbm=TARGET_RSSI,
             strong_rssi_dbm=STRONG_RSSI)
    if profile!=DEMO8:return dict(out,reason='DEMO8_ONLY')
    if not targets(current):return dict(out,reason='NO_LOWER_COST_NONINCREASING_SF_POWER_TARGET')
    rows=tuple(samples)[-11:]
    if not rows:return out
    fresh=packet_fresh_seconds(profile,current)
    if any(not all(type(v) in (int,float) and math.isfinite(v) for v in (r.timestamp,r.rssi,r.snr))
           or r.config!=current or not r.boot or type(r.epoch) is not int or r.epoch<1
           or type(r.counter) is not int or r.counter<1 or not 0<=now-r.timestamp<=10*fresh for r in rows):
        return dict(out,reason='INVALID_RECOVERY_OBSERVATIONS')
    if not 0<=now-rows[-1].timestamp<=fresh:return dict(out,reason='STALE_RECOVERY_OBSERVATIONS')
    if any(a.boot!=b.boot or a.epoch!=b.epoch or b.counter<=a.counter or not 0<b.timestamp-a.timestamp<=fresh
           for a,b in zip(rows,rows[1:])):return dict(out,reason='DISCONTINUOUS_RECOVERY_OBSERVATIONS')
    reference=SNR_REFERENCE[config_by_id(current,profile).sf]
    streak=[]
    for r in reversed(rows[-5:]):
        if r.rssi<STRONG_RSSI or r.snr-reference<TARGET_MARGIN:break
        streak.append(r)
    out.update(count=len(streak),last_utc=rows[-1].timestamp,
               first_utc=streak[-1].timestamp if streak else None,
               span_seconds=rows[-1].timestamp-streak[-1].timestamp if streak else 0.)
    if len(rows)<11:return out
    if any(b.counter-a.counter!=1 for a,b in zip(rows,rows[1:])):
        return dict(out,reason='RECENT_COUNTER_LOSS_BLOCKS_RECOVERY')
    out.update(attempts=10,received=10,anchor_counter=rows[0].counter,last_counter=rows[-1].counter)
    if len(streak)<5:return dict(out,reason='NEEDS_FIVE_CONSECUTIVE_STRONG_OBSERVATIONS')
    # A downward SNR trend of more than 1 dB across the streak resets readiness.
    trend=sum(r.snr for r in rows[-2:])/2-sum(r.snr for r in rows[-5:-3])/2
    if trend<-1:return dict(out,reason='RECOVERY_SIGNAL_TREND_UNSTABLE')
    return dict(out,active=True,reason='FIVE_STRONG_OBSERVATIONS_AND_ROLLING_10_OF_10',
                minimum_snr_db=min(r.snr for r in streak),minimum_rssi_dbm=min(r.rssi for r in streak))

def projection(assessment,current,target):
    if not assessment['active'] or target is None:return None
    a,b=config_by_id(current,DEMO8),config_by_id(target,DEMO8)
    power_delta=b.tx_power_dbm-a.tx_power_dbm
    return dict(target=target,projected_rssi_dbm=assessment['minimum_rssi_dbm']+power_delta,
                projected_margin_db=assessment['minimum_snr_db']+power_delta-SNR_REFERENCE[b.sf],
                heuristic=True)

def target_errors(assessment,current,target,control_airtime_ms):
    if target not in targets(current):return ['RECOVERY_TARGET_NOT_LOWER_COST_WITHOUT_SF_POWER_INCREASE']
    projected=projection(assessment,current,target)
    if not projected:return ['RECOVERY_EVIDENCE_INCOMPLETE']
    errors=[]
    if projected['projected_rssi_dbm']<TARGET_RSSI:errors.append('PROJECTED_TARGET_RSSI_HEADROOM_INSUFFICIENT')
    if projected['projected_margin_db']<TARGET_MARGIN:errors.append('PROJECTED_TARGET_SNR_HEADROOM_INSUFFICIENT')
    old,new=rule_cost(current,DEMO8),rule_cost(target,DEMO8)
    if (old-new-.07*control_airtime_ms/30)/old<.10:errors.append('TEN_PERCENT_COST_HYSTERESIS')
    return errors
