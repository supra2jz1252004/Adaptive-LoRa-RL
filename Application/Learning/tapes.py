"""Exact memoization of existing simulator windows; no new physics equations."""
from dataclasses import dataclass
import json
from Application.Baselines.protocol import PairedRandom,channel_tape
from Application.Simulation.environment import SimulatedEnvironment
from Application.Environment.reward import RewardConfig,RewardModel
from Application.Data_Pipeline.core import digest
from . import ACTION_IDS
from .protocol import ROOT,prior_build
from .q_state import action_index,Observation

@dataclass(frozen=True)
class Sample:
    action_id:int
    attempts:int
    received:int
    mask:str
    pdr:float
    reward:float
    airtime_ms:float
    cost:float
    energy:float|None
    energy_classification:str
    rssi:tuple
    snr:tuple
    regime:str
    duration_s:float

class TapeBank:
    def __init__(self,root=ROOT,*,test_authorization=None):
        self.root=root;self.path,self.manifest=prior_build(root)
        self.tapes={r['session_id']:r for r in map(json.loads,(self.path/'common_random_tapes.jsonl').read_text(encoding='utf-8').splitlines())}
        self.cache={};self.test_authorization=test_authorization
        if test_authorization is not None:
            from .q_persistence import validate_selection_receipt
            validate_selection_receipt(test_authorization,root)
        self.reward=RewardModel(RewardConfig(**self.manifest['metadata']['settings']['reward']))
        self.costs=tuple(self.reward.cost(i,'SIMULATED')['normalized_cost'] for i in ACTION_IDS)

    def windows(self,session,size):
        if session.split=='TEST' and self.test_authorization is None:raise ValueError('TEST locked until all model selections are frozen')
        if size not in (5,10,20):raise ValueError('Invalid window size')
        tape=self.tapes.get(session.session_id)
        if not tape or tape['split']!=session.split or tape['seed']!=session.seed or tape['scenario']!=session.scenario:
            raise ValueError('Session must match frozen Phase5 tape')
        if digest(channel_tape(session))!=tape['channel_sha256']:raise ValueError('Frozen channel tape differs')
        # Only the exact saved Phase5 schedule is admitted; same label/seed is insufficient.
        expected=next(s for s in self.manifest['metadata']['session_split']['sessions'] if s['session_id']==session.session_id)
        if list(session.regimes)!=expected['regimes'] or session.attempts_per_regime!=expected['attempts_per_regime']:
            raise ValueError('Frozen scenario schedule differs')
        key=(session.session_id,size)
        if key not in self.cache:
            rows=[{} for _ in session.schedule(size)]
            for identifier in ACTION_IDS:
                env=SimulatedEnvironment(seed=session.seed,size=size,schedule=session.schedule(size),reward=self.reward)
                env.rng=PairedRandom(tuple(tuple(x) for x in tape['variates']))
                for index in range(len(rows)):
                    before=env.time_s;result=env.step(identifier);w=result['outcome'];c=result['cost']
                    received=[a for a in result['attempts'] if a['evidence_type']=='DIRECT_RECEIVED']
                    rows[index][identifier]=Sample(identifier,size,w['received'],
                        ''.join('1' if a['evidence_type']=='DIRECT_RECEIVED' else '0' for a in result['attempts']),
                        w['pdr_observed'],result['reward']['value'],c['airtime']['airtime_ms'],c['normalized_cost'],
                        c['estimated_radio_tx_energy_j'],c['energy_classification'],
                        tuple(a['rssi_dbm'] for a in received),tuple(a['snr_db'] for a in received),w['regime'],
                        max(env.assumptions.minimum_attempt_interval_s,c['airtime']['airtime_ms']/1000+env.assumptions.control_listen_s)*size)
            self.cache[key]=tuple(rows)
        return self.cache[key]

class CachedEpisode:
    """Simulator adapter. Only the selected action's closed sample is returned."""
    def __init__(self,bank,session,size):
        self._windows=bank.windows(session,size);self.index=0;self.burst=0
        self.session=session;self.size=size;self.elapsed=0.

    @property
    def terminal(self):return self.index==len(self._windows)

    def step(self,identifier):
        action_index(identifier)
        if self.terminal:raise ValueError('Terminal episode requires a new reset instance')
        sample=self._windows[self.index][identifier]
        for bit in sample.mask:self.burst=0 if bit=='1' else self.burst+1
        self.index+=1;self.elapsed+=sample.duration_s
        return sample,Observation(sample.received,sample.attempts,self.burst,identifier)
