"""Small, bounded PHY-neighbour prior; predictions never add confidence trials."""
import math
from .profiles import BASE,config_by_id

def predict(records,feature_rows,now,context,target,features,profile=BASE):
    c=config_by_id(target,profile);weighted_success=weight=0.;sessions=set();actions=set()
    for r in records[-480:]:
        if not 0<=now-r['timestamp']<=3600 or not r['complete'] or r['censored']:continue
        # The direct-action posterior already consumes these outcomes.
        if r['applied_config']==target:continue
        other=config_by_id(r['applied_config'],profile);old=feature_rows.get(r['experience_id'],{})
        distance=abs(c.sf-other.sf)*.7+abs(math.log2(c.bandwidth_khz/other.bandwidth_khz))+.35*abs(c.coding_rate_denominator-other.coding_rate_denominator)
        distance+=abs(c.tx_power_dbm-other.tx_power_dbm)/4
        distance+=0. if r['context']==context else (1. if r['context'].split('|')[0]==context.split('|')[0] else 3.)
        for field,scale in [('snr_db',6.),('rssi_dbm',15.),('pdr',.2),('loss_burst',3.)]:
            if old.get(field) is not None and features.get(field) is not None:distance+=abs(old[field]-features[field])/scale
        # Missing GPS never becomes a loss or mandatory state dimension.
        if old.get('gps_valid') and features.get('gps_valid') and old.get('latitude') is not None and features.get('latitude') is not None:
            distance+=min(3.,math.hypot(old['latitude']-features['latitude'],old['longitude']-features['longitude'])*100)
        w=math.exp(-distance)*math.exp(-(now-r['timestamp'])/3600)
        weighted_success+=w*(r['received']/r['attempts']);weight+=w;sessions.add(r['session_id']);actions.add(r['applied_config'])
    return dict(predicted_pdr=weighted_success/weight if weight else None,pseudo_strength=min(2.,weight),
        source_actions=sorted(actions),source_sessions=len(sessions),effective_window_weight=weight,
        label='PHY_NEIGHBOUR_PREDICTION_NOT_MEASURED_TARGET_RELIABILITY',confidence_trials_added=0)
