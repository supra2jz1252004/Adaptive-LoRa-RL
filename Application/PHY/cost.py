"""Electrical current assumptions are explicit; RF dBm is never battery power."""
from dataclasses import dataclass
from fractions import Fraction
import math
from .airtime import Phy,calculate
from .payloads import control_packet

def finite(value,name,*,positive=False):
    if type(value) not in (int,float) or not math.isfinite(value) or value<0 or positive and value==0:raise ValueError('Invalid '+name)

@dataclass(frozen=True)
class CurrentAssumption:
    voltage_v:float
    current_a:float
    scope:str
    classification:str
    source:str
    def __post_init__(self):
        finite(self.voltage_v,'voltage',positive=True);finite(self.current_a,'current',positive=True)
        if self.scope not in {'RADIO_TX_ONLY','COMPLETE_NODE_MEASURED_PROFILE'}:raise ValueError('Explicit electrical scope required')
        if self.classification not in {'DATASHEET_TYPICAL_ESTIMATE','SENSITIVITY_ASSUMPTION'}:raise ValueError('Phase 3 has no measured current profile')
        if self.scope!='RADIO_TX_ONLY':raise ValueError('No complete-node measurement supplied')
        if not self.source.strip():raise ValueError('Current assumption source/rationale required')

def transmit_energy(airtime_s,assumption=None):
    if isinstance(airtime_s,bool) or not isinstance(airtime_s,(int,float,Fraction)):raise ValueError('Invalid airtime')
    finite(float(airtime_s),'airtime',positive=True)
    if assumption is None:return None
    if not isinstance(assumption,CurrentAssumption):raise TypeError('CurrentAssumption required')
    return assumption.voltage_v*assumption.current_a*float(airtime_s)

def energy_per_delivery(energy_j,delivery_probability):
    """Scenario ratio, not a reliability admission or retry policy."""
    if energy_j is None or delivery_probability is None:return None
    finite(energy_j,'energy');finite(delivery_probability,'probability')
    if delivery_probability>1:raise ValueError('Probability must not exceed one')
    return None if delivery_probability==0 else energy_j/delivery_probability

def rf_output_mw(configured_dbm):
    if type(configured_dbm) not in (int,float) or not math.isfinite(configured_dbm):raise ValueError('Invalid dBm')
    return 10**(configured_dbm/10)

def current_scenarios():
    return [CurrentAssumption(3.3,ma/1000,'RADIO_TX_ONLY','SENSITIVITY_ASSUMPTION',
        'Analyst scenario 60/90/120 mA, same across powers; not calibrated bounds or confidence intervals.') for ma in (60,90,120)]

def nominal_current(config):
    if config.tx_power_dbm!=17:return None
    return CurrentAssumption(3.3,.090,'RADIO_TX_ONLY','DATASHEET_TYPICAL_ESTIMATE',
        'Semtech Rev4 March2015 p19 Table10 IDDT_H_L: LoRa PA_BOOST +17dBm, external impedance transformation; 3.3V/25C/matched reference conditions. Transfer to Ra-02/other SF/BW is unvalidated.')

def control_exchange(target,transaction_id):
    phy=Phy(9,125000,5)
    rows=[]
    for kind,copies,node in [('CFG',1,'RX'),('READY',2,'TX'),('COMMIT',3,'RX'),('DONE',3,'TX'),('REJECT',2,'TX')]:
        raw=control_packet(kind,transaction_id,target if kind=='CFG' else None);toa=calculate(phy,len(raw))
        rows.append(dict(kind=kind,transmitting_node=node,copies=copies,payload_ascii=raw.decode(),payload_bytes=len(raw),
                         each_airtime_ms=float(toa.total_s*1000),all_copy_airtime_ms=float(toa.total_s*copies*1000),
                         post_send_delays_ms=45*copies,branch='REJECTION_ALTERNATIVE' if kind=='REJECT' else 'NOMINAL_SUCCESS',
                         rf_power_dbm=17))
    successful=[r for r in rows if r['branch']=='NOMINAL_SUCCESS']
    return rows,dict(success_packet_copies=sum(r['copies'] for r in successful),
                    success_aggregate_rf_ms=sum(r['all_copy_airtime_ms'] for r in successful),
                    tx_node_rf_ms=sum(r['all_copy_airtime_ms'] for r in successful if r['transmitting_node']=='TX'),
                    rx_node_rf_ms=sum(r['all_copy_airtime_ms'] for r in successful if r['transmitting_node']=='RX'),
                    aggregate_post_send_delay_ms=sum(r['post_send_delays_ms'] for r in successful),
                    rx_initial_delay_ms=20,tx_fixed_guard_delays_ms=500,
                    rx_ready_wait_limit_ms=1600,rx_done_wait_limit_ms=1800,tx_commit_wait_limit_ms=1600,
                    elapsed_handshake_ms=None,reason='Two-node delays overlap; loss/collision/retries and blocking faults preclude a measured or bounded elapsed-time claim.')
