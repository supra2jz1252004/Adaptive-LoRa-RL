"""288 past-only states using the existing exact project bin proposal."""
from dataclasses import dataclass
from Application.Environment.reward import number
from Application.Environment.actions import action
from . import ACTION_IDS,labels

STATE_COUNT=4*3*len(ACTION_IDS)
ENTRY_COUNT=STATE_COUNT*len(ACTION_IDS)

def action_index(identifier):
    if type(identifier) is not int or identifier not in ACTION_IDS:
        raise ValueError('Action outside PHASE6_Q_BENCHMARK24')
    return ACTION_IDS.index(identifier)

def pdr_bin(pdr):
    number(pdr,0,1,'closed PDR')
    return 0 if pdr<.5 else 1 if pdr<.9 else 2 if pdr<1 else 3

def burst_bin(burst):
    if type(burst) is not int or burst<0:raise ValueError('Nonnegative integer trailing loss burst required')
    return 0 if burst==0 else 1 if burst<=2 else 2

def encode(pdr,burst,current_action):
    return (pdr_bin(pdr)*3+burst_bin(burst))*24+action_index(current_action)

def decode(index):
    if type(index) is not int or not 0<=index<STATE_COUNT:raise ValueError('Invalid Q state index')
    return dict(pdr_bin=index//72,burst_bin=index//24%3,current_action=ACTION_IDS[index%24])

@dataclass(frozen=True)
class Observation:
    """A controller receives no seed, regime, schedule or next outcome."""
    received: int
    attempts: int
    trailing_loss_burst: int
    current_action: int
    provenance: str='SIMULATED'
    complete: bool=True
    censored: bool=False

    def state(self):
        if self.provenance!='SIMULATED' or self.complete is not True or self.censored is not False:
            raise ValueError('Q admits complete uncensored SIMULATED evidence only')
        if type(self.attempts) is not int or self.attempts<=0 or type(self.received) is not int or not 0<=self.received<=self.attempts:
            raise ValueError('No Q state exists before a valid closed window')
        return encode(self.received/self.attempts,self.trailing_loss_burst,self.current_action)

def state_definition():
    return dict(**labels(),states=STATE_COUNT,actions_per_state=24,q_entries=ENTRY_COUNT,
        pdr_bins=['[0,0.5)','[0.5,0.9)','[0.9,1)','{1}'],burst_bins=['0','1..2','>=3'],
        source='Documentation/Learning_Algorithm.md:30',
        interpretation='Existing exact proposal, frozen for Phase6; not fitted or physically validated.',
        burst='TRAILING_LOSS_BURST_ACROSS_CLOSED_WINDOWS',
        encoding='(pdr_bin*3 + burst_bin)*24 + index_of_current_canonical_action',
        empty_history='NO_STATE; first full window uses #1 and creates first observation; no Q update',
        state_input_fields=list(Observation.__dataclass_fields__),rssi_snr='DIAGNOSTICS_ONLY')

def action_mask():
    return dict(**labels(),name='PHASE6_Q_BENCHMARK24',ids=list(ACTION_IDS),
        actions=[action(i) for i in ACTION_IDS],status='PROVISIONAL_SIMULATION_ONLY',
        empirical_pareto=False,final_physical_action_mask=False,canonical_catalog_size=72)
