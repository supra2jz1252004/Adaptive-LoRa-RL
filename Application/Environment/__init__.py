"""Phase 4 offline contracts. No policy, learner or hardware dependencies."""
VERSION = '0.4.0'
STATE_VERSION = '4.0'
REWARD_VERSION = '4.0'
ACTION_VERSION = 'legacy72-v1'
PHASE2_BUILD = '751911d125205c47d1037d26'
PHASE3_BUILD = '95d8560778d151706a53d106'
OBSERVED = 'OBSERVED_REPLAY'
SIMULATED = 'SIMULATED'


def window_size(value):
    if type(value) is not int or value not in (5, 10, 20):
        raise ValueError('Window size must be 5, 10 or 20 attempts')
    return value


def evidence_mode(value):
    if value not in (OBSERVED, SIMULATED):
        raise ValueError('Explicit evidence mode required')
    return value
