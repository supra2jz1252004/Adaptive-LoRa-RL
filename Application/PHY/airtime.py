"""Semtech SX1276/77/78/79 Rev.4 (March 2015), section 4.1.1.7, p31.

This model is restricted to SF7..12, BW125/250/500 kHz, PL1..255,
and programmed preambles6..65535. SF6 needs a distinct mode contract.
No hardware timing, startup delay or control listening is included.
"""
from dataclasses import dataclass
from fractions import Fraction
from . import MODEL_VERSION

def integer(value,low,high,name):
    if type(value) is not int or not low<=value<=high:raise ValueError(f'{name} must be an integer {low}..{high}')

def required_ldro(sf,bw_hz):
    integer(sf,7,12,'sf')
    if type(bw_hz) is not int or bw_hz not in (125000,250000,500000):raise ValueError('Unsupported bandwidth Hz')
    return 1000*(1<<sf)>16*bw_hz

def legacy_ldro(sf,bw_hz):
    required_ldro(sf,bw_hz)
    return 1000//(bw_hz//(1<<sf))>16

@dataclass(frozen=True)
class Phy:
    sf:int
    bandwidth_hz:int
    coding_rate_denominator:int
    preamble_symbols:int=8
    implicit_header:bool=False
    crc:bool=True
    ldro:bool|None=None

    def __post_init__(self):
        required_ldro(self.sf,self.bandwidth_hz)
        integer(self.coding_rate_denominator,5,8,'coding rate denominator')
        integer(self.preamble_symbols,6,65535,'programmed preamble')
        if type(self.implicit_header) is not bool or type(self.crc) is not bool:raise ValueError('Header/CRC must be boolean')
        if self.ldro is not None and type(self.ldro) is not bool:raise ValueError('LDRO must be boolean or None (required policy)')

    @classmethod
    def catalog(cls,config,**overrides):
        return cls(config.sf,config.bandwidth_khz*1000,config.coding_rate_denominator,**overrides)

@dataclass(frozen=True)
class Airtime:
    symbol_s:Fraction
    preamble_s:Fraction
    payload_symbols:int
    payload_s:Fraction
    total_s:Fraction
    ldro:bool
    ldro_requirement_met:bool

    def as_dict(self):
        return dict(model_version=MODEL_VERSION,classification='THEORETICAL_RF_AIRTIME',symbol_ms=float(self.symbol_s*1000),
                    preamble_ms=float(self.preamble_s*1000),payload_symbols=self.payload_symbols,payload_ms=float(self.payload_s*1000),
                    airtime_ms=float(self.total_s*1000),airtime_exact_seconds=str(self.total_s),ldro=self.ldro,
                    ldro_requirement_met=self.ldro_requirement_met)

def calculate(phy,payload_bytes):
    if not isinstance(phy,Phy):raise TypeError('Expected explicit Phy configuration')
    integer(payload_bytes,1,255,'payload bytes')
    required=required_ldro(phy.sf,phy.bandwidth_hz);de=required if phy.ldro is None else phy.ldro
    numerator=8*payload_bytes-4*phy.sf+28+16*phy.crc-20*phy.implicit_header
    denominator=4*(phy.sf-2*de)
    ceil=-(-numerator//denominator)
    symbols=8+max(ceil*phy.coding_rate_denominator,0)
    symbol=Fraction(1<<phy.sf,phy.bandwidth_hz)
    preamble=(Fraction(phy.preamble_symbols)+Fraction(17,4))*symbol
    payload=symbols*symbol
    return Airtime(symbol,preamble,symbols,payload,preamble+payload,de,not required or de)

def scheduling(airtime_s,nominal_interval_s=2.0,control_listen_s=.450,other_overhead_s=0.0):
    import math
    for name,v in [('airtime',airtime_s),('interval',nominal_interval_s),('listen',control_listen_s),('overhead',other_overhead_s)]:
        if isinstance(v,bool) or not isinstance(v,(int,float,Fraction)) or not math.isfinite(v) or v<0:raise ValueError('Invalid '+name)
    if airtime_s==0:raise ValueError('Airtime must be positive')
    period=max(float(nominal_interval_s),float(airtime_s)+float(control_listen_s)+float(other_overhead_s))
    return dict(rf_only_frequency_hz=1/float(airtime_s),nominal_epoch_period_s=period,nominal_epoch_frequency_hz=1/period,
                scheduling_assumption='No CFG request; constant pre-send overhead; other_overhead_s explicit; not measured or a regulatory allowance.',
                control_listen_s=control_listen_s,other_overhead_s=other_overhead_s)
