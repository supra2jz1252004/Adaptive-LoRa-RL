"""Conservative cadence bounds matched to FULL72 firmware, not measured latency."""
from functools import lru_cache
from .profiles import config_by_id,control_id,DEMO8
from Application.PHY.airtime import Phy,calculate
from .profiles import BASE,FULL
@lru_cache(maxsize=160)
def reserve_us(config,profile=BASE):
    # Firmware ToA uses integer microseconds, explicit header/CRC/preamble 8, 60-byte frame.
    t=int(calculate(Phy.catalog(config_by_id(config,profile)),60).total_s*1000000)
    return t+(t+9)//10+15000
def interval_seconds(profile,config):
    if profile not in (FULL,DEMO8):return 12
    return max(12,((reserve_us(config,profile)+2*reserve_us(control_id(profile),profile)+599999)//600000)*12)
def packet_fresh_seconds(profile,config):
    return max(36,2*interval_seconds(profile,config)) if profile in (FULL,DEMO8) else 36
def link_timeout_seconds(profile,config):
    return max(60,3*interval_seconds(profile,config)+12) if profile in (FULL,DEMO8) else 60
def recovery_seconds(profile,config):
    return max(90,4*interval_seconds(profile,config)+12) if profile in (FULL,DEMO8) else 90
def verification_seconds(profile,source,target):
    return max(150,2*interval_seconds(profile,source)+5*interval_seconds(profile,target)+30) if profile in (FULL,DEMO8) else 150
def commissioning_seconds(profile,source,target):
    return max(420,2*interval_seconds(profile,source)+16*interval_seconds(profile,target)+60) if profile in (FULL,DEMO8) else 420
def max_lease_seconds(profile):
    return 3600 if profile in (FULL,DEMO8) else 1800
