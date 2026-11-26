"""Build the entire fixed-action tape before any recommendation is calculated."""
from Application.Simulation.environment import SimulatedEnvironment
from . import MOCK
from .events import from_record
from .integrity import load_config, ROOT

def load(root=ROOT):
    c=load_config(root);sim=SimulatedEnvironment(seed=c['seed'],size=10,schedule=c['schedule']);events=[]
    for _ in c['schedule']:
        result=sim.step(c['observed_mock_configuration'])
        for i,row in enumerate(result['attempts']):
            events.append(from_record(row,len(events)+1,MOCK,closed_window=result['outcome'] if i==9 else None))
    return events,dict(source_mode=MOCK,source_version='shadow-mock-8A.0',seed=c['seed'],
        schedule=c['schedule'],observed_configuration=1,simulator=sim.metadata(),
        payload_bytes_status='32_BYTE_SYNTHETIC_ASSUMPTION',source_influenced_by_recommendations=False)
