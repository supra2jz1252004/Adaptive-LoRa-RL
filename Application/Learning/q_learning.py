"""Standard off-policy table updates with explicit split/evidence gates."""
from dataclasses import dataclass
import math
import random
from Application.Environment.reward import number,RewardModel
from . import ACTION_IDS
from .q_state import STATE_COUNT,ENTRY_COUNT,action_index,decode

def epsilon_at(index,total,start=.20,end=.03):
    if type(total) is not int or total<2 or type(index) is not int or not 0<=index<total:
        raise ValueError('Epsilon requires a valid global TRAIN decision index')
    number(start,0,1,'epsilon start');number(end,0,start,'epsilon end')
    return start+(end-start)*index/(total-1)

def modeled_costs():
    reward=RewardModel()
    return tuple(reward.cost(i,'SIMULATED')['normalized_cost'] for i in ACTION_IDS)

def validate_arrays(q,visits):
    if len(q)!=STATE_COUNT or len(visits)!=STATE_COUNT or any(len(r)!=24 for r in (*q,*visits)):
        raise ValueError('Q and visits must both be 288 x 24')
    if any(type(x) not in (int,float) or not math.isfinite(x) for r in q for x in r):raise ValueError('Finite Q required')
    if any(type(x) is not int or x<0 for r in visits for x in r):raise ValueError('Nonnegative integer visits required')

@dataclass(frozen=True)
class FrozenQ:
    q: tuple
    visits: tuple
    costs: tuple
    alpha: float
    gamma: float
    learner_seed: int
    epoch: int
    window_size: int

    def __post_init__(self):
        validate_arrays(self.q,self.visits)
        if not isinstance(self.q,tuple) or not isinstance(self.visits,tuple) or any(not isinstance(r,tuple) for r in (*self.q,*self.visits)):
            raise ValueError('Frozen Q requires immutable tuple rows')
        if not isinstance(self.costs,tuple) or len(self.costs)!=24:raise ValueError('24 frozen costs required')
        for c in self.costs:number(c,0,1,'cost')
        number(self.alpha,0,1,'alpha');number(self.gamma,0,1,'gamma')
        if type(self.learner_seed) is not int or type(self.epoch) is not int or self.epoch<0 or self.window_size not in (5,10,20):raise ValueError('Invalid model identity')

    def choose(self,state):
        decode(state)
        column=min(range(24),key=lambda j:(-self.q[state][j],self.costs[j],ACTION_IDS[j]))
        return ACTION_IDS[column]

    def top(self,state,count=3):
        decode(state)
        return [dict(action_id=ACTION_IDS[j],q=self.q[state][j],cost=self.costs[j],visits=self.visits[state][j])
                for j in sorted(range(24),key=lambda j:(-self.q[state][j],self.costs[j],ACTION_IDS[j]))[:count]]

class QLearner:
    def __init__(self,seed=6100,alpha=.1,gamma=.5,costs=None):
        if type(seed) is not int:raise ValueError('Integer learner seed required')
        number(alpha,0,1,'alpha');number(gamma,0,1,'gamma')
        self.q=[[0.]*24 for _ in range(STATE_COUNT)]
        self.visits=[[0]*24 for _ in range(STATE_COUNT)]
        self.alpha,self.gamma,self.seed=alpha,gamma,seed
        self.rng=random.Random(seed);self.costs=tuple(costs or modeled_costs())

    def choose(self,state,epsilon,*,split='TRAIN'):
        if split!='TRAIN':raise ValueError('Mutable learner action selection is TRAIN only; use FrozenQ')
        decode(state);number(epsilon,0,1,'epsilon')
        if self.rng.random()<epsilon:return self.rng.choice(ACTION_IDS)
        highest=max(self.q[state][j] for j in range(24))
        return ACTION_IDS[self.rng.choice([j for j in range(24) if self.q[state][j]==highest])]

    def update(self,state,action,reward,next_state,*,terminal,split,provenance):
        if split!='TRAIN' or provenance!='SIMULATED':raise ValueError('Only TRAIN SIMULATED outcomes may update Q')
        if type(terminal) is not bool:raise ValueError('Terminal flag must be explicit')
        decode(state);j=action_index(action)
        if type(reward) not in (int,float) or not math.isfinite(reward):raise ValueError('Finite defined reward required')
        if not terminal:decode(next_state)
        elif next_state is not None:decode(next_state)
        target=reward+(0 if terminal else self.gamma*max(self.q[next_state][j] for j in range(24)))
        td=target-self.q[state][j]
        self.q[state][j]+=self.alpha*td;self.visits[state][j]+=1
        return td

    def freeze(self,epoch,window_size):
        return FrozenQ(tuple(map(tuple,self.q)),tuple(map(tuple,self.visits)),self.costs,self.alpha,self.gamma,self.seed,epoch,window_size)

def coverage(model):
    values=[v for row in model.q for v in row];counts=[n for row in model.visits for n in row]
    from Application.Baselines.metrics import distribution
    visited=sum(n>0 for n in counts);states=sum(any(row) for row in model.visits)
    return dict(states_visited=states,state_fraction=states/STATE_COUNT,state_action_pairs_visited=visited,
                state_action_fraction=visited/ENTRY_COUNT,unvisited_fraction=1-visited/ENTRY_COUNT,
                zero_q_fraction=sum(v==0 for v in values)/ENTRY_COUNT,total_updates=sum(counts),
                q_min=min(values),q_max=max(values),visit_count_distribution=distribution(counts),
                nonzero_visit_distribution=distribution([n for n in counts if n]))
