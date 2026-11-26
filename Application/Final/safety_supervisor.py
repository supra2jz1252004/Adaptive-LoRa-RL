"""Independent fail-closed supervisor. No learner import, serial API or mutation."""
from dataclasses import dataclass,asdict
import json,math
from pathlib import Path
from Application.Configuration_Control.catalog import by_id
from .profiles import DEMO8,config_by_id,catalog_ids
from Application.PHY.airtime import Phy,calculate

from .profiles import BASE,POWER,FULL,firmware_ids
from .timing import packet_fresh_seconds,verification_seconds,commissioning_seconds
from .demo8_protection import MODE as PROTECTIVE,assess as protective_assessment,order_targets,stronger
from .demo8_recovery import MODE as RECOVERY,assess as recovery_assessment,targets as recovery_targets,target_errors

VERSION='SUPERVISOR_1'
FIRMWARE_IDS=tuple(i for i in range(1,73) if by_id(i).tx_power_dbm==10 and by_id(i).sf<=10)

@dataclass(frozen=True)
class Scope:
    version:str='UNQUALIFIED'
    domain:str='LIVE'
    qualified:tuple=()
    operator_allowed:tuple=()
    functionally_tested:tuple=(1,25)
    rf_verified:bool=False
    expires:float=0.
    reference:str='No current RF qualification; functional tests are separate'
    commissioning_allowed:tuple=()
    commissioning_retry:tuple=()
    equipment_reference:str=''
    firmware_reference:str=''
    retry_reference:str=''
    commissioning_reference:str=''
    firmware_profile:str=BASE
    def valid(self,now):
        return self.rf_verified and self.expires>now and self.domain in ('LIVE','SYNTHETIC') and bool(self.reference)

def load_scope(path,allowed,now,profile=BASE):
    if profile==DEMO8:
        raise ValueError('DEMO8 uses functional observations, not RF qualification files')
    envelope=firmware_ids(profile)
    if not path:return Scope(operator_allowed=tuple(allowed),firmware_profile=profile,functionally_tested=(1,25) if profile==BASE else ())
    d=json.loads(Path(path).read_text(encoding='utf-8'))
    if d.get('domain')!='LIVE' or d.get('version')!='RF_SCOPE_1':raise ValueError('Only a LIVE RF_SCOPE_1 equipment record can authorize hardware')
    if d.get('firmware_profile',BASE)!=profile:raise ValueError('RF scope firmware profile mismatch')
    fields=('frequency_hz','erp_upper_dbm','duty_cycle_upper_fraction','expires_utc','antenna_check_utc')
    if any(type(d.get(k)) not in (int,float) or not math.isfinite(d[k]) for k in fields):raise ValueError('Finite RF measurements/bounds and dates required')
    if d.get('verified') is not True or d['frequency_hz']!=433920000 or d['erp_upper_dbm']>10 or not 0<d['duty_cycle_upper_fraction']<=.10:raise ValueError('RF qualification incomplete or out of bounds')
    if not now<d['expires_utc'] or not 0<=now-d['antenna_check_utc']<=3600:raise ValueError('RF scope expired or antenna check older than one hour')
    if any(not isinstance(d.get(k),str) or len(d[k].strip())<8 for k in ('equipment_reference','antenna_feed_reference','qualification_reference')):raise ValueError('Equipment, antenna/feed and qualification references required')
    ids=d.get('qualified_ids',[]);proven=d.get('functionally_tested_ids',[])
    if not ids or any(type(i) is not int or i not in envelope for i in ids) or len(set(ids))!=len(ids):raise ValueError('RF-qualified IDs outside current firmware envelope')
    if profile in (POWER,FULL):
        powers={by_id(i).tx_power_dbm for i in ids};bounds=d.get('power_erp_upper_dbm',{})
        if not isinstance(bounds,dict) or any(type(bounds.get(str(p))) not in (int,float) or not math.isfinite(bounds[str(p)]) or bounds[str(p)]>min(10,d['erp_upper_dbm']) for p in powers):raise ValueError('Independent ERP bound required for each enabled power setting')
        if len(d.get('firmware_reference','').strip())<8:raise ValueError('Verified candidate installation reference required')
    if not set(allowed).issubset(ids):raise ValueError('Operator scope must be RF-qualified')
    if any(type(i) is not int or i not in envelope for i in proven):raise ValueError('Invalid functional evidence IDs')
    if not {1,25}.issubset(ids):raise ValueError('Baseline #1 and firmware rendezvous #25 require RF qualification')
    commission=d.get('commissioning_ids',[]);retry=d.get('commissioning_retry_ids',[])
    if any(type(i) is not int or i not in ids for i in commission+retry) or not set(retry).issubset(commission):raise ValueError('Commissioning outside qualified scope')
    if commission and (len(d.get('commissioning_reference','').strip())<8 or len(d.get('firmware_reference','').strip())<8):raise ValueError('Separate commissioning authority and firmware reference required')
    if retry and len(d.get('commissioning_retry_reference','').strip())<8:raise ValueError('Reviewed fresh retry reference required')
    return Scope('RF_SCOPE_1','LIVE',tuple(ids),tuple(allowed),tuple(proven),True,min(d['expires_utc'],d['antenna_check_utc']+3600),d['qualification_reference'],tuple(commission),tuple(retry),d['equipment_reference'],d.get('firmware_reference',''),d.get('commissioning_retry_reference',''),d.get('commissioning_reference',''),profile)

