"""Past-closed-window hysteresis. No RNG, environment, regime or future fields."""
from dataclasses import dataclass, asdict
import math
from Application.Configuration_Control.catalog import by_id
from Application.Environment.actions import action
from Application.Environment.reward import RewardModel
from .fixed import Decision
from . import LADDER_VERSION, RULE_VERSION, labels

PHASE5_BENCHMARK_ACTION_LADDER = (1, 27, 63)


def ladder_definition():
    model = RewardModel()
    return dict(**labels(), name='PHASE5_BENCHMARK_ACTION_LADDER', version=LADDER_VERSION,
                status='PROVISIONAL_SIMULATION_BENCHMARK_ONLY',
                physically_validated_order=False, canonical_catalog_pruned=False,
                rationale='Existing cheap/intermediate/robust proposals; SF7/9/12, BW125, CR4/5; power10/17/17. Increasing modeled success adjustment and theoretical airtime under the unchanged simulator. No measured monotonic reliability claim.',
                entries=[dict(action=action(i), cost=model.cost(i, 'SIMULATED')) for i in PHASE5_BENCHMARK_ACTION_LADDER])


@dataclass(frozen=True)
class ClosedWindow:
    window_id: str
    action_id: int
    attempts: int
    received: int
    complete: bool = True
    censored: bool = False
    provenance: str = 'SIMULATED'

    def __post_init__(self):
        by_id(self.action_id)
        if type(self.attempts) is not int or self.attempts < 0 or type(self.received) is not int or not 0 <= self.received <= self.attempts:
            raise ValueError('Invalid closed-window counts')
        if not isinstance(self.window_id,str) or not self.window_id:
            raise ValueError('Closed window ID required')
        if type(self.complete) is not bool or type(self.censored) is not bool:
            raise ValueError('Explicit completeness/censor flags required')
        if self.provenance not in ('SIMULATED','OBSERVED_REPLAY'):
            raise ValueError('Unknown evidence mode')

    @property
    def pdr(self):
        return self.received/self.attempts if self.attempts else None

    @classmethod
    def from_result(cls, result):
        w=result['outcome']
        return cls(w['window_id'],result['action']['catalog_id'],w['attempts'],w['received'],
                   w['complete'],w['censored'],result['provenance'])


@dataclass(frozen=True)
class RuleParameters:
    target: float = .90
    downshift_target: float = .95
    bad_windows: int = 2
    good_windows: int = 3
    minimum_dwell_windows: int = 2
    minimum_downshift_attempts: int = 30

    def __post_init__(self):
        for value in (self.target,self.downshift_target):
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0 < value <= 1:
                raise ValueError('Invalid rule threshold')
        if self.downshift_target < self.target:
            raise ValueError('Downshift threshold must be at least target')
        for field in ('bad_windows','good_windows','minimum_dwell_windows','minimum_downshift_attempts'):
            if type(getattr(self,field)) is not int or getattr(self,field)<1:
                raise ValueError('Rule counters must be positive integers')


class RuleController:
    name = 'RULE_HYSTERESIS_V1'
    version = RULE_VERSION

    def __init__(self, parameters=None):
        self.parameters = parameters or RuleParameters()
        self.reset()

    def reset(self, action_id=1):
        if type(action_id) is not int or action_id not in PHASE5_BENCHMARK_ACTION_LADDER:
            raise ValueError('Rule starts on benchmark ladder only')
        self.action_id=action_id
        self.bad=self.good=self.dwell=self.good_attempts=0
        self._seen=set()
        return self.action_id

    def choose(self):
        return self.action_id

    def observe(self, closed):
        if not isinstance(closed,ClosedWindow):
            raise TypeError('Controller receives ClosedWindow only, never an environment')
        if closed.window_id in self._seen:
            raise ValueError('A closed window cannot be consumed twice')
        if closed.action_id!=self.action_id:
            raise ValueError('Outcome belongs to a different applied action')
        self._seen.add(closed.window_id)
        previous=self.action_id
        if closed.provenance!='SIMULATED' or closed.censored or not closed.complete or not closed.attempts:
            self.bad=self.good=self.good_attempts=0
            return Decision(previous,previous,'INSUFFICIENT_DEFINED_SIMULATED_EVIDENCE',dwell_completed=self.dwell)
        self.dwell+=1
        p=self.parameters
        self.bad=self.bad+1 if closed.pdr<p.target else 0
        if closed.pdr>=p.downshift_target:
            self.good+=1;self.good_attempts+=closed.attempts
        else:
            self.good=self.good_attempts=0
        position=PHASE5_BENCHMARK_ACTION_LADDER.index(previous)
        target=previous;reason='HOLD'
        if closed.received==0:
            target=PHASE5_BENCHMARK_ACTION_LADDER[-1]
            reason='FALLBACK' if target!=previous else 'FALLBACK_HOLD'
        elif self.dwell<p.minimum_dwell_windows:
            reason='DWELL'
        elif self.bad>=p.bad_windows:
            if position<len(PHASE5_BENCHMARK_ACTION_LADDER)-1:
                target=PHASE5_BENCHMARK_ACTION_LADDER[position+1];reason='ESCALATE'
            else:reason='AT_LADDER_TOP'
        elif self.good>=p.good_windows and self.good_attempts>=p.minimum_downshift_attempts:
            if position:
                target=PHASE5_BENCHMARK_ACTION_LADDER[position-1];reason='DOWNSHIFT'
            else:reason='AT_LADDER_BOTTOM'
        decision=Decision(previous,target,reason,self.bad,self.good,self.dwell,self.good_attempts)
        if target!=previous:
            self.action_id=target
            self.bad=self.good=self.dwell=self.good_attempts=0
        return decision

    def metadata(self):
        return dict(name=self.name,version=self.version,parameters=asdict(self.parameters),
                    ladder=PHASE5_BENCHMARK_ACTION_LADDER,trained=False,
                    outage_rule='Complete uncensored SIMULATED window with zero receptions; fallback bypasses normal dwell.',
                    downshift_evidence='At least 30 attempts in the consecutive >=95% windows, an engineering guard, not statistical proof.')
