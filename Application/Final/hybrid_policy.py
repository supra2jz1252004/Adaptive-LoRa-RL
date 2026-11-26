"""Past-measurement features and an independent, explicitly heuristic cold start."""
from dataclasses import dataclass,asdict
from .profiles import BASE,config_by_id,catalog_ids
from .learning import cost

VERSION='HYBRID_POLICY_1'
# Tunable engineering references, not a calibrated sensitivity or range guarantee.
SNR_REFERENCE={7:-7.5,8:-10.,9:-12.5,10:-15.,11:-17.5,12:-20.}

def features(samples,previous,current,scenario,profile=BASE):
    recent=list(samples)[-8:]
    def smooth(key):
        value=None
        for row in recent:value=row[key] if value is None else .35*row[key]+.65*value
        return value
    snr=smooth('snr_db');rssi=smooth('rssi_dbm');c=config_by_id(current,profile)
    trend=(sum(r['snr_db'] for r in recent[-3:])/3-sum(r['snr_db'] for r in recent[:3])/3) if len(recent)>=6 else 0.
    return dict(timestamp=recent[-1]['timestamp'] if recent else None,scenario=scenario,current=current,
        snr_db=snr,rssi_dbm=rssi,snr_margin_db=None if snr is None else snr-SNR_REFERENCE[c.sf],snr_trend_db=trend,
        pdr=previous['received']/previous['attempts'] if previous else None,loss_burst=previous['trailing_loss_burst'] if previous else None,
        gps_valid=recent[-1]['gps_valid'] if recent else None,sample_count=len(recent),
        latitude=recent[-1].get('latitude') if recent and recent[-1]['gps_valid'] else None,
        longitude=recent[-1].get('longitude') if recent and recent[-1]['gps_valid'] else None,
        note='EWMA alpha .35 over <=8 stable received packets; SNR margin and RSSI thresholds are heuristic, not measured sensitivity.')

def less_robust(source,target,profile=BASE):
    a,b=config_by_id(source,profile),config_by_id(target,profile)
    return b.sf<a.sf or b.bandwidth_khz>a.bandwidth_khz or b.coding_rate_denominator<a.coding_rate_denominator or b.tx_power_dbm<a.tx_power_dbm

@dataclass(frozen=True)
class RuleDecision:
    selected:int
    mode:str
    reason:str

def rule_cost(config,profile=BASE):
    # Same documented relative RF-output/airtime weights as the proposal objective.
    # This is a heuristic cost proxy, NOT measured battery energy.
    c=config_by_id(config,profile);toa=cost(config,payload_bytes=60,profile=profile)['packet_airtime_ms']
    return toa*(.05+.02*10**((c.tx_power_dbm-10)/10))

def cold_start(f,available=(1,25),profile=BASE):
    current=f['current'];available=tuple(i for i in available if type(i) is int and i in catalog_ids(profile))
    if not f['sample_count'] or f['pdr'] is None:return RuleDecision(current,'HOLD','NO_CLOSED_WINDOW_OR_SIGNAL')
    poor=f['pdr']<.90 or (f['loss_burst'] or 0)>=2 or f['snr_margin_db']<3 or f['snr_trend_db']<-3 or f['rssi_dbm']<-110
    if poor:
        stronger=[i for i in available if i!=current and not less_robust(current,i,profile) ]
        if stronger:
            selected=min(stronger,key=lambda i:(rule_cost(i,profile),i))
            return RuleDecision(selected,'RULE_BASED_COLD_START','DEGRADING_LINK_PREFER_TESTED_ROBUST_PHY')
        return RuleDecision(current,'HOLD','NO_APPROVED_MORE_ROBUST_TARGET')
    strong=f['pdr']>=.99 and f['snr_margin_db']>=10 and f['snr_trend_db']>=-1 and (f['loss_burst'] or 0)==0
    if strong and available:
        target=min(available,key=lambda i:(rule_cost(i,profile),i))
        if rule_cost(target,profile)<.9*rule_cost(current,profile):
            return RuleDecision(target,'RULE_BASED_COLD_START','STABLE_STRONG_LINK_CONSIDER_LOWER_AIRTIME')
    return RuleDecision(current,'HOLD','HEURISTIC_HYSTERESIS')

