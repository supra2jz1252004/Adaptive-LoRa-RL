"""Independent Beta sufficient statistics with global age, TRAIN-only mutation."""
from dataclasses import dataclass
import math
import random
from Application.Environment.reward import number
from Application.Learning.q_learning import modeled_costs
from Application.Baselines.metrics import distribution
from . import ACTION_IDS, CONTEXT_COUNT, CELL_COUNT
from .context import context_index, action_index, from_observation

ALGORITHMS = ('DCTS_V1','DCUCB_V1')

def training_only(split):
    if split != 'TRAIN':
        raise ValueError('Only TRAIN can select exploratory actions or update evidence')

def train_choice(scores, costs, target=.9):
    if len(scores)!=24 or len(costs)!=24:
        raise ValueError('Exactly 24 action scores/costs required')
    for v in (*scores,*costs): number(v,0,1,'score/cost')
    feasible=[i for i,v in enumerate(scores) if v>=target]
    if feasible:
        col=min(feasible,key=lambda i:(costs[i],-scores[i],ACTION_IDS[i]))
    else:
        col=min(range(24),key=lambda i:(-scores[i],costs[i],ACTION_IDS[i]))
    return ACTION_IDS[col]

@dataclass(frozen=True)
class FrozenBandit:
    algorithm: str
    successes: tuple
    failures: tuple
    visits: tuple
    costs: tuple
    discount: float
    learner_seed: int
    epoch: int
    window_size: int
    updates: int
    target: float=.9
    min_evidence: float=3.
    evidence_weight: float=1.
    zero_tolerance: float=1e-12
    ucb_coefficient: float=1.

    def __post_init__(self):
        if self.algorithm not in ALGORITHMS: raise ValueError('Unknown bandit algorithm')
        if type(self.learner_seed) is not int or type(self.epoch) is not int or self.epoch<0:
            raise ValueError('Invalid seed/epoch')
        if self.window_size not in (5,10,20) or type(self.window_size) is not int:
            raise ValueError('Invalid window size')
        number(self.discount,0,1,'discount')
        if self.discount<=0: raise ValueError('Positive discount required')
        if (self.target,self.min_evidence,self.evidence_weight,self.zero_tolerance,self.ucb_coefficient)!=(.9,3.,1.,1e-12,1.):
            raise ValueError('Frozen Phase6B design mismatch')
        for table in (self.successes,self.failures,self.visits):
            if type(table) is not tuple or len(table)!=12 or any(type(r) is not tuple or len(r)!=24 for r in table):
                raise ValueError('Immutable 12x24 arrays required')
        if type(self.costs) is not tuple or len(self.costs)!=24: raise ValueError('24 immutable costs required')
        for r in self.successes+self.failures:
            for v in r:
                if type(v) not in (int,float) or not math.isfinite(v) or v<0: raise ValueError('Invalid nonnegative evidence')
        for r in self.visits:
            if any(type(v) is not int or v<0 for v in r): raise ValueError('Invalid lifetime visits')
        if type(self.updates) is not int or self.updates!=sum(map(sum,self.visits)):
            raise ValueError('Lifetime visit/update mismatch')
        for v in self.costs: number(v,0,1,'modeled cost')

    def candidates(self,context):
        context_index(context)
        rows=[]
        for col,identifier in enumerate(ACTION_IDS):
            s=self.successes[context][col];f=self.failures[context][col]
            alpha=1+s;beta=1+f;n=s+f;mu=alpha/(alpha+beta)
            rows.append(dict(action_id=identifier,alpha=alpha,beta=beta,posterior_mean=mu,effective_evidence=n,
                cost=self.costs[col],feasible=mu>=self.target and n>=self.min_evidence,
                lifetime_updates=self.visits[context][col],posterior_variance=alpha*beta/((alpha+beta)**2*(alpha+beta+1))))
        return rows

    def decision(self,context):
        rows=self.candidates(context)
        feasible=[r for r in rows if r['feasible']]
        if all(r['effective_evidence']<=self.zero_tolerance for r in rows):
            chosen=min(rows,key=lambda r:(r['cost'],r['action_id']))
            reason='NO_LEARNED_EVIDENCE_CHEAPEST'
        elif feasible:
            chosen=min(feasible,key=lambda r:(r['cost'],-r['posterior_mean'],-r['effective_evidence'],r['action_id']))
            reason='CHEAPEST_RELIABILITY_FEASIBLE'
        else:
            chosen=min(rows,key=lambda r:(-r['posterior_mean'],-r['effective_evidence'],r['cost'],r['action_id']))
            reason='NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN'
        return dict(action_id=chosen['action_id'],reason=reason,selected=chosen,
                    feasible_count=len(feasible),candidates=rows)

    def choose(self,context): return self.decision(context)['action_id']

