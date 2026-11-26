"""Predeclared whole-session/seed splits and common attempt-indexed random numbers."""
from dataclasses import dataclass, asdict
import json
from pathlib import Path
import random
from Application.Data_Pipeline.core import digest
from Application.Environment import window_size
from Application.Simulation.environment import REGIMES, SimulatedEnvironment
from . import PAIRING_VERSION, labels
from .rule_based import RuleParameters
from Application.Environment.reward import RewardConfig, RewardModel

ROOT=Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Session:
    session_id: str
    split: str
    seed: int
    scenario: str
    regimes: tuple
    attempts_per_regime: int = 60

    def __post_init__(self):
        if self.split not in ('TRAIN','VALIDATION','TEST') or type(self.seed) is not int:
            raise ValueError('Explicit session split and integer seed required')
        if type(self.attempts_per_regime) is not int or self.attempts_per_regime<=0 or self.attempts_per_regime%20:
            raise ValueError('Regime length must support aligned 5/10/20 windows')
        if not self.regimes or any(r not in REGIMES for r in self.regimes):
            raise ValueError('Invalid scenario regimes')

    @property
    def attempts(self):
        return len(self.regimes)*self.attempts_per_regime

    def schedule(self,size):
        return tuple(r for r in self.regimes for _ in range(self.attempts_per_regime//window_size(size)))

    def metadata(self):
        return dict(**labels(),**asdict(self),attempts=self.attempts)


def load_protocol(path=None):
    settings=json.loads(Path(path or ROOT/'Configuration/phase5.json').read_text(encoding='utf-8'))
    RuleParameters(**settings['rule']);RewardConfig(**settings['reward'])
    if settings['primary_window']!=10 or settings['selection_window']!=10 or settings['sensitivity_windows']!=[5,20]:
        raise ValueError('Predeclared primary/sensitivity sizes required')
    if settings['rule']['target']!=settings['reward']['target'] or settings['tuning_performed'] or settings['hardware_access']:
        raise ValueError('Inconsistent targets or scope')
    if settings['fixed_ids']!=[1,27,63] or settings['best_fixed_candidates']!='ALL_72_CANONICAL':
        raise ValueError('Predeclared reference controllers required')
    if settings['selection_order']!=['target_window_fraction_desc','simulated_pdr_desc','outage_fraction_asc','mean_airtime_asc','catalog_id_asc']:
        raise ValueError('Unsupported selection ordering')
    if set(settings['seeds'])!={'TRAIN','VALIDATION','TEST'} or any(not s for s in settings['seeds'].values()):
        raise ValueError('Three nonempty whole-session split groups required')
    if type(settings['recovery_consecutive_target_windows']) is not int or settings['recovery_consecutive_target_windows']<1:
        raise ValueError('Positive recovery confirmation count required')
    from Application.Environment.reward import number
    number(settings['high_cost_threshold'],0,1,'high cost threshold')
    scenarios=list(settings['scenarios'])
    sessions=[]
    for split,seeds in settings['seeds'].items():
        for i,seed in enumerate(seeds):
            name=scenarios[i%len(scenarios)]
            sessions.append(Session(f'{split.lower()}_{seed}_{name.lower()}',split,seed,name,
                                    tuple(settings['scenarios'][name]),settings['attempts_per_regime']))
    validate_sessions(sessions)
    return settings,tuple(sessions)


def validate_sessions(sessions):
    if not sessions or len({s.seed for s in sessions})!=len(sessions) or len({s.session_id for s in sessions})!=len(sessions):
        raise ValueError('Whole sessions and seeds must be unique across split groups')


def channel_tape(session):
    rng=random.Random(session.seed)
    # All three variates drawn before any controller runs, regardless of success.
    return tuple((rng.random(),rng.gauss(0,1),rng.gauss(0,1)) for _ in range(session.attempts))


class PairedRandom:
    """Adapter to Phase 4 RNG interface; success cannot shift future draws."""
    def __init__(self,tape):
        self.tape=tape
        self.index=-1
        self.signal_index=0

    def random(self):
        if self.signal_index==1:
            raise ValueError('Unexpected incomplete signal draw pair')
        self.index+=1
        if self.index>=len(self.tape):
            raise ValueError('Shared channel tape exhausted')
        self.signal_index=0
        return self.tape[self.index][0]

    def gauss(self,mean,sigma):
        if self.index<0 or self.signal_index>=2:
            raise ValueError('Unexpected Phase 4 RNG call order')
        self.signal_index+=1
        return mean+sigma*self.tape[self.index][self.signal_index]


def paired_environment(session,size,reward=None):
    env=SimulatedEnvironment(seed=session.seed,size=size,schedule=session.schedule(size),reward=reward)
    tape=channel_tape(session)
    env.rng=PairedRandom(tape)
    return env,dict(**labels(),pairing_version=PAIRING_VERSION,channel_sha256=digest(tape),
                    session_id=session.session_id,seed=session.seed,total_attempts=session.attempts,
                    schedule_basis='ATTEMPT_INDEX_NOT_ELAPSED_WALL_TIME',
                    method='One shared uniform and two standard normals per packet; successes do not consume future channel draws.')
