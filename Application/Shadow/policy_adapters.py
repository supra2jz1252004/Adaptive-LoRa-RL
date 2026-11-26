"""Frozen inference and observational hysteresis; no source/transport reference."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from Application.Baselines.fixed import FixedController
from Application.Baselines.rule_based import RuleController,ClosedWindow,PHASE5_BENCHMARK_ACTION_LADDER
from Application.Environment.actions import action
from Application.Learning.q_persistence import load_model as load_q
from Application.Learning.q_state import encode as q_encode, ACTION_IDS
from Application.Bandits.persistence import load_model as load_bandit
from Application.Bandits.context import encode as context_encode
from . import Q_MODEL,DCTS_MODEL,MOCK,LABELS
from .integrity import ROOT,verify_phase7,model_hashes,digest

NAMES=('Fixed #27','Rule hysteresis','Frozen Q-learning','Frozen DCTS')

class Policies:
    def __init__(self,root=ROOT):
        self.root=Path(root);verify_phase7(root)
        self.q,qdoc=load_q(self.root/f'Learned_Models/Phase6/{Q_MODEL}.json')
        self.dcts,bdoc=load_bandit(self.root/f'Learned_Models/Phase6B/{DCTS_MODEL}.json')
        if qdoc['model_id']!=Q_MODEL or bdoc['model_id']!=DCTS_MODEL: raise ValueError('Primary frozen model substitution')
        self.hashes=model_hashes(root);self.frozen_digest=digest([asdict(self.q),asdict(self.dcts)])
        self.fixed=FixedController(27);self.reset()

    def reset(self): self.rule=None

    def verify_unchanged(self):
        if model_hashes(self.root)!=self.hashes or digest([asdict(self.q),asdict(self.dcts)])!=self.frozen_digest:
            raise ValueError('Frozen learned models changed')

    def recommend(self,window,mode,observed):
        if window and mode==MOCK and window['complete'] and not window['censored']:
            if (type(window['attempts']) is not int or window['attempts']!=10 or
                type(window['received']) is not int or not 0<=window['received']<=10 or
                window['verified_pdr']!=window['received']/10 or
                type(window['current_loss_burst']) is not int or window['current_loss_burst']<0):
                raise ValueError('Inconsistent closed synthetic context')
        wid=window['window_id'] if window else None
        def rec(name,identifier=None,reason='INSUFFICIENT EVIDENCE',support='NO COMPLETE SUPPORTED WINDOW',**details):
            return dict(policy=name,source_mode=mode,evidence_label=LABELS[mode],window_id=wid,
                observed_configuration=observed,recommended_configuration=identifier,
                configuration=action(identifier) if identifier is not None else None,reason=reason,support=support,
                differs_from_observed=(identifier!=observed) if identifier is not None and observed is not None else None,
                applied=False,radio_command_sent=False,hypothetical_policy_pdr=None,
                counterfactual='UNSUPPORTED_COUNTERFACTUAL' if mode!=MOCK else 'NOT_EVALUATED_SHADOW_ONLY',**details)
        fixed=rec(NAMES[0],self.fixed.choose(),'FIXED REFERENCE','REFERENCE ONLY; NO PHYSICAL RELIABILITY CLAIM')
        if (not window or mode!=MOCK or not window['complete'] or window['censored'] or window['verified_pdr'] is None):
            self.reset()
            return [fixed]+[rec(n,support='CENSORED / UNKNOWN DENOMINATOR' if mode!=MOCK else 'INCOMPLETE WINDOW') for n in NAMES[1:]]
        if observed not in PHASE5_BENCHMARK_ACTION_LADDER:
            self.rule=None;rule=rec(NAMES[1],reason='INCOMPATIBLE OBSERVED CONFIGURATION',support='NOT IN ACCEPTED RULE LADDER')
        else:
            if self.rule is None or self.rule.action_id!=observed:
                self.rule=RuleController();self.rule.reset(observed)
            trial=deepcopy(self.rule)
            d=trial.observe(ClosedWindow(wid,observed,window['attempts'],window['received']))
            # Accepted thresholds decide, but a proposed switch never becomes an observation.
            trial.action_id=observed
            trial.bad,trial.good,trial.dwell,trial.good_attempts=d.bad_streak,d.good_streak,d.dwell_completed,d.good_attempts
            self.rule=trial
            rule=rec(NAMES[1],d.next_action,d.reason,'OBSERVATIONAL STREAKS; PROPOSAL NEVER APPLIED',
                     observational_counters=dict(bad=trial.bad,good=trial.good,dwell=trial.dwell,good_attempts=trial.good_attempts))
        if observed not in ACTION_IDS:
            q=rec(NAMES[2],reason='INCOMPATIBLE OBSERVED CONFIGURATION',support='OUTSIDE FROZEN Q STATE/ACTION MASK')
        else:
            state=q_encode(window['verified_pdr'],window['current_loss_burst'],observed)
            top=self.q.top(state,1)[0]
            q=rec(NAMES[2],top['action_id'],'MAX FROZEN Q; TIES: COST THEN CATALOG ID',
                'UNVISITED STATE-ACTION' if top['visits']==0 else 'SIMULATOR ESTIMATE; NOT RELIABILITY PROBABILITY',
                model_id=Q_MODEL,state=state,q_value=top['q'],visits=top['visits'])
        context=context_encode(window['verified_pdr'],window['current_loss_burst']);d=self.dcts.decision(context)
        reasons={'NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN':'NO FEASIBLE ARM — HIGHEST POSTERIOR MEAN FALLBACK',
                 'NO_LEARNED_EVIDENCE_CHEAPEST':'INSUFFICIENT LEARNED EVIDENCE — CHEAPEST FALLBACK',
                 'CHEAPEST_RELIABILITY_FEASIBLE':'CHEAPEST POSTERIOR-MEAN-GATED ARM — NOT A CONFIDENCE BOUND'}
        bandit=rec(NAMES[3],d['action_id'],reasons[d['reason']],
            'NO CONFIDENCE-SUPPORTED RELIABILITY; PRIMARY MODEL HAS 0 FEASIBLE CELLS',
            model_id=DCTS_MODEL,context=context,feasible_count=d['feasible_count'],posterior=d['selected'])
        return [fixed,rule,q,bandit]