class DiscountedBeta:
    """Lazy age equals global discount mathematically, within IEEE-754 rounding.

    A global update tick advances for every selected outcome. Each cell retains
    mass and its last update tick. Reading any arm ages it to the global tick;
    no arm escapes forgetting because it was not selected. Frozen snapshots
    materialize aged evidence without mutating raw counts, age or RNG.
    """
    def __init__(self,algorithm,seed=7100,discount=.98,costs=None):
        if algorithm not in ALGORITHMS: raise ValueError('Unknown algorithm')
        number(discount,0,1,'discount')
        if discount<=0 or type(seed) is not int: raise ValueError('Invalid discount/seed')
        self.algorithm=algorithm;self.seed=seed;self.discount=discount
        self.costs=tuple(modeled_costs() if costs is None else costs)
        if len(self.costs)!=24: raise ValueError('24 modeled costs required')
        for v in self.costs: number(v,0,1,'modeled cost')
        self.successes=[[0.]*24 for _ in range(12)];self.failures=[[0.]*24 for _ in range(12)]
        self.last_tick=[[0]*24 for _ in range(12)];self.visits=[[0]*24 for _ in range(12)]
        self.tick=0;self.rng=random.Random(seed)

    def evidence(self,context,col):
        context_index(context)
        if type(col) is not int or not 0<=col<24: raise ValueError('Invalid action column')
        factor=self.discount**(self.tick-self.last_tick[context][col])
        return self.successes[context][col]*factor,self.failures[context][col]*factor

    def update(self,context,identifier,outcome,*,split):
        training_only(split);context_index(context);col=action_index(identifier)
        from_observation(outcome)
        if outcome.current_action!=identifier: raise ValueError('Outcome must belong to selected action')
        p=outcome.received/outcome.attempts
        self.tick+=1
        s,f=self.evidence(context,col)
        self.successes[context][col]=s+p
        self.failures[context][col]=f+(1-p)
        self.last_tick[context][col]=self.tick;self.visits[context][col]+=1

    def freeze(self,epoch,window_size):
        rows=[[self.evidence(c,a) for a in range(24)] for c in range(12)]
        return FrozenBandit(self.algorithm,tuple(tuple(v[0] for v in r) for r in rows),
            tuple(tuple(v[1] for v in r) for r in rows),tuple(map(tuple,self.visits)),self.costs,
            self.discount,self.seed,epoch,window_size,self.tick)

def coverage(model):
    candidates=[r for c in range(12) for r in model.candidates(c)]
    visited=sum(any(r) for r in model.visits);cells=sum(v>0 for r in model.visits for v in r)
    n=[r['effective_evidence'] for r in candidates]
    return dict(contexts_visited=visited,context_coverage=visited/12,context_action_cells_updated=cells,
        context_action_coverage=cells/288,lifetime_updates=model.updates,effective_evidence_total=sum(n),
        effective_evidence_distribution=distribution(n),effective_evidence_retained_fraction=sum(n)/model.updates if model.updates else None,
        alpha_range=[min(r['alpha'] for r in candidates),max(r['alpha'] for r in candidates)],
        beta_range=[min(r['beta'] for r in candidates),max(r['beta'] for r in candidates)],
        posterior_mean_range=[min(r['posterior_mean'] for r in candidates),max(r['posterior_mean'] for r in candidates)],
        posterior_variance_distribution=distribution([r['posterior_variance'] for r in candidates]),
        feasible_cells=sum(r['feasible'] for r in candidates),
        contexts_with_feasible_actions=sum(any(r['feasible'] for r in model.candidates(c)) for c in range(12)))
