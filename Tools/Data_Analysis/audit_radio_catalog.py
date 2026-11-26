"""Analytical Phase 0 catalog, not a controller or measured energy model."""
from pathlib import Path
import csv, math, json
ROOT=Path(__file__).resolve().parents[2]

def airtime_ms(sf,bw_khz,cr_denominator,payload_bytes,preamble=8,crc=True,implicit=False,de_override=None):
    symbol=(2**sf)/(bw_khz*1000)
    de=int(symbol>0.016) if de_override is None else de_override
    symbols=8+max(math.ceil((8*payload_bytes-4*sf+28+16*int(crc)-20*int(implicit))/(4*(sf-2*de)))*cr_denominator,0)
    return (preamble+4.25+symbols)*symbol*1000

def main():
    extra={9,18,33,42,69,66}
    records=[]
    n=0
    for sf in range(7,13):
      for bw in [125,250]:
       for cr in [5,7]:
        for power in [10,14,17]:
         n+=1
         nofix=f'PKT,1185,{sf},{bw},{cr},{power},0,NA,NA,0'
         fix=f'PKT,1185,{sf},{bw},{cr},{power},1,16.493990,80.501099,8'
         core=bw==125 and cr==5
         de_required=int(2**sf/(bw*1000)>.016)
         de_library=int(1000//((bw*1000)//(1<<sf))>16)
         records.append(dict(config_id=n,sf=sf,bandwidth_khz=bw,coding_rate=f'CR4_{cr}',tx_power_dbm=power,core_manual_baseline=int(core),provisional_rl_candidate=int(core or n in extra),payload_bytes_no_fix=len(nofix.encode()),payload_bytes_fix=len(fix.encode()),ldro_required=de_required,ldro_inferred_installed_library=de_library,ldro_mismatch=int(de_required!=de_library),toa_no_fix_ms=round(airtime_ms(sf,bw,cr,len(nofix)),3),toa_fix_ms=round(airtime_ms(sf,bw,cr,len(fix)),3),toa_fix_installed_ldro_ms=round(airtime_ms(sf,bw,cr,len(fix),de_override=de_library),3),minimum_cycle_fix_plus_control_ms=round(airtime_ms(sf,bw,cr,len(fix))+450,3),evidence='ANALYTICAL;ToA uses datasheet-required LDRO unless named installed;8-symbol reset preamble;explicit;CRC on;illustrative payload',estimated_energy_cost='NOT_YET_CALIBRATED'))
    with (ROOT/'Data/Derived/configuration_catalog.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
    assert len(records)==72 and len({tuple(r[k] for k in ['sf','bandwidth_khz','coding_rate','tx_power_dbm']) for r in records})==72
    assert sum(r['core_manual_baseline'] for r in records)==18
    assert sum(r['provisional_rl_candidate'] for r in records)==24
    assert abs(airtime_ms(7,125,5,20)-56.576)<1e-9
    assert abs(airtime_ms(12,125,5,20)-1318.912)<1e-9
    print(json.dumps(dict(core_ids=[r['config_id'] for r in records if r['core_manual_baseline']],candidate_ids=[r['config_id'] for r in records if r['provisional_rl_candidate']],examples=[r for r in records if r['config_id'] in [1,27,63,66,69]],checks='72 unique;18 core;24 candidate;2 equation regression vectors passed'),indent=2))

if __name__=='__main__':main()
