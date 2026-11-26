"""Seeded Thompson reliability sampling only during TRAIN; no epsilon layer."""
from .discounted_beta import DiscountedBeta, training_only, train_choice
from .context import context_index

class DCTS(DiscountedBeta):
    def __init__(self,seed=7100,discount=.98,costs=None):
        super().__init__('DCTS_V1',seed,discount,costs)

    def choose(self,context,*,split):
        training_only(split);context_index(context)
        samples=[self.rng.betavariate(1+s,1+f) for s,f in (self.evidence(context,a) for a in range(24))]
        return train_choice(samples,self.costs)
