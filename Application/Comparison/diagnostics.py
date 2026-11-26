"""Inspect saved Q/posterior support and chosen actions without running policies."""
from collections import Counter
import math
from . import Q_MODEL,DCTS_MODEL,UCB_MODEL,labels
from .metrics import distribution,near

def bandit_audit(payload,rows):
    m=payload['model'];ids=payload['action_mask']['ids'];cells=[];policy=[]
    for c in range(12):
        arms=[]
        for j,a in enumerate(ids):
            s,f=m['successes'][c][j],m['failures'][c][j]
            alpha,beta=1+s,1+f;mu=alpha/(alpha+beta);n=s+f
            if min(s,f)<0 or not math.isfinite(n):raise ValueError('Invalid posterior evidence')
            row=dict(**labels(),context_id=c,action_id=a,alpha=alpha,beta=beta,posterior_mean=mu,effective_evidence=n,
                lifetime_updates=m['visits'][c][j],cost=m['costs'][j],feasible=mu>=m['target'] and n>=m['min_evidence'])
            arms.append(row);cells.append(row)
        feasible=[a for a in arms if a['feasible']]
        if max(a['effective_evidence'] for a in arms)<=m['zero_tolerance']:
            chosen=min(arms,key=lambda a:(a['cost'],a['action_id']));reason='NO_LEARNED_EVIDENCE_CHEAPEST'
        elif feasible:
            chosen=min(feasible,key=lambda a:(a['cost'],-a['posterior_mean'],-a['effective_evidence'],a['action_id']));reason='CHEAPEST_RELIABILITY_FEASIBLE'
        else:
            chosen=min(arms,key=lambda a:(-a['posterior_mean'],-a['effective_evidence'],a['cost'],a['action_id']));reason='NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN'
        policy.append(dict(context_id=c,chosen_action=chosen['action_id'],reason=reason,feasible_cells=len(feasible),feasible_fraction=len(feasible)/24))
    counts=Counter()
    for r in rows:
        if r['bootstrap_window']:
            if r['action_id']!=1:raise ValueError('Bandit bootstrap changed')
            continue
        c=r['context_used_for_this_action'];p=policy[c]
        if (r['action_id'],r['action_reason'])!=(p['chosen_action'],p['reason']) or r['statistics_updated']:raise ValueError('Saved deterministic bandit choice differs')
        counts[r['action_reason']]+=1
    total=sum(r['effective_evidence'] for r in cells);decay=m['discount'];expected=m['updates'] if decay==1 else (1-decay**m['updates'])/(1-decay)
    if not near(total,expected):raise ValueError('Global evidence accounting differs')
    audit=dict(**labels(),algorithm=m['algorithm'],discount=decay,prior=[1,1],contexts=12,cells=288,
        contexts_ever_updated=sum(any(v>0 for v in row) for row in m['visits']),cells_ever_updated=sum(v>0 for row in m['visits'] for v in row),
        lifetime_updates=m['updates'],effective_evidence_total=total,effective_evidence=distribution([r['effective_evidence'] for r in cells]),
        posterior_mean=distribution([r['posterior_mean'] for r in cells]),alpha_range=[min(r['alpha'] for r in cells),max(r['alpha'] for r in cells)],
        beta_range=[min(r['beta'] for r in cells),max(r['beta'] for r in cells)],feasible_cells=sum(r['feasible'] for r in cells),
        context_policy=policy,applied_decisions=sum(counts.values()),decision_counts={k:counts[k] for k in ['CHEAPEST_RELIABILITY_FEASIBLE','NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN','NO_LEARNED_EVIDENCE_CHEAPEST']},
        evidence_half_life_train_decisions=None if decay==1 else math.log(.5)/math.log(decay),
        evidence_survival_by_age={str(age):decay**age for age in [0,10,25,50,100,250,500]},
        gate_is_statistical_lower_confidence_bound=False,currently_supported_not_equal_ever_visited=True,model_updated=False)
    return audit,cells

def q_audit(payload,rows):
    m=payload['model'];q=m['q'];visits=m['visits'];ids=payload['action_mask']['ids'];chosen=[]
    for r in rows:
        if r['bootstrap_window']:continue
        state=r['state_used_for_this_action'];j=ids.index(r['action_id'])
        winner=min(range(24),key=lambda col:(-q[state][col],m['costs'][col],ids[col]))
        if winner!=j or r['q_updated']:raise ValueError('Frozen Q decision or update differs')
        chosen.append(dict(**labels(),session_id=r['session_id'],window_index=r['window_index'],state=state,action_id=ids[j],visits=visits[state][j],q=q[state][j],
            state_unvisited=not any(visits[state]),unvisited_zero_beats_negative=visits[state][j]==0 and q[state][j]==0 and any(x<0 for x in q[state])))
    visited=sum(v>0 for row in visits for v in row);states=sum(any(row) for row in visits)
    return dict(**labels(),states=288,entries=6912,states_visited=states,state_action_cells_visited=visited,
        unvisited_cells=6912-visited,unvisited_fraction=(6912-visited)/6912,zero_q_cells=sum(v==0 for row in q for v in row),
        decisions=len(chosen),chosen_unvisited_cells=sum(r['visits']==0 for r in chosen),
        chosen_unvisited_states=sum(r['state_unvisited'] for r in chosen),chosen_zero_q=sum(r['q']==0 for r in chosen),
        chosen_unvisited_zero_over_negative=sum(r['unvisited_zero_beats_negative'] for r in chosen),
        explanation_status='STRUCTURAL_DIAGNOSIS_NOT_CAUSAL_ABLATION',state_includes_current_action=True,
        hysteresis_or_switch_penalty=False,model_updated=False),chosen

def diagnose(data):
    qb=next(b for b in data['primary'] if b['controller']=='PRIMARY_Q')
    db=next(b for b in data['primary'] if b['controller']=='PRIMARY_DCTS')
    ub=next(b for b in data['primary'] if b['controller']=='DCUCB')
    q,choices=q_audit(data['models'][Q_MODEL],qb['windows'])
    d,dc=bandit_audit(data['models'][DCTS_MODEL],db['windows'])
    u,uc=bandit_audit(data['models'][UCB_MODEL],ub['windows'])
    return dict(q=q,q_choices=choices,dcts=d,ucb=u,posterior_cells=[dict(r,controller=c) for c,rs in [('PRIMARY_DCTS',dc),('DCUCB',uc)] for r in rs])
