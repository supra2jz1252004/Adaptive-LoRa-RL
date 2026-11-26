"""Closed-window decision timing; shared Phase5 metrics and frozen comparisons."""
from collections import Counter
from statistics import mean
from Application.Baselines.metrics import summarize_session,recovery_events,aggregate
from Application.Environment.actions import action
from Application.Data_Pipeline.core import digest
from . import labels
from .q_state import decode
from .q_learning import QLearner,FrozenQ,epsilon_at
from .tapes import CachedEpisode

def run_episode(bank,session,size,policy,*,decision_offset=0,total_decisions=None,record=True):
    training=isinstance(policy,QLearner)
    if training and session.split!='TRAIN':raise ValueError('Mutable learner is prohibited outside TRAIN')
    if not training and not isinstance(policy,FrozenQ):raise TypeError('Explicit mutable TRAIN learner or frozen evaluator required')
    if not training and policy.window_size!=size:raise ValueError('Retrained window-specific policy required')
    env=CachedEpisode(bank,session,size)
    identifier=1;state=None;rows=[];tds=[];eps=[];rewards=[];targets=received=0;changes=0;previous=None
    while not env.terminal:
        before=state
        sample,observation=env.step(identifier)
        state=observation.state()
        if training and before is not None:
            td=policy.update(before,identifier,sample.reward,state,terminal=env.terminal,split=session.split,provenance='SIMULATED');tds.append(td)
        rewards.append(sample.reward);targets+=sample.pdr>=.9;received+=sample.received
        if previous is not None:changes+=identifier!=previous
        previous=identifier
        next_action=identifier;chosen_epsilon=0.;top=[]
        if not env.terminal:
            if training:
                chosen_epsilon=epsilon_at(decision_offset+len(eps),total_decisions)
                next_action=policy.choose(state,chosen_epsilon,split=session.split);eps.append(chosen_epsilon)
            else:next_action=policy.choose(state);top=policy.top(state)
        if record:
            row=dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,scenario=session.scenario,
                controller='Q_LEARNING',window_size=size,window_index=env.index,regime=sample.regime,
                window_id=f'sim_{session.seed}_window_{env.index}',first_attempt=(env.index-1)*size+1,last_attempt=env.index*size,
                channel_sha256=bank.tapes[session.session_id]['channel_sha256'],action_id=identifier,action=action(identifier),
                attempts=size,received=sample.received,pdr=sample.pdr,complete=True,censored=False,
                meets_target=sample.pdr>=.9,outage=sample.received==0,received_mask=sample.mask,
                received_rssi_dbm=list(sample.rssi),received_snr_db=list(sample.snr),
                mean_rssi_dbm=mean(sample.rssi) if sample.rssi else None,mean_snr_db=mean(sample.snr) if sample.snr else None,
                loss_burst=observation.trailing_loss_burst,theoretical_airtime_ms=sample.airtime_ms,
                total_theoretical_airtime_s=size*sample.airtime_ms/1000,normalized_cost=sample.cost,reward=sample.reward,
                estimated_radio_tx_energy_j_per_attempt=sample.energy,energy_classification=sample.energy_classification,
                synthetic_duration_s=sample.duration_s,state_used_for_this_action=before,state_after=state,
                state_after_components=decode(state),bootstrap_window=before is None,
                action_reason='BOOTSTRAP_OBSERVATION_AT_1' if before is None else 'EPSILON_GREEDY_TRAIN' if training else 'MAX_Q_THEN_COST_THEN_ID',
                terminal=env.terminal,epsilon_for_next_action=chosen_epsilon,next_top_q=top,recommended_next_action=next_action,
                switch_applied_after=not env.terminal and next_action!=identifier,
                decision_effective_window=env.index+1 if not env.terminal and next_action!=identifier else None,
                decision_reason='END_SESSION' if env.terminal else 'Q_CHANGE' if next_action!=identifier else 'Q_HOLD',
                terminal_recommendation_unapplied=False,q_updated=training and before is not None)
            rows.append(row)
        identifier=next_action
    stats=dict(windows=len(rewards),attempts=session.attempts,received=received,target_windows=targets,
        reward_sum=sum(rewards),decisions=len(rewards)-1,td_sum=sum(tds),td_abs_sum=sum(abs(t) for t in tds),switches=changes,
        epsilon_first=eps[0] if eps else None,epsilon_last=eps[-1] if eps else None)
    if not record:return stats
    recovery=recovery_events(rows)
    summary=dict(**labels(),session_id=session.session_id,split=session.split,seed=session.seed,scenario=session.scenario,
        controller='Q_LEARNING',window_size=size,channel_sha256=bank.tapes[session.session_id]['channel_sha256'],
        **summarize_session(rows,recovery))
    # Rule-only categories do not describe a pure Q policy.
    summary['rule_escalation_fallback_applicable']=False
    return dict(summary=summary,windows=rows,recovery=recovery,training=stats)

def evaluate(bank,sessions,model):
    if not isinstance(model,FrozenQ):raise ValueError('Evaluation requires frozen Q')
    if not sessions or any(s.split not in ('VALIDATION','TEST') for s in sessions) or len({s.split for s in sessions})!=1:
        raise ValueError('One explicit held-out split per evaluation')
    before=digest(dict(q=model.q,visits=model.visits))
    runs=[run_episode(bank,s,model.window_size,model) for s in sessions]
    if digest(dict(q=model.q,visits=model.visits))!=before:raise ValueError('Evaluation changed frozen model')
    summaries=[r['summary'] for r in runs]
    return dict(sessions=summaries,windows=[w for r in runs for w in r['windows']],recovery=[e for r in runs for e in r['recovery']],
        aggregate=aggregate(summaries,('split','window_size','controller'))[0],model_unchanged=True)

def selection_key(row):
    if row['split']!='VALIDATION':raise ValueError('Checkpoint/replicate selection is VALIDATION only')
    return (-row['target_window_fraction_mean'],-row['simulated_pdr_mean'],row['outage_fraction_mean'],
        row['mean_theoretical_airtime_ms_mean'],-row['mean_reward_mean'],row['epoch'],row['learner_seed'])
