"""Paired fixed/rule evaluation. Only closed counts reach a controller."""
from copy import deepcopy
from dataclasses import asdict, dataclass
from statistics import mean
from Application.Configuration_Control.catalog import CATALOG
from Application.Data_Pipeline.core import digest
from Application.Environment.actions import action
from Application.Environment.reward import RewardConfig, RewardModel
from . import labels, FIXED_VERSION
from .fixed import FixedController
from .rule_based import ClosedWindow, RuleController, RuleParameters
from .protocol import paired_environment, validate_sessions
from .metrics import summarize_session, recovery_events, aggregate, distribution


def evaluate_session(session,size,controller,settings):
    controller.reset()
    reward=RewardModel(RewardConfig(**settings['reward']))
    env,pairing=paired_environment(session,size,reward)
    records=[]
    count=len(env.schedule)
    previous_time=0.0
    for index in range(count):
        identifier=controller.choose()
        result=env.step(identifier)
        closed=ClosedWindow.from_result(result)
        decision=controller.observe(closed)
        w=result['outcome'];c=result['cost'];s=result['state_after']
        applied=decision.changed and index<count-1
        if result['reward']['value'] is None:
            raise ValueError('Undefined simulated reward in benchmark')
        row=dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,
                 scenario=session.scenario,regime=w['regime'],controller=controller.name,
                 channel_sha256=pairing['channel_sha256'],window_size=size,window_index=index+1,
                 window_id=w['window_id'],first_attempt=result['attempts'][0]['packet_id'],
                 last_attempt=result['attempts'][-1]['packet_id'],action_id=identifier,action=action(identifier),
                 attempts=w['attempts'],received=w['received'],pdr=w['pdr_observed'],
                 complete=w['complete'],censored=w['censored'],meets_target=w['pdr_observed']>=reward.config.target,
                 outage=w['received']==0,received_mask=''.join('1' if a['evidence_type']=='DIRECT_RECEIVED' else '0' for a in result['attempts']),
                 received_rssi_dbm=[a['rssi_dbm'] for a in result['attempts'] if a['evidence_type']=='DIRECT_RECEIVED'],
                 received_snr_db=[a['snr_db'] for a in result['attempts'] if a['evidence_type']=='DIRECT_RECEIVED'],
                 mean_rssi_dbm=w['mean_rssi'],mean_snr_db=w['mean_snr'],loss_burst=s['current_loss_burst'],
                 theoretical_airtime_ms=c['airtime']['airtime_ms'],
                 total_theoretical_airtime_s=w['attempts']*c['airtime']['airtime_ms']/1000,
                 normalized_cost=c['normalized_cost'],reward=result['reward']['value'],
                 estimated_radio_tx_energy_j_per_attempt=c['estimated_radio_tx_energy_j'],energy_classification=c['energy_classification'],
                 synthetic_duration_s=env.time_s-previous_time,decision_reason=decision.reason,
                 decision_bad_streak=decision.bad_streak,decision_good_streak=decision.good_streak,
                 decision_dwell=decision.dwell_completed,decision_good_attempts=decision.good_attempts,
                 recommended_next_action=decision.next_action,switch_applied_after=applied,
                 decision_effective_window=index+2 if applied else None,
                 terminal_recommendation_unapplied=decision.changed and not applied,
                 controller_input=asdict(closed))
        records.append(row);previous_time=env.time_s
    if env.rng.index+1!=session.attempts:
        raise ValueError('Channel tape/attempt count mismatch')
    recovery=recovery_events(records,settings['recovery_consecutive_target_windows'],settings['reward']['target'])
    summary=dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,scenario=session.scenario,
                 controller=controller.name,window_size=size,channel_sha256=pairing['channel_sha256'],
                 **summarize_session(records,recovery,settings['high_cost_threshold']))
    return dict(summary=summary,windows=records,recovery=recovery,pairing=pairing)


@dataclass(frozen=True)
class FrozenSelection:
    action_id: int
    training_session_ids: tuple
    training_seeds: tuple
    evidence_sha256: str
    protocol_sha256: str
    version: str = FIXED_VERSION

    def controller(self):
        return FixedController(self.action_id,'BEST_FIXED_TRAIN_SELECTED')

    def metadata(self):
        return dict(**labels(),**asdict(self),name='BEST_FIXED_TRAIN_SELECTED',selection_split='TRAIN',
                    frozen_for_validation_test_and_sensitivity=True,
                    optimality_claim=False,rl_training=False)


