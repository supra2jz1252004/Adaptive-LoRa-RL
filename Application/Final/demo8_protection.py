"""DEMO8-only, observation-based protection; no learner or serial authority.

Three consecutive unique packets must each have RSSI <= -100 dBm or SNR
margin <= 10 dB. Alternatively, two of the last three counter intervals must
contain losses. These are conservative warning heuristics, not calibrated
sensitivity/range or counterfactual target measurements. Training is unchanged.
"""
from dataclasses import dataclass
import math
from .profiles import DEMO8,config_by_id
from .hybrid_policy import SNR_REFERENCE
from .timing import packet_fresh_seconds

MODE='PROTECTIVE_LINK_ADAPTATION'
WARNING_RSSI=-100.
WARNING_MARGIN=10.
TARGET_MARGIN=6.

@dataclass(frozen=True)
class LinkSample:
    timestamp:float
    config:int
    boot:str
    epoch:int
    counter:int
    rssi:float
    snr:float

def assess(samples,current,now,profile):
    result=dict(active=False,reason='NEEDS_THREE_CONSECUTIVE_DEGRADATION_OBSERVATIONS',
                count=0,first_utc=None,last_utc=None,span_seconds=0.,missing_steps=0,
                minimum_margin_db=None,warning_rssi_dbm=WARNING_RSSI,
                warning_margin_db=WARNING_MARGIN,target_margin_db=TARGET_MARGIN)
    if profile!=DEMO8:return dict(result,reason='DEMO8_ONLY')
    rows=tuple(samples)[-4:]
    if len(rows)<3:return result
    fresh=packet_fresh_seconds(profile,current)
    if any(not all(type(v) in (int,float) and math.isfinite(v) for v in (r.timestamp,r.rssi,r.snr))
           or r.config!=current or not r.boot or type(r.epoch) is not int or type(r.counter) is not int
           or r.counter<1 or r.epoch<1 or not 0<=now-r.timestamp<=3*fresh for r in rows):
        return dict(result,reason='INVALID_PROTECTIVE_OBSERVATIONS')
    if not 0<=now-rows[-1].timestamp<=fresh:return dict(result,reason='STALE_PROTECTIVE_OBSERVATIONS')
    if any(a.boot!=b.boot or a.epoch!=b.epoch or b.counter<=a.counter or b.timestamp<=a.timestamp
           or b.timestamp-a.timestamp>fresh for a,b in zip(rows,rows[1:])):
        return dict(result,reason='DISCONTINUOUS_PROTECTIVE_OBSERVATIONS')
    reference=SNR_REFERENCE[config_by_id(current,profile).sf]
    weak=all(r.rssi<=WARNING_RSSI or r.snr-reference<=WARNING_MARGIN for r in rows[-3:])
    gaps=[b.counter-a.counter-1 for a,b in zip(rows,rows[1:])]
    losses=len(rows)==4 and sum(g>0 for g in gaps)>=2
    used=rows if losses else rows[-3:]
    return dict(result,active=weak or losses,
                reason='REPEATED_COUNTER_GAPS' if losses else 'THREE_CONSECUTIVE_WEAK_PACKETS' if weak else result['reason'],
                count=len(used),first_utc=used[0].timestamp,last_utc=used[-1].timestamp,
                span_seconds=used[-1].timestamp-used[0].timestamp,missing_steps=sum(gaps),
                minimum_margin_db=min(r.snr-reference for r in used))

def stronger(source,target):
    a,b=config_by_id(source,DEMO8),config_by_id(target,DEMO8)
    return (b.bandwidth_khz==a.bandwidth_khz and b.coding_rate_denominator==a.coding_rate_denominator
            and b.sf>=a.sf and b.tx_power_dbm>=a.tx_power_dbm
            and (b.sf>a.sf or b.tx_power_dbm>a.tx_power_dbm))

def order_targets(source,targets,minimum_margin):
    """Smallest airtime among sufficient-margin steps; otherwise greatest gain.

    SNR-reference/power differences are engineering proxies, never target data.
    The supervisor checks each proposed target's independent physical gates.
    """
    a=config_by_id(source,DEMO8)
    def rank(target):
        b=config_by_id(target,DEMO8)
        gain=SNR_REFERENCE[a.sf]-SNR_REFERENCE[b.sf]+b.tx_power_dbm-a.tx_power_dbm
        adequate=minimum_margin+gain>=TARGET_MARGIN
        return (not adequate,b.sf if adequate else -gain,b.tx_power_dbm,target)
    return sorted((i for i in targets if i!=source and stronger(source,i)),key=rank)
