"""Explicit capabilities; firmware support grants no RF or physical qualification."""
from Application.Configuration_Control.catalog import by_id
from dataclasses import dataclass
BASE='PORTABLE_V2'
POWER='PORTABLE_V2_POWER1'
FULL='PORTABLE_V2_FULL72'
DEMO8='PORTABLE_V2_DEMO8'
PROFILES={BASE:('WirelessConfig_Portable_2',0x56495432),
          POWER:('WirelessConfig_Portable_Power_Candidate',0x56495433),
          FULL:('WirelessConfig_Portable_72_Candidate',0x56495434),
          DEMO8:('WirelessConfig_Portable_DEMO8',0x56495438)}

@dataclass(frozen=True)
class DemoConfig:
    sf:int
    bandwidth_khz:int
    coding_rate_denominator:int
    tx_power_dbm:int
    @property
    def config_id(self):return 1+2*(self.sf-7)+(self.tx_power_dbm==6)

DEMO_CATALOG=tuple(DemoConfig(sf,125,5,p) for sf in range(7,11) for p in (2,6))

def catalog_ids(profile=BASE):
    if profile not in PROFILES:raise ValueError('Unknown firmware profile')
    return tuple(range(1,9 if profile==DEMO8 else 73))

def config_by_id(ident,profile=BASE):
    if profile!=DEMO8:
        if profile not in PROFILES:raise ValueError('Unknown firmware profile')
        return by_id(ident)
    if type(ident) is not int or ident not in catalog_ids(profile):raise ValueError('DEMO8 ID must be an integer 1..8')
    return DEMO_CATALOG[ident-1]

def control_id(profile=BASE):return 6 if profile==DEMO8 else 25
def firmware_ids(profile=BASE):
    if profile not in PROFILES:raise ValueError('Unknown firmware profile')
    if profile==DEMO8:return catalog_ids(profile)
    return tuple(i for i in range(1,73) if profile==FULL or
                 by_id(i).sf<=10 and (profile==POWER or by_id(i).tx_power_dbm==10))