@dataclass(frozen=True)
class Evidence:
    now:float
    timestamp:float
    status_timestamp:float
    current:int
    rx_config:int
    status_config:int
    rx_boot:str
    status_boot:str
    tx_boot:str
    phy_ok:bool
    stable:bool
    continuity_ok:bool
    armed:bool
    connected:bool
    controls:bool
    lease_remaining:float
    session_elapsed:float
    switch_state:str
    switches:int
    max_switches:int
    since_switch:float
    dwell:int
    pdr:float|None
    loss_burst:int|None
    snr_margin:float|None
    snr_trend:float
    rssi:float|None
    recent_pdrs:tuple
    control_airtime_ms:float
    control_budget_ms:float
    evidence_rows:tuple=() # (id, attempts, received, windows, sessions, last_timestamp)
    exploration:bool=False
    signal_samples:tuple=() # immutable, unique, CRC/register-verified DEMO8 DATA

@dataclass(frozen=True)
class Decision:
    proposal:int|None
    decision:str
    target:int|None
    reasons:tuple
    rule_decision:int|None
    scope_version:str
    evidence_timestamp:float
    mode:str
    risk:tuple

def lower_wilson(s,n):
    if n<=0:return 0.
    z=1.96;p=s/n;return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)

def evaluate(proposal,mode,e,scope,rule_target=None,manual=False):
    """Recompute constraints from frozen observations; never trust an RL 'eligible' flag."""
    def result(action,target,reasons,chosen_mode=mode,risk=(),rule=rule_target):
        return Decision(proposal,action,target,tuple(reasons),rule,scope.version,e.timestamp,chosen_mode,tuple(risk))
    if type(proposal) is not int or proposal not in catalog_ids(scope.firmware_profile):return result('REJECT',None,['INVALID_CATALOG_ID'])
    finite=(e.now,e.timestamp,e.status_timestamp,e.lease_remaining,e.session_elapsed,e.since_switch,e.snr_trend,e.control_airtime_ms,e.control_budget_ms)
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in finite):return result('REJECT',None,['NONFINITE_SAFETY_INPUT'])
    envelope=firmware_ids(scope.firmware_profile)
    demo8=scope.firmware_profile==DEMO8
    protection=protective_assessment(e.signal_samples,e.current,e.now,scope.firmware_profile) if demo8 else None
    protective=bool(protection and protection['active'] and not manual and mode!='COMMISSIONING_TRIAL')
    recovery=recovery_assessment(e.signal_samples,e.current,e.now,scope.firmware_profile) if demo8 else None
    recovering=bool(recovery and recovery['active'] and not protective and not manual and mode!='COMMISSIONING_TRIAL')
    decision_mode=PROTECTIVE if protective else RECOVERY if recovering else mode
    gates=[]
    if protective and (protection['last_utc']!=e.timestamp or e.signal_samples[-1].boot!=e.tx_boot):gates.append('PROTECTIVE_SOURCE_EVIDENCE_MISMATCH')
    if recovering and (recovery['last_utc']!=e.timestamp or e.signal_samples[-1].boot!=e.tx_boot):gates.append('RECOVERY_SOURCE_EVIDENCE_MISMATCH')
    if not e.controls:gates.append('READ_ONLY_NO_CONTROL_AUTHORITY')
    if not demo8 and not scope.valid(e.now):gates.append('RF_QUALIFICATION_MISSING_OR_EXPIRED')
    if not e.connected or not e.armed:gates.append('RADIO_NOT_CONNECTED_AND_ARMED')
    if not 0<=e.now-e.timestamp<=packet_fresh_seconds(scope.firmware_profile,e.current):gates.append('NO_FRESH_PACKET')
    if not 0<=e.now-e.status_timestamp<=12:gates.append('STALE_RX_STATUS')
    if not e.phy_ok or not e.stable or not e.continuity_ok:gates.append('PHY_TRANSITION_OR_CONTINUITY_INVALID')
    if not e.rx_boot or not e.tx_boot or e.rx_boot!=e.status_boot:gates.append('BOOT_ID_MISMATCH')
    if e.current!=e.rx_config or e.current!=e.status_config:gates.append('SOURCE_CONFIG_NOT_CONFIRMED')
    if e.switch_state=='VERIFYING' or e.switch_state.startswith('FAILED'):gates.append('SWITCH_PENDING_OR_FAILED')
    if e.lease_remaining<155:gates.append('LEASE_TOO_SHORT')
    if e.session_elapsed<60:gates.append('AIRTIME_ACCUMULATION_WAIT')
    if e.switches>=e.max_switches:gates.append('SWITCH_LIMIT_REACHED')
    if e.since_switch<90:gates.append('SWITCH_DWELL_TIME')
    if e.control_airtime_ms<=0 or e.control_airtime_ms>e.control_budget_ms:gates.append('CONTROL_OVERHEAD_BUDGET')
    if e.current not in envelope or (not demo8 and e.current not in scope.qualified) or e.current not in scope.operator_allowed or e.current not in scope.functionally_tested:gates.append('SOURCE_NOT_FUNCTIONALLY_VERIFIED' if demo8 else 'SOURCE_NOT_QUALIFIED')
    if gates:return result('HOLD',e.current,gates,decision_mode)
    if (e.pdr is None and not (protective or recovering)) or e.snr_margin is None or e.rssi is None:return result('HOLD',e.current,['NO_CLOSED_RELIABILITY_OR_SIGNAL_EVIDENCE'])
    if not all(math.isfinite(v) for v in (e.snr_margin,e.rssi)) or (e.pdr is not None and (not math.isfinite(e.pdr) or not 0<=e.pdr<=1)):return result('REJECT',None,['INVALID_MEASUREMENTS'])
    if (e.pdr is not None and e.pdr<.5) or e.snr_margin<-3:return result('HOLD',e.current,['SUSPECTED_LINK_COLLAPSE_STOP_AND_INSPECT'],decision_mode)
    degrading=(e.pdr is not None and e.pdr<.90) or (e.loss_burst or 0)>=2 or e.snr_margin<3 or e.snr_trend<-3 or e.rssi<-110
    commissioning=mode=='COMMISSIONING_TRIAL' and not manual
    def candidate(target,protect=False,recover=False):
        reasons=[]
        if type(target) is not int or target not in envelope:return ['FIRMWARE_INELIGIBLE']
        if not demo8 and target not in scope.qualified:reasons.append('TARGET_NOT_RF_QUALIFIED')
        if target not in scope.operator_allowed:reasons.append('TARGET_OUTSIDE_OPERATOR_SCOPE')
        if target not in scope.functionally_tested and not (commissioning and (demo8 or target in scope.commissioning_allowed)):reasons.append('TARGET_NOT_FUNCTIONALLY_VERIFIED')
        if not demo8 and commissioning and target not in scope.commissioning_allowed:reasons.append('NO_EXPLICIT_COMMISSIONING_AUTHORITY')
        if any(r[0]==target and len(r)>6 and r[6] for r in e.evidence_rows):reasons.append('TARGET_RECENT_DETERIORATION')
        if target==e.current:return reasons
        if e.lease_remaining<verification_seconds(scope.firmware_profile,e.current,target)+5:reasons.append('LEASE_TOO_SHORT_FOR_TARGET_PHY')
        if e.dwell<3 and not (protect or recover):reasons.append('INSUFFICIENT_OBSERVATION_DWELL')
        if protect and not stronger(e.current,target):reasons.append('PROTECTION_REQUIRES_STRICT_ROBUSTNESS_INCREASE')
        if recover:
            reasons+=target_errors(recovery,e.current,target,e.control_airtime_ms)
            if e.snr_trend<-1:reasons.append('RECOVERY_SIGNAL_TREND_UNSTABLE')
        a,b=config_by_id(e.current,scope.firmware_profile),config_by_id(target,scope.firmware_profile)
        reduction=b.sf<a.sf or b.bandwidth_khz>a.bandwidth_khz or b.coding_rate_denominator<a.coding_rate_denominator or b.tx_power_dbm<a.tx_power_dbm
        if reduction and degrading and not recover:reasons.append('NO_ROBUSTNESS_REDUCTION_ON_DEGRADING_LINK')
        if reduction and not recover and (e.snr_margin<10 or e.snr_trend<-1 or len(e.recent_pdrs)<2 or any(p<.99 for p in e.recent_pdrs[-2:])):reasons.append('REDUCTION_NEEDS_STABLE_STRONG_LINK')
        return reasons
    if protective:
        targets=order_targets(e.current,envelope,protection['minimum_margin_db'])
        blocked=[]
        for target in targets:
            failures=candidate(target,protect=True)
            if failures:
                blocked.extend(f'TARGET_{target}_BLOCKED:{reason}' for reason in failures)
                continue
            return result('ACCEPT' if proposal==target else 'OVERRIDE',target,
                          [PROTECTIVE,protection['reason'],'VERIFIED_ROBUSTNESS_INCREASE','TARGET_MARGIN_IS_HEURISTIC'],
                          PROTECTIVE,() if proposal==target else ('RL_PROPOSAL_NOT_APPLIED',),rule=target)
        return result('HOLD',e.current,[PROTECTIVE,'NO_FEASIBLE_MORE_ROBUST_VERIFIED_TARGET']+blocked,PROTECTIVE)
    if recovering:
        blocked=[]
        for target in recovery_targets(e.current):
            failures=candidate(target,recover=True)
            if failures:
                blocked.extend(f'TARGET_{target}_BLOCKED:{reason}' for reason in failures)
                continue
            return result('ACCEPT' if proposal==target else 'OVERRIDE',target,
                          [RECOVERY,recovery['reason'],'TARGET_MARGIN_IS_HEURISTIC','TEN_PERCENT_COST_HYSTERESIS_PASSED']+blocked,
                          RECOVERY,() if proposal==target else ('RL_PROPOSAL_NOT_APPLIED',),rule=target)
        return result('HOLD',e.current,[RECOVERY,'NO_FEASIBLE_LOWER_COST_VERIFIED_TARGET']+blocked,RECOVERY)
    errors=candidate(proposal)
    if proposal==e.current and not errors:
        if not manual and rule_target!=e.current and type(rule_target) is int and not candidate(rule_target):
            return result('OVERRIDE',rule_target,['RL_STAY_PROPOSAL','INDEPENDENT_RULE_TARGET_PASSED_SAME_GATES'],'SUPERVISOR_OVERRIDE',('RL_PROPOSAL_NOT_APPLIED',))
        blocked=[f'RULE_TARGET_{rule_target}_BLOCKED:{r}' for r in candidate(rule_target)] if demo8 and type(rule_target) is int and rule_target!=e.current else []
        return result('HOLD',e.current,['PROPOSED_CONFIG_ALREADY_APPLIED']+blocked)
    supported=False
    for row in e.evidence_rows:
        ident,n,s,w,sessions,last=row[:6]
        if ident==proposal:
            supported=n>=50 and w>=5 and sessions>=2 and 0<=e.now-last<=3600 and lower_wilson(s,n)>=.90 and not (len(row)>6 and row[6])
    if not errors and commissioning:
        if e.lease_remaining<commissioning_seconds(scope.firmware_profile,e.current,proposal)+30:errors.append('COMMISSIONING_NEEDS_'+str(commissioning_seconds(scope.firmware_profile,e.current,proposal)+30)+'_SECONDS')
        if e.pdr<.99 or e.snr_margin<10 or e.snr_trend<-1 or len(e.recent_pdrs)<2 or any(p<.99 for p in e.recent_pdrs[-2:]):errors.append('COMMISSIONING_NEEDS_STRONG_STABLE_LINK')
    if not errors and not manual and not commissioning:
        if mode=='RL_EVIDENCE_BACKED_PROPOSAL' and not supported:errors.append('INDEPENDENT_RELIABILITY_GATE_FAILED')
        elif mode=='RL_EXPLORATION_PROPOSAL':
            if not e.exploration or e.dwell%6!=0:errors.append('BOUNDED_EXPLORATION_NOT_DUE_OR_AUTHORIZED')
            if degrading or e.pdr<.99 or e.snr_margin<10 or e.snr_trend<-1:errors.append('EXPLORATION_NEEDS_STRONG_STABLE_LINK')
        elif mode not in ('RL_EVIDENCE_BACKED_PROPOSAL','RL_EXPLORATION_PROPOSAL'):errors.append('NO_SUPPORTED_RL_ACTION')
    if not errors and not manual and mode=='RL_EVIDENCE_BACKED_PROPOSAL':
        source_row=next((r for r in e.evidence_rows if r[0]==e.current),None)
        target_row=next((r for r in e.evidence_rows if r[0]==proposal),None)
        if source_row and target_row and source_row[1]>=50 and source_row[3]>=5 and source_row[4]>=2 and lower_wilson(source_row[2],source_row[1])>=.9 and not degrading:
            def delivery_proxy(r):
                # Independently recompute the documented airtime + relative RF-power proxy.
                # Fixed-10-dBm behavior is algebraically unchanged; power-only gains now count.
                c=config_by_id(r[0],scope.firmware_profile);toa=float(calculate(Phy.catalog(c),60).total_s)*1000
                return toa*(.05+.02*10**((c.tx_power_dbm-10)/10))/lower_wilson(r[2],r[1])
            old,new=delivery_proxy(source_row),delivery_proxy(target_row)
            if (old-new-.07*e.control_airtime_ms/30)/old<.10:errors.append('TEN_PERCENT_COST_HYSTERESIS')
    if not errors:return result('ACCEPT',proposal,['ALL_INDEPENDENT_GATES_PASSED']+(['EXPLORATORY_NOT_RELIABILITY_QUALIFIED'] if not supported else []), 'MANUAL_SUPERVISED' if manual else mode)
    if not manual and not commissioning and rule_target!=e.current and type(rule_target) is int and not candidate(rule_target):
        # Rule decisions receive identical physical, source, timing and target checks.
        return result('OVERRIDE',rule_target,errors+['INDEPENDENT_RULE_TARGET_PASSED_SAME_GATES'],'SUPERVISOR_OVERRIDE',('RL_PROPOSAL_NOT_APPLIED',))
    if demo8 and type(rule_target) is int and rule_target!=e.current:
        errors += [f'RULE_TARGET_{rule_target}_BLOCKED:{r}' for r in candidate(rule_target)]
    return result('REJECT',None,errors,risk=('NO_SERIAL_WRITE','NO_COUNTERFACTUAL_TRAINING'))
