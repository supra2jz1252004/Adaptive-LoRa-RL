"""Only the preceding complete simulated window enters the 12-context index."""
from Application.Learning.q_state import Observation, pdr_bin, burst_bin, action_index
from Application.Environment.actions import action
from . import ACTION_IDS, CONTEXT_COUNT, CELL_COUNT, labels

def context_index(value):
    if type(value) is not int or not 0 <= value < CONTEXT_COUNT:
        raise ValueError('Context must be an integer in [0,12)')
    return value

def encode(pdr, burst):
    return pdr_bin(pdr)*3 + burst_bin(burst)

def from_observation(observation):
    if not isinstance(observation, Observation):
        raise TypeError('Explicit closed simulated Observation required')
    # Reuse all frozen Phase6 provenance, completeness, action and bin validation.
    return observation.state() // len(ACTION_IDS)

def decode(context):
    context_index(context)
    return dict(pdr_bin=context//3, burst_bin=context%3)

def context_definition():
    return dict(**labels(), contexts=CONTEXT_COUNT, actions_per_context=24, cells=CELL_COUNT,
                pdr_bins=['[0,0.5)','[0.5,0.9)','[0.9,1)','{1}'], burst_bins=['0','1..2','>=3'],
                encoding='pdr_bin*3 + burst_bin', current_action='METADATA_ONLY_NOT_A_CONTEXT_DIMENSION',
                pdr_burst_source='Exact frozen Phase6 bins; original Learning_Algorithm.md:30',
                context_count_source='Phase6B user authorization; earlier bandit prose did not freeze a count',
                initial='No empty-history context; full #1 observation window counted but not learned',
                forbidden_features=['future_outcome','regime','scenario','seed','floor','building'],
                trailing_burst='CARRIED_ACROSS_ADJACENT_CLOSED_WINDOWS_RESET_AT_EPISODE_START')

def action_mask():
    return dict(**labels(), name='PHASE6B_BANDIT_BENCHMARK24', ids=list(ACTION_IDS),
                actions=[action(i) for i in ACTION_IDS], canonical_catalog_size=72,
                identical_membership_to='PHASE6_Q_BENCHMARK24', status='PROVISIONAL_SIMULATION_ONLY',
                final_physical_action_mask=False, empirical_pareto=False)
