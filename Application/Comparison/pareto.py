"""Metric-set-specific weak/strict dominance. Equality and mixed trade-offs do not dominate."""
import math
from . import labels
def dominates(a,b,objectives,tolerance=1e-12):
    differences=[]
    for key,direction in objectives.items():
        if direction not in ('min','max'):raise ValueError('Unknown objective direction')
        x,y=a[key],b[key]
        if x is None or y is None or not math.isfinite(x) or not math.isfinite(y):raise ValueError('Missing/nonfinite Pareto objective')
        differences.append((x-y)*(1 if direction=='max' else -1))
    if not differences:raise ValueError('Empty Pareto metric set')
    return all(d>=-tolerance for d in differences) and any(d>tolerance for d in differences)
def analyze(rows,spec):
    return [dict(**labels(),metric_set=name,controller=r['controller'],objectives=objectives,
                 pareto_efficient=not (dominated:=[s['controller'] for s in rows if s['controller']!=r['controller'] and dominates(s,r,objectives,spec['tolerance'])]),
                 dominated_by=dominated,scope='ONLY_THE_NAMED_FROZEN_AGGREGATE_METRICS',statistical_dominance_claim=False)
            for name,objectives in spec['metric_sets'].items() for r in rows]
