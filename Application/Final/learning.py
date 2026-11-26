"""Constrained contextual bandit: learn action outcomes, then minimize supported cost."""
from dataclasses import dataclass
import math,json
from . import MODEL_VERSION,SYNTHETIC,PHYSICAL,CANDIDATES
from .store import digest,encoded
from Application.PHY.airtime import Phy,calculate
from .profiles import BASE,DEMO8,config_by_id,control_id,catalog_ids
from Application.Learning.q_state import pdr_bin,burst_bin

def cost(config,payload_bytes=108,received_fraction=1.,control_airtime_ms=0.,listening_ms=0.,profile=BASE):
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (received_fraction,control_airtime_ms,listening_ms)) or not 0<received_fraction<=1 or control_airtime_ms<0 or listening_ms<0:raise ValueError('No finite cost per delivered payload without supported positive PDR')
    toa=float(calculate(Phy.catalog(config_by_id(config,profile)),payload_bytes).total_s)*1000
    result=dict(metric='THEORETICAL_AIRTIME_PER_DELIVERY_PROXY_MS',value=(toa+control_airtime_ms)/received_fraction,
        packet_airtime_ms=toa,control_airtime_ms=control_airtime_ms,receiver_listening_ms=listening_ms,
        measured_joules=None,electrical_model_calibrated=False,includes_retry_burden_via_delivery_fraction=True)
    if profile==DEMO8:result.update(relative_rf_output_airtime_proxy=toa*10**((config_by_id(config,profile).tx_power_dbm-10)/10),power_proxy_reference_dbm=10,power_proxy_label='RELATIVE_RF_OUTPUT_X_THEORETICAL_AIRTIME_NOT_MEASURED_ENERGY')
    return result

def wilson(successes,trials,z=1.96):
    if trials<=0:return (0.,1.)
    p=successes/trials;den=1+z*z/trials;middle=p+z*z/(2*trials)
    delta=z*math.sqrt(p*(1-p)/trials+z*z/(4*trials*trials))
    return ((middle-delta)/den,(middle+delta)/den)

def context(previous,scenario=None):
    label=scenario if scenario is not None else 'UNLABELLED'
    if not isinstance(label,str) or not 1<=len(label)<=80:raise ValueError('Invalid supplied scenario label')
    if previous is None:return label+'|START'
    return label+f"|P{pdr_bin(previous['received']/previous['attempts'])}B{burst_bin(previous['trailing_loss_burst'])}"

@dataclass(frozen=True)
class Parameters:
    target:float=.90
    min_attempts:int=50
    min_windows:int=5
    min_sessions:int=2
    recent_windows:int=30
    stale_seconds:int=3600
    min_dwell_windows:int=3
    improvement_fraction:float=.10
    exploration_interval_windows:int=6

def reward_value(pdr,target,config,payload_bytes=60,profile=BASE):
    if profile!=DEMO8:return pdr-target
    toa=cost(config,payload_bytes=payload_bytes,profile=profile)['packet_airtime_ms']
    rf_proxy=toa*10**((config_by_id(config,profile).tx_power_dbm-10)/10)
    return pdr-target-.05*toa/1000-.02*rf_proxy/1000

