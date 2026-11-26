"""Discounted UCB TRAIN scores; frozen policy uses the same Beta evidence gate."""
import math
from .discounted_beta import DiscountedBeta, training_only, train_choice
from .context import context_index

class DCUCB(DiscountedBeta):
    def __init__(self,seed=7100,discount=.98,costs=None):
        super().__init__('DCUCB_V1',seed,discount,costs)

    def scores(self,context,*,split):
        training_only(split);context_index(context)
        evidence=[self.evidence(context,a) for a in range(24)]
        total=sum(s+f for s,f in evidence)
        return tuple(1. if s+f<=1e-12 else min(1.,s/(s+f)+math.sqrt(math.log(max(2.,total+1))/max(s+f,1e-12)))
                     for s,f in evidence)

    def choose(self,context,*,split):
        return train_choice(self.scores(context,split=split),self.costs)
