"""Immutable offline PHY/cost publication; never invokes the Phase 2 pipeline."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import uuid

from Application.Configuration_Control.catalog import CATALOG, by_id, PROVISIONAL_CORE_IDS, PROVISIONAL_CONTRAST_IDS
from . import MODEL_VERSION
from .airtime import Phy, calculate, required_ldro, legacy_ldro, scheduling
from .payloads import data_examples
from .cost import transmit_energy, nominal_current, current_scenarios, energy_per_delivery, control_exchange
from .registers import expected

BALANCED_CONTRAST_IDS = (6, 9, 30, 33, 54, 57)
POLICY = dict(schema_version='phase3-tables-1', model_version=MODEL_VERSION, frequency_hz=433000000,
              preamble_symbols=8, implicit_header=False, crc=True, ldro_policy='EXACT_TSYM_GREATER_THAN_16MS',
              crystal_hz_assumed=32000000, nominal_send_interval_s=2, control_listen_s=.450,
              current_sensitivity_ma=[60,90,120], supply_v=3.3, electrical_scope='RADIO_TX_ONLY',
              delivery_probability_scenarios=[.5,.9,1], physical_validation=False,
              historical_use='EXPLORATORY_CONTEXT_ONLY', action_selection='PROPOSAL_ONLY')

def sha(raw): return hashlib.sha256(raw).hexdigest()
def encoded(value): return (json.dumps(value, sort_keys=True, indent=2)+'\n').encode('utf-8')
def csv_bytes(rows):
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows);return stream.getvalue().encode('utf-8')

def inputs(root):
    fixed=['Application/Configuration_Control/catalog.py','Data/Derived/configuration_catalog.csv',
           'Data/Raw/indoor_dataset.csv','Documentation/Phase2_Delivery_Record.json',
           'Firmware/Transmitter/Transmitter_WirelessConfig/Transmitter_WirelessConfig.ino',
           'Firmware/Receiver/Receiver_WirelessConfig/Receiver_WirelessConfig.ino',
           'Research_References/Semtech_Documentation/sx1276_77_78_79.pdf']
    paths={root/p for p in fixed}
    for folder in ['Application/PHY','Firmware/Phase3_Validation','Firmware/Stable_Backup/Installed_Libraries/LoRa','Research_References/Phase3']:
        paths.update(p for p in (root/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc')
    return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in sorted(paths)}

def artifacts(root):
    airtime=[];energy=[];ldro=[];actions=[];controls=[];summaries=[];references=[];proposals=[]
    # Literal raw strings remain in Raw; this grouping is exploratory context, never a new denominator.
    history={}
    with (root/'Data/Raw/indoor_dataset.csv').open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            key=(int(row['sf']),int(row['bandwidth_khz']),int(row['coding_rate'].split('_')[1]),int(row['tx_power_dbm']))
            item=history.setdefault(key,dict(rows=0,received=0,runs=set()))
            item['rows']+=1;item['received']+=int(row['received']);item['runs'].add(row['run_id'])
    for c in CATALOG:
        common=dict(config_id=c.config_id,sf=c.sf,bandwidth_hz=c.bandwidth_khz*1000,
                    coding_rate_denominator=c.coding_rate_denominator,tx_power_dbm=c.tx_power_dbm,
                    carrier_hz=433000000,preamble_symbols=8,implicit_header=False,crc=True)
        required=required_ldro(c.sf,c.bandwidth_khz*1000);legacy=legacy_ldro(c.sf,c.bandwidth_khz*1000)
        ldro.append(dict(**common,symbol_ms=1000*(1<<c.sf)/(c.bandwidth_khz*1000),required_ldro=required,
                         original_source_ldro=legacy,candidate_source_ldro=required,source_defect=required!=legacy,
                         original_reg26=hex(expected(c,corrected=False)['26']),candidate_reg26=hex(expected(c)['26']),
                         physical_readback='NOT_PERFORMED'))
        profiles=data_examples(c)|{'diagnostic_fixed32':b'P'*32,'diagnostic_fixed64':b'P'*64}
        for profile,raw in profiles.items():
            for mode in ('REQUIRED_LDRO','ORIGINAL_SOURCE_LDRO'):
                result=calculate(Phy.catalog(c,ldro=required if mode=='REQUIRED_LDRO' else legacy),len(raw))
                airtime.append(dict(**common,payload_profile=profile,payload_ascii=raw.decode(),payload_bytes=len(raw),
                                    calculation_mode=mode,**result.as_dict(),**scheduling(result.total_s)))
            result=calculate(Phy.catalog(c),len(raw));assumption=nominal_current(c)
            e=transmit_energy(result.total_s,assumption)
            for s in current_scenarios():
                j=transmit_energy(result.total_s,s)
                energy.append(dict(**common,payload_profile=profile,payload_bytes=len(raw),ldro=result.ldro,
                                   theoretical_airtime_ms=float(result.total_s*1000),voltage_v=s.voltage_v,current_a=s.current_a,
                                   energy_scope=s.scope,classification=s.classification,assumption=s.source,energy_j=j,
                                   energy_per_delivery_p050_j=energy_per_delivery(j,.5),energy_per_delivery_p090_j=energy_per_delivery(j,.9),
                                   energy_per_delivery_p100_j=j,probabilities='HYPOTHETICAL; NOT HISTORICAL FIT',
                                   datasheet_17dbm_energy_j=e,datasheet_source='' if assumption is None else assumption.source,
                                   measured_energy_j=None,model_version=MODEL_VERSION))
        t32=calculate(Phy.catalog(c),32);t64=calculate(Phy.catalog(c),64)
        h=history.get((c.sf,c.bandwidth_khz,c.coding_rate_denominator,c.tx_power_dbm))
        actions.append(dict(**common,ldro=t32.ldro,airtime32_ms=float(t32.total_s*1000),airtime64_ms=float(t64.total_s*1000),
                            nominal32_epoch_s=scheduling(t32.total_s)['nominal_epoch_period_s'],
                            same_current_90ma_32byte_energy_j=transmit_energy(t32.total_s,current_scenarios()[1]),
                            historical_rows=0 if h is None else h['rows'],historical_runs=0 if h is None else len(h['runs']),
                            historical_recorded_pdr=None if h is None else h['received']/h['rows'],
                            historical_admission='EXPLORATORY_ONLY_INFERRED_DENOMINATOR',
                            current_provisional_member=c.config_id in PROVISIONAL_CORE_IDS+PROVISIONAL_CONTRAST_IDS,
                            balanced_proposal_member=c.config_id in PROVISIONAL_CORE_IDS+BALANCED_CONTRAST_IDS,
                            reliability_rank='UNKNOWN',selection='NOT_FINAL'))
    for a in actions:
        # Strictly lower RF airtime at fixed bytes + identical hypothetical current, no link constraint.
        cheaper=[b['config_id'] for b in actions if b['airtime32_ms']<a['airtime32_ms'] and b['airtime64_ms']<=a['airtime64_ms']]
        a['lower_airtime_alternatives_same_current_only']=json.dumps(cheaper)
        a['dominance_scope']='COST_ONLY_FIXED_BYTES_EQUAL_ASSUMED_CURRENT; RELIABILITY_UNTESTED'
    for label,contrast in [('EXISTING_PROVISIONAL',PROVISIONAL_CONTRAST_IDS),('BALANCED_MATCHED_PAIRS_PROPOSAL',BALANCED_CONTRAST_IDS)]:
        for id_ in PROVISIONAL_CORE_IDS+contrast:
            c=by_id(id_);proposals.append(dict(proposal=label,config_id=id_,sf=c.sf,bw_khz=c.bandwidth_khz,cr=c.coding_rate_denominator,
                                              power_dbm=c.tx_power_dbm,role='CORE' if id_ in PROVISIONAL_CORE_IDS else 'CONTRAST',status='PROVISIONAL_NOT_ADOPTED'))
    for target,id_ in [(by_id(1),1),(by_id(72),2**32-1)]:
        rows,total=control_exchange(target,id_)
        for r in rows:
            r.update(transaction_id=id_,target_config_id=target.config_id,phy='433MHz/SF9/BW125/CR4_5/P17/CRC1/IH0/DE0/PRE8',
                     radio_tx_energy_j_3v3_90ma_estimate=r['all_copy_airtime_ms']/1000*3.3*.09,
                     energy_classification='DATASHEET_TYPICAL_ESTIMATE_RADIO_TX_ONLY')
        controls+=rows;summaries.append(dict(transaction_id=id_,target_config_id=target.config_id,**total))
    for sf,bw,cr,n in [(7,125000,5,20),(12,125000,5,20),(12,125000,5,44),(12,125000,7,44)]:
        references.append(dict(sf=sf,bw_hz=bw,cr_denominator=cr,payload_bytes=n,**calculate(Phy(sf,bw,cr),n).as_dict(),
                               reference='Semtech Rev4 p31 worked arithmetic + pinned vendor C oracle; not a measurement'))
    out={name+'.csv':csv_bytes(rows) for name,rows in [('airtime',airtime),('energy_scenarios',energy),('ldro_audit',ldro),
                                                        ('action_comparison',actions),('provisional_sets',proposals),('control_packets',controls),('reference_cases',references)]}
    out['control_summary.json']=encoded(summaries);out['assumptions.json']=encoded(POLICY)
    out['summary.json']=encoded(dict(model_version=MODEL_VERSION,airtime_rows=len(airtime),energy_rows=len(energy),catalog_count=len(CATALOG),
                                     source_ldro_defect_ids=[r['config_id'] for r in ldro if r['source_defect']],
                                     physical_validation=False,measured_energy_available=False,action_set_finalized=False,
                                     historical_rows=sum(v['rows'] for v in history.values()),historical_received=sum(v['received'] for v in history.values()),
                                     historical_runs=sum(len(v['runs']) for v in history.values()),source_revision='Semtech Rev4 March2015 + LoRaMac-node v4.7.0 pinned commit',
                                     raw_historical_rows_reclassified=False))
    return out

def run(root):
    root=Path(root).resolve();source=inputs(root)
    runtime_root=Path(__file__).resolve().parents[2]
    for rel,digest in source.items():
        if rel.startswith(('Application/PHY/','Application/Configuration_Control/')) and sha((runtime_root/rel).read_bytes())!=digest:
            raise ValueError('Selected project code differs from executing model: '+rel)
    out=artifacts(root)
    key=sha(encoded(dict(policy=POLICY,inputs=source)))[:24]
    manifest=dict(schema_version='phase3-manifest-1',model_version=MODEL_VERSION,build_id=key,inputs=source,
                  artifact_sha256={p:sha(v) for p,v in sorted(out.items())},hardware_io_performed=False,
                  publication='Deterministic source-addressed offline output; no changes to Phase 2 publication')
    out['manifest.json']=encoded(manifest)
    parent=root/'Results/Phase3';dest=parent/key
    if parent.resolve()!=parent or dest.resolve()!=dest:raise ValueError('Redirected output path refused')
    parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        actual={p.relative_to(dest).as_posix():p.read_bytes() for p in dest.rglob('*') if p.is_file()}
        if actual!=out:raise ValueError('Existing Phase 3 publication differs; preserved without overwrite: '+str(dest))
        return dest,manifest,True
    # Inherit the project directory ACL. Python 3.13 TemporaryDirectory creates a
    # private Windows ACL that would survive rename and block the normal user.
    # Failed stages are retained for inspection and never mistaken for commits.
    stage=parent/('.staging-'+uuid.uuid4().hex);stage.mkdir()
    for rel,raw in out.items():(stage/rel).write_bytes(raw)
    if inputs(root)!=source:raise ValueError('Inputs changed during publication; inspect uncommitted stage: '+str(stage))
    os.rename(stage,dest)
    return dest,manifest,False

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);args=parser.parse_args()
    try:
        dest,manifest,reused=run(args.root)
    except (OSError,ValueError) as exc:parser.exit(1,'PHY audit failed: '+str(exc)+'\n')
    print(json.dumps(dict(output=str(dest),build_id=manifest['build_id'],reused=reused,physical_validation=False),indent=2))
if __name__=='__main__':main()