class Learner:
    def __init__(self,store,parameters=None,physical_gate=None,actions=None,payload_bytes=108,profile=BASE):
        if type(payload_bytes) is not int or not 1<=payload_bytes<=255:raise ValueError("Payload size")
        self.profile=profile;self.config=lambda ident:config_by_id(ident,profile);self.cost=lambda ident,**kw:cost(ident,profile=profile,**kw)
        self.payload_bytes=payload_bytes;self.phy_transfer=False;self.feature_records={}
        self.actions=tuple(CANDIDATES if actions is None else actions)
        if not self.actions or len(set(self.actions))!=len(self.actions):raise ValueError("Unique nonempty action catalog required")
        for action in self.actions:self.config(action)
        self.store=store;self.p=parameters or Parameters();self.records=store.experiences();self.physical_gate=physical_gate
        if not 0<self.p.target<1:raise ValueError('Target between zero and one required')
        if any(type(v) is not int or v<1 for v in (self.p.min_attempts,self.p.min_windows,self.p.min_sessions,self.p.recent_windows,self.p.stale_seconds,self.p.min_dwell_windows,self.p.exploration_interval_windows)):raise ValueError('Positive evidence and dwell bounds required')
        if not 0<=self.p.improvement_fraction<1:raise ValueError('Invalid switch hysteresis')
    def update(self,evidence):
        required={'experience_id','domain','session_id','context','applied_config','recommended_config','attempts','received',
            'trailing_loss_burst','timestamp','complete','censored','qualified','source_sha256','coverage_receipt','control_airtime_ms','listening_ms'}
        if set(evidence)!=required:raise ValueError('Complete attributable experience required')
        e=json.loads(encoded(evidence))
        if self.store.domain==PHYSICAL and (self.physical_gate is None or not self.physical_gate(e)):raise ValueError('Physical measurement gate did not issue this experience')
        if e['domain']!=self.store.domain or e['applied_config'] not in self.actions:raise ValueError('Wrong domain/applied action')
        if e['complete'] is not True or e['censored'] is not False or e['qualified'] is not True:raise ValueError('Unqualified/incomplete interval cannot update learner')
        if type(e['attempts']) is not int or e['attempts']!=10 or type(e['received']) is not int or not 0<=e['received']<=10:raise ValueError('Verified ten-attempt window required')
        if type(e['trailing_loss_burst']) is not int or e['trailing_loss_burst']<0:raise ValueError('Invalid loss burst')
        if not isinstance(e['context'],str) or not e['context'] or not isinstance(e['session_id'],str) or not e['session_id']:raise ValueError('Explicit pre-action context/session required')
        if type(e['timestamp']) not in (int,float) or not math.isfinite(e['timestamp']):raise ValueError('Finite timestamp required')
        if len(e['source_sha256'])!=64 or not e['coverage_receipt']:raise ValueError('Missing measurement provenance')
        if any(x['experience_id']==e['experience_id'] for x in self.records):
            if next(x for x in self.records if x['experience_id']==e['experience_id'])!=e:raise ValueError('Conflicting duplicate')
            return False
        if self.records and e['timestamp']<self.records[-1]['timestamp']:raise ValueError('Out-of-order update; reconcile into a new version explicitly')
        observed=e['received']/e['attempts'];c=self.cost(e['applied_config'],payload_bytes=self.payload_bytes,received_fraction=observed or 1.,control_airtime_ms=e['control_airtime_ms'],listening_ms=e['listening_ms'])
        if observed==0:c.update(value=None,status='NO_DELIVERIES_NO_FINITE_COST_PER_SUCCESS')
        update=dict(model_version=MODEL_VERSION,experience_id=e['experience_id'],action_updated=e['applied_config'],
            context=e['context'],successes=e['received'],failures=10-e['received'],observed_pdr=observed,
            reward=reward_value(observed,self.p.target,e['applied_config'],self.payload_bytes,self.profile),target=self.p.target,cost_proxy=c,update_time=e['timestamp'],
            objective='PDR target first; theoretical airtime and relative RF-output proxy, not measured energy' if self.profile==DEMO8 else 'Reliability confidence constraint first; minimum delivery-airtime proxy among qualified candidates')
        added=self.store.append(e,update)
        if added:self.records.append(e)
        return added
    def candidates(self,ctx,now,qualified):
        rows=[]
        for config in self.actions:
            lifetime=[r for r in self.records if r['context']==ctx and r['applied_config']==config]
            recent=[r for r in lifetime if 0<=now-r['timestamp']<=self.p.stale_seconds][-self.p.recent_windows:]
            n=sum(r['attempts'] for r in recent);s=sum(r['received'] for r in recent);lo,hi=wilson(s,n)
            sessions=len({r['session_id'] for r in recent});deteriorated=len(recent)>=2 and all(r['received']/10<self.p.target for r in recent[-2:])
            overhead=sum(r['control_airtime_ms'] for r in recent)/len(recent) if recent else 0
            good=config in qualified and n>=self.p.min_attempts and len(recent)>=self.p.min_windows and sessions>=self.p.min_sessions and lo>=self.p.target and not deteriorated
            rows.append(dict(config=config,qualified=config in qualified,attempts=n,received=s,windows=len(recent),sessions=sessions,
                lifetime_windows=len(lifetime),pdr=s/n if n else None,lower=lo,upper=hi,eligible=good,deteriorated=deteriorated,
                cost=self.cost(config,payload_bytes=self.payload_bytes,received_fraction=lo,control_airtime_ms=overhead)['value'] if n and lo>0 else None,
                evidence='INSUFFICIENT_EVIDENCE' if not good else 'SUPPORTED_RECENT_OBSERVATIONS',
                interval_note='Wilson binomial interval; correlated packets/nonstationarity limit coverage; repeated-session gate is additional, not proof of independence'))
        return rows
    def choose(self,ctx,now,current,qualified,fallback,dwell=0,switch_airtime_ms=0.,exploration=False):
        if current not in self.actions:raise ValueError('Unknown observed config')
        rows=self.candidates(ctx,now,qualified);eligible=[r for r in rows if r['eligible']];current_row=next(r for r in rows if r['config']==current)
        reason='NO_RELIABILITY_QUALIFIED_OPTION';selected=fallback if fallback in qualified else None
        if eligible:
            best=min(eligible,key=lambda r:(r['cost']+ (switch_airtime_ms/30 if r['config']!=current else 0),r['config']))
            selected=best['config'];reason='LOWEST_SUPPORTED_DELIVERY_AIRTIME_PROXY'
            if current_row['eligible'] and selected!=current:
                gain=(current_row['cost']-best['cost']-switch_airtime_ms/30)/current_row['cost']
                if dwell<self.p.min_dwell_windows or gain<self.p.improvement_fraction:selected=current;reason='DWELL_OR_SWITCH_COST_HYSTERESIS'
        if current_row['deteriorated']:selected=fallback if fallback in qualified else None;reason='SUSTAINED_DETERIORATION_REASSESS'
        # Bounded trial proposals only; low-evidence arms never become reliability-qualified by exploration.
        ctx_updates=sum(r['context']==ctx for r in self.records)
        if exploration and dwell>=self.p.min_dwell_windows and ctx_updates%self.p.exploration_interval_windows==0 and not current_row['deteriorated']:
            unknown=[r for r in rows if r['qualified'] and not r['eligible'] and (r['attempts']<self.p.min_attempts or r['upper']>=self.p.target)]
            if unknown:selected=min(unknown,key=lambda r:(r['windows'],r['cost'] if r['cost'] is not None else self.cost(r['config'],payload_bytes=self.payload_bytes)['value'],r['config']))['config'];reason='OPERATOR_ALLOWED_BOUNDED_EXPLORATION'
        return dict(model_version=MODEL_VERSION,context=ctx,selected=selected,reason=reason,candidates=rows,
            label='Best supported configuration among currently eligible candidates' if any(r['config']==selected for r in eligible) and reason!='OPERATOR_ALLOWED_BOUNDED_EXPLORATION' else 'TARGET_NOT_ESTABLISHED_OR_EXPLORATORY',
            physical=self.store.domain==PHYSICAL,updates=len(self.records),applied=False)

    def propose(self,ctx,now,current,features,selection_scope=tuple(range(1,73)),exploration_due=False):
        """Rank all catalog actions. This advisory API grants no RF authority."""
        from .hybrid_policy import SNR_REFERENCE
        rows=self.candidates(ctx,now,self.actions);total=sum(r['attempts'] for r in rows)
        source=self.config(current);ranking=[];feature_rows={}
        if self.phy_transfer:
            from .phy_transfer import predict
            feature_rows=self.feature_records
        for r in rows:
            c=self.config(r['config']);n=r['attempts'];s=r['received']
            transfer=predict(self.records,feature_rows,now,ctx,c.config_id,features,profile=self.profile) if self.phy_transfer else None
            prior=transfer['pseudo_strength'] if transfer else 0.
            predicted=transfer['predicted_pdr'] if transfer and transfer['predicted_pdr'] is not None else .5
            mean=(s+1+prior*predicted)/(n+2+prior);bonus=math.sqrt(2*math.log(total+2)/(n+2))
            airtime=self.cost(c.config_id,payload_bytes=self.payload_bytes)['packet_airtime_ms']
            rf_proxy=airtime*10**((c.tx_power_dbm-10)/10) # relative RF-output*time, NOT electrical joules
            switch_ms=0. if c.config_id==current else 6*self.cost(control_id(self.profile),payload_bytes=60)['packet_airtime_ms']/30
            margin=None if features.get('snr_db') is None else features['snr_db']-SNR_REFERENCE[c.sf]+c.tx_power_dbm-source.tx_power_dbm-10*math.log10(c.bandwidth_khz/source.bandwidth_khz)
            risk=0. if margin is None else .02*max(0.,3-margin)
            penalty=.05*(airtime+switch_ms)/1000+.02*rf_proxy/1000+risk
            utility=mean-self.p.target-penalty
            ranking.append(dict(**r,posterior_mean_pdr=mean,uncertainty_bonus=bonus,optimistic_score=utility+bonus,
                utility_estimate=utility,selection_scope=r['config'] in selection_scope,statistically_supported=r['eligible'],
                estimated_rf_output_airtime_proxy=rf_proxy,packet_airtime_ms=airtime,estimated_target_margin_db=margin,
                margin_label='HEURISTIC_NOT_MEASURED_TARGET_OUTCOME',reward_objective='PDR target first; airtime, relative RF power and switching proxies',
                evidence_probability_is_estimate=True,phy_transfer=transfer))
        ranking.sort(key=lambda r:(not r['statistically_supported'],-(r['utility_estimate'] if r['statistically_supported'] else r['optimistic_score']),r['config']))
        pool=[r for r in ranking if r['config'] in selection_scope]
        supported=[r for r in pool if r['statistically_supported']]
        unknown=[r for r in pool if not r['statistically_supported'] and not r['deteriorated'] and r['config']!=current]
        if exploration_due and unknown:supported=[];pool=unknown
        selected=(supported or sorted(pool,key=lambda r:(-r['optimistic_score'],r['config'])))[0] if pool else None
        return dict(version='HYBRID_PROPOSAL_1',selected=selected['config'] if selected else None,
            mode='RL_EVIDENCE_BACKED_PROPOSAL' if supported else 'RL_EXPLORATION_PROPOSAL',context=ctx,
            reason='LEARNED_RECENT_RELIABILITY_AND_COST' if supported else 'UNCERTAINTY_AWARE_UNDERTRAINED_PROPOSAL',
            confidence=dict(lower=selected['lower'],upper=selected['upper'],attempts=selected['attempts'],sessions=selected['sessions']) if selected else None,
            features=features,ranking=ranking,updates=len(self.records),applied=False,
            caveat='Optimism score is not a probability. Target margin and RF cost are uncalibrated proxies. No qualification or serial authority.')
