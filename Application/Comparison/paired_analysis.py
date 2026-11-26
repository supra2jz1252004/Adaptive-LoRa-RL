"""All 28 pairs, matched whole TEST sessions. No packet-level pseudo-replication."""
from itertools import combinations
from . import CONTROLLERS,labels
from .metrics import distribution
METRICS=('pdr','target_fraction','mean_airtime_ms','switches','zero_rx_windows','mean_reward')
def paired(records):
    groups={c:{} for c in CONTROLLERS}
    for r in records:
        if not r['primary']:continue
        if r['session_id'] in groups[r['controller']]:raise ValueError('Duplicate paired session')
        groups[r['controller']][r['session_id']]=r
    differences=[];summaries=[]
    for left,right in combinations(CONTROLLERS,2):
        a,b=groups[left],groups[right]
        if set(a)!=set(b) or len(a)!=12:raise ValueError('Exactly 12 matched TEST sessions required')
        pair=[]
        for sid in sorted(a):
            if any(a[sid][k]!=b[sid][k] for k in ('seed','scenario','channel_sha256','attempts','windows','window_size')):raise ValueError('Session/channel/denominator mismatch')
            row=dict(**labels(),left=left,right=right,direction='LEFT_MINUS_RIGHT',session_id=sid,seed=a[sid]['seed'],
                channel_sha256=a[sid]['channel_sha256'],uncertainty_unit='INDEPENDENT_SIMULATED_TEST_SESSION')
            row.update({m:a[sid][m]-b[sid][m] for m in METRICS});pair.append(row)
        differences+=pair
        for metric in METRICS:
            summaries.append(dict(**labels(),left=left,right=right,direction='LEFT_MINUS_RIGHT',metric=metric,
                units='FRACTION' if metric in ('pdr','target_fraction') else 'MS_PER_ATTEMPT' if metric=='mean_airtime_ms' else 'COUNT_PER_SESSION' if metric in ('switches','zero_rx_windows') else 'REWARD_PER_WINDOW',
                uncertainty_unit='INDEPENDENT_SIMULATED_TEST_SESSION',method='DESCRIPTIVE_NO_SIGNIFICANCE_TEST',bootstrap=False,
                **distribution([r[metric] for r in pair])))
    return differences,summaries
