"""Previous-window context, next-window outcome; TRAIN-only reliability updates."""
from collections import Counter
from statistics import mean
from Application.Baselines.metrics import summarize_session, recovery_events, aggregate, distribution
from Application.Environment.actions import action
from Application.Data_Pipeline.core import digest
from . import labels
from .context import from_observation,decode
from .discounted_beta import DiscountedBeta,FrozenBandit
from .tapes import CachedEpisode

def switching_statistics(rows):
    transitions=Counter();dwells=[];dwell=0;previous=None
    for r in rows:
        identifier=r['action_id']
        if previous is not None: transitions[(previous,identifier)]+=1
        if identifier==previous: dwell+=1
        else:
            if dwell: dwells.append(dwell)
            dwell=1
        previous=identifier
    if dwell: dwells.append(dwell)
    holds=sum(n for (a,b),n in transitions.items() if a==b)
    return dict(repeated_same_action_decisions=holds,decision_transitions=sum(transitions.values()),
        action_persistence_fraction=holds/sum(transitions.values()) if transitions else None,
        dwell_windows_distribution=distribution(dwells),dwell_run_count=len(dwells),
        transition_counts=[dict(from_action=a,to_action=b,count=n) for (a,b),n in sorted(transitions.items())])

def run_episode(bank,session,size,policy,*,record=True):
    training=isinstance(policy,DiscountedBeta)
    if training and session.split!='TRAIN': raise ValueError('Mutable bandit permitted only in TRAIN')
    if not training and not isinstance(policy,FrozenBandit): raise TypeError('Explicit mutable or frozen bandit required')
    if not training and policy.window_size!=size: raise ValueError('Window-specific retraining required')
    env=CachedEpisode(bank,session,size)
    identifier=1;context=None;rows=[];rewards=[];targets=received=switches=0;previous=None
    decision_used=None
    while not env.terminal:
        before=context
        sample,observation=env.step(identifier)
        context=from_observation(observation)
        if training and before is not None: policy.update(before,identifier,observation,split=session.split)
        rewards.append(sample.reward);targets+=sample.pdr>=.9;received+=sample.received
        if previous is not None: switches+=identifier!=previous
        previous=identifier
        decision=None;next_action=identifier
        if not env.terminal:
            if training:
                next_action=policy.choose(context,split=session.split)
                decision=dict(action_id=next_action,reason=policy.algorithm+'_TRAIN')
            else:
                full=policy.decision(context)
                decision={k:v for k,v in full.items() if k!='candidates'}
                next_action=decision['action_id']
        if record:
            rows.append(dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,scenario=session.scenario,
                controller=policy.algorithm,window_size=size,window_index=env.index,regime=sample.regime,
                first_attempt=(env.index-1)*size+1,last_attempt=env.index*size,
                channel_sha256=bank.tapes[session.session_id]['channel_sha256'],action_id=identifier,action=action(identifier),
                attempts=size,received=sample.received,pdr=sample.pdr,complete=True,censored=False,
                meets_target=sample.pdr>=.9,outage=sample.received==0,received_mask=sample.mask,
                received_rssi_dbm=list(sample.rssi),received_snr_db=list(sample.snr),
                mean_rssi_dbm=mean(sample.rssi) if sample.rssi else None,mean_snr_db=mean(sample.snr) if sample.snr else None,
                loss_burst=observation.trailing_loss_burst,theoretical_airtime_ms=sample.airtime_ms,
                total_theoretical_airtime_s=size*sample.airtime_ms/1000,normalized_cost=sample.cost,reward=sample.reward,
                estimated_radio_tx_energy_j_per_attempt=sample.energy,energy_classification=sample.energy_classification,
                synthetic_duration_s=sample.duration_s,context_used_for_this_action=before,context_after=context,
                context_after_components=decode(context),current_action_metadata=identifier,bootstrap_window=before is None,
                action_reason='BOOTSTRAP_OBSERVATION_AT_1' if before is None else decision_used['reason'],
                decision_used_for_this_action=decision_used,terminal=env.terminal,next_decision=decision,recommended_next_action=next_action,
                switch_applied_after=not env.terminal and next_action!=identifier,
                decision_effective_window=env.index+1 if not env.terminal else None,
                decision_reason='END_SESSION' if env.terminal else 'BANDIT_CHANGE' if next_action!=identifier else 'BANDIT_HOLD',
                statistics_updated=training and before is not None))
        identifier=next_action;decision_used=decision
    stats=dict(windows=len(rewards),attempts=session.attempts,received=received,target_windows=targets,
               reward_sum=sum(rewards),decisions=len(rewards)-1,switches=switches)
    if not record: return stats
    recovery=recovery_events(rows)
    for r in recovery: r.update(labels())
    summary=dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,scenario=session.scenario,
        controller=policy.algorithm,window_size=size,channel_sha256=bank.tapes[session.session_id]['channel_sha256'],
        **summarize_session(rows,recovery),**switching_statistics(rows))
    summary['rule_escalation_fallback_applicable']=False
    return dict(summary=summary,windows=rows,recovery=recovery,training=stats)

def evaluate(bank,sessions,model):
    if not isinstance(model,FrozenBandit): raise ValueError('Frozen evaluation requires immutable model')
    if not sessions or len({s.split for s in sessions})!=1 or any(s.split not in ('VALIDATION','TEST') for s in sessions):
        raise ValueError('One explicit held-out split required')
    from dataclasses import asdict
    before=digest(asdict(model))
    runs=[run_episode(bank,s,model.window_size,model) for s in sessions]
    if digest(asdict(model))!=before: raise ValueError('Frozen model mutated')
    summaries=[r['summary'] for r in runs];combined=aggregate(summaries,('split','window_size','controller'))[0]
    combined.update(labels())
    return dict(sessions=summaries,windows=[w for r in runs for w in r['windows']],
                recovery=[e for r in runs for e in r['recovery']],aggregate=combined,model_unchanged=True)

def selection_key(row):
    if row['split']!='VALIDATION' or not row.get('selection_eligible',True):
        raise ValueError('Only predeclared eligible VALIDATION checkpoints can select a model')
    return (-row['target_window_fraction_mean'],-row['simulated_pdr_mean'],row['outage_fraction_mean'],
            row['mean_theoretical_airtime_ms_mean'],-row['mean_reward_mean'],row['switches_mean'],row['epoch'],row['learner_seed'])
