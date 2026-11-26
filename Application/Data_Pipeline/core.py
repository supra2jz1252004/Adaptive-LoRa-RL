"""Stable identifiers, immutable source snapshots, provenance and typed records."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, math
from . import PIPELINE_VERSION, SCHEMA_VERSION
from .schemas import TABLES, MISSED, PipelineError, validate

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)

def digest(value):
    return hashlib.sha256(value if isinstance(value,bytes) else canonical(value).encode()).hexdigest()

def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError('Duplicate JSON key: '+k)
        obj[k]=v
    return obj

def strict_json(raw):
    def finite(text):
        value=float(text)
        if not math.isfinite(value):raise ValueError('Nonfinite JSON number')
        return value
    return json.loads(raw,object_pairs_hook=unique,parse_float=finite,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite JSON: '+x)))

def utc(): return datetime.now(timezone.utc).isoformat()

def output_root(root,relative):
    """Reject redirected output directories, including links into immutable Raw."""
    root=Path(root).resolve();path=root/relative
    if relative not in {'Data/Clean','Data/Derived','Data/Recovery'} or path.resolve()!=path:
        raise PipelineError('Output directory is redirected or outside the approved storage areas')
    for parent in (path,path.parent):
        if parent.is_symlink() or (hasattr(parent,'is_junction') and parent.is_junction()):
            raise PipelineError('Linked output directory is prohibited')
    return path

class Sources:
    def __init__(self,root): self.root=Path(root).resolve(); self.items={}
    def read(self,relative,expected=None):
        path=(self.root/relative).resolve()
        if not path.is_relative_to(self.root) or path.is_symlink(): raise PipelineError('Source escapes project')
        rel=path.relative_to(self.root).as_posix()
        if rel not in self.items:
            data=path.read_bytes()
            self.items[rel]={'data':data,'sha256':digest(data),'bytes':len(data)}
        item=self.items[rel]
        if expected and expected!=item['sha256']: raise PipelineError('Source SHA-256 mismatch: '+rel)
        return item['data']
    def ref(self,relative,where='document',session='',run=None,packet=None):
        self.read(relative)
        return dict(source_file=relative,source_sha256=self.items[relative]['sha256'],source_ref=where,
                    session_id=session,run_id=run,packet_id=packet)
    def verify(self):
        for rel,item in self.items.items():
            if digest((self.root/rel).read_bytes())!=item['sha256']: raise PipelineError('Source changed during processing: '+rel)
    def manifest(self): return [{'source_file':r,**{k:v for k,v in i.items() if k!='data'}} for r,i in sorted(self.items.items())]

def radio_values(config):
    if config is None: return dict.fromkeys(('config_id','sf','bandwidth_khz','coding_rate_denominator','tx_power_dbm','config_hash'))
    return dict(config_id=config.config_id,sf=config.sf,bandwidth_khz=config.bandwidth_khz,
                coding_rate_denominator=config.coding_rate_denominator,tx_power_dbm=config.tx_power_dbm,
                config_hash=digest(config.as_tuple()))

def merged_refs(refs):
    result=[]; seen=set()
    for r in refs:
        key=canonical(r)
        if key not in seen: seen.add(key); result.append(r)
    return result

class Context:
    def __init__(self,root,policy):
        self.sources=Sources(root); self.policy=policy; self.policy_hash=digest(policy); self.generated=utc()
        self.tables={k:[] for k in TABLES}; self.discrepancies=[]; self.recoveries=[]
    def record(self,table,ref,domain,*,config=None,refs=None,key=None,**values):
        row={k:None for k in TABLES[table]}
        row.update(schema_name=table,schema_version=SCHEMA_VERSION,pipeline_version=PIPELINE_VERSION,
                   record_id=table+'_'+digest([table,ref,key,self.policy_hash])[:24],generated_utc=self.generated,
                   source_file=ref['source_file'],source_sha256=ref['source_sha256'],source_ref=ref['source_ref'],
                   source_session_id=ref['session_id'],source_run_id=ref['run_id'],config_hash=None,
                   pipeline_config_hash=self.policy_hash,evidence_domain=domain,lineage=merged_refs([ref]+(refs or [])))
        if 'config_id' in row: row.update(radio_values(config))
        elif config is not None: row['config_hash']=digest(config.as_tuple())
        row.update(values); validate(table,row); self.tables[table].append(row); return row
    def evidence(self,ref,domain,segment,kind,*,config=None,packet=None,reason='',quarantine=False,refs=None,**kw):
        values=dict(
            segment_id=segment,packet_id=packet,evidence_type=kind,is_attempt=kind in MISSED|{'DIRECT_RECEIVED'},
            legacy_received=None,timestamp=None,floor='',place='',gps_fix=None,latitude=None,longitude=None,
            satellites=None,rssi_dbm=None,snr_db=None,gps_quality='NOT_AVAILABLE',quarantined=quarantine,
            window_admissible=kind in MISSED|{'DIRECT_RECEIVED'} and not quarantine,reason=reason,original_row=None)
        values.update(kw)
        return self.record('attempt_evidence',ref,domain,config=config,refs=refs,key=[segment,kind,packet,reason],**values)
    def boundary(self,ref,domain,before,after,reason,*,unknown=False,confirmed=False):
        result=self.record('boundary',ref,domain,key=[before,after,reason],segment_before=before,segment_after=after,
                          reason=reason,physical_boot_confirmed=confirmed,unknown_cardinality=unknown)
        if ref['run_id']:
            self.evidence(ref,domain,after or before,'DISCONTINUITY',reason=reason)
            if unknown: self.evidence(ref,domain,after or before,'UNKNOWN_CENSORED',reason=reason)
        return result

def finalize_run(ctx,ref,domain,flags,*,quarantine=None,mixed=False,status=None,day=None,route=None):
    rows=[r for r in ctx.tables['attempt_evidence'] if r['source_session_id']==ref['session_id'] and r['source_run_id']==ref['run_id']]
    attempts=[r for r in rows if r['is_attempt']]
    segments=list(dict.fromkeys(r['segment_id'] for r in rows))
    ctx.record('run',ref,domain,refs=[v for r in rows for v in r['lineage']],segment_ids=segments,attempts=len(attempts),
               received=sum(r['evidence_type']=='DIRECT_RECEIVED' for r in attempts),
               inferred_lost=sum(r['evidence_type'] in MISSED for r in attempts),
               unknown_interval_count=sum(r['evidence_type']=='UNKNOWN_CENSORED' for r in rows),denominator_complete=False,
               floor_labels=list(dict.fromkeys(r['floor'] for r in attempts)),flags=sorted(set(flags)))
    status=status or ('QUARANTINE_PILOT' if quarantine else 'MIXED_LOCATION' if mixed else 'ACCEPT_EXPLORATORY')
    ctx.record('run_quality',ref,domain,refs=[quarantine] if quarantine else [],status=status,reasons=sorted(set(flags)),
               quarantine_source=quarantine,usable_for_learning=False,usable_for_evaluation=False)
    ctx.record('split_metadata',ref,domain,group_run=ref['session_id']+'/'+ref['run_id'],group_session=ref['session_id'],
               group_day=day,group_route=route,assignment='UNASSIGNED')