def select_best_fixed(training_sessions,settings):
    validate_sessions(training_sessions)
    if any(s.split!='TRAIN' for s in training_sessions):
        raise ValueError('Selection accepts TRAIN sessions only; no validation/test outcomes')
    evidence=[];ranked=[]
    for cfg in CATALOG:
        runs=[evaluate_session(s,settings['selection_window'],FixedController(cfg.config_id),settings)['summary'] for s in training_sessions]
        evidence.extend(dict(r,candidate_id=cfg.config_id) for r in runs)
        ranked.append(dict(**labels(),candidate_id=cfg.config_id,selection_split='TRAIN',
                           target_window_fraction=mean(r['target_window_fraction'] for r in runs),
                           simulated_pdr=mean(r['simulated_pdr'] for r in runs),
                           outage_fraction=mean(r['outage_fraction'] for r in runs),
                           mean_theoretical_airtime_ms=mean(r['mean_theoretical_airtime_ms'] for r in runs)))
    ranked.sort(key=lambda r:(-r['target_window_fraction'],-r['simulated_pdr'],r['outage_fraction'],r['mean_theoretical_airtime_ms'],r['candidate_id']))
    for rank,row in enumerate(ranked,1):row.update(selection_rank=rank,selected=rank==1)
    selected=FrozenSelection(ranked[0]['candidate_id'],tuple(s.session_id for s in training_sessions),
                             tuple(s.seed for s in training_sessions),digest(evidence),digest(settings))
    return selected,ranked,evidence


def paired_differences(summaries):
    groups={}
    for row in summaries:groups.setdefault((row['session_id'],row['window_size']),{})[row['controller']]=row
    fields=('simulated_pdr','target_window_fraction','outage_fraction','mean_theoretical_airtime_ms',
            'normalized_cost_mean','mean_reward','switches','post_outage_recovery_windows_mean')
    differences=[]
    for _,controllers in sorted(groups.items()):
        rule=controllers['RULE_HYSTERESIS_V1']
        for name,fixed in sorted(controllers.items()):
            if name=='RULE_HYSTERESIS_V1':continue
            if fixed['channel_sha256']!=rule['channel_sha256']:raise ValueError('Unpaired benchmark session')
            row=dict(**labels(),session_id=rule['session_id'],split=rule['split'],scenario=rule['scenario'],seed=rule['seed'],
                     window_size=rule['window_size'],comparison='RULE_MINUS_'+name)
            for field in fields:
                a,b=rule[field],fixed[field]
                row[field+'_difference']=None if a is None or b is None else a-b
            differences.append(row)
    groups={}
    for row in differences:groups.setdefault((row['split'],row['window_size'],row['comparison']),[]).append(row)
    stats=[]
    for (split,size,comparison),rows in sorted(groups.items()):
        row=dict(**labels(),split=split,window_size=size,comparison=comparison,paired_sessions=len(rows),
                 uncertainty_scope='SIMULATED_SESSIONS_ONLY_NO_PHYSICAL_CONFIDENCE_INTERVAL')
        for field in fields:
            row.update({field+'_difference_'+k:v for k,v in distribution([r[field+'_difference'] for r in rows]).items()})
        stats.append(row)
    return differences,stats


def compare(sessions,settings,selection):
    validate_sessions(sessions)
    if selection.protocol_sha256!=digest(settings):raise ValueError('Frozen selection/configuration mismatch')
    train_ids=set(selection.training_session_ids);train_seeds=set(selection.training_seeds)
    if any(s.split!='TRAIN' and (s.session_id in train_ids or s.seed in train_seeds) for s in sessions):
        raise ValueError('Held-out session overlaps selection training evidence')
    windows=[];summaries=[];regime_summaries=[];recoveries=[];switches=[]
    for size in (settings['primary_window'],*settings['sensitivity_windows']):
        for session in sessions:
            controllers=[*(FixedController(i) for i in settings['fixed_ids']),selection.controller(),RuleController(RuleParameters(**settings['rule']))]
            for controller in controllers:
                result=evaluate_session(session,size,controller,settings)
                summaries.append(result['summary']);windows.extend(result['windows']);recoveries.extend(result['recovery'])
                for row in result['windows']:
                    if row['switch_applied_after']:
                        switches.append(dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,
                            scenario=session.scenario,controller=controller.name,window_size=size,regime=row['regime'],
                            after_window=row['window_index'],effective_window=row['decision_effective_window'],
                            from_action=row['action_id'],to_action=row['recommended_next_action'],reason=row['decision_reason'],
                            switching_overhead_s=None,switching_energy_j=None))
                for regime in dict.fromkeys(session.regimes):
                    rows=[r for r in result['windows'] if r['regime']==regime]
                    events=[r for r in result['recovery'] if r['regime']==regime]
                    regime_summaries.append(dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,
                        scenario=session.scenario,regime=regime,window_size=size,controller=controller.name,
                        **summarize_session(rows,events,settings['high_cost_threshold'])))
    differences,paired=paired_differences(summaries)
    return dict(window_results=windows,session_summary=summaries,recovery_events=recoveries,switch_events=switches,
                controller_summary=aggregate(summaries,('split','window_size','controller')),
                controller_by_scenario=aggregate(summaries,('split','window_size','controller','scenario')),
                controller_by_regime=aggregate(regime_summaries,('split','window_size','controller','regime')),
                paired_differences=differences,paired_summary=paired)
