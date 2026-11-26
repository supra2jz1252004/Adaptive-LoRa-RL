"""Keep every original CSV string; augment rather than rewrite historical evidence."""
import csv, io
from collections import OrderedDict
from Application.Configuration_Control.catalog import RadioConfig
from .core import digest, finalize_run
from .schemas import PipelineError

def ingest(ctx):
    p=ctx.policy; source=p['historical_file']; raw=ctx.sources.read(source,p['historical_sha256'])
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
    entries=[]
    for row in reader:
        if None in row or any(v is None for v in row.values()): raise PipelineError('Invalid historical CSV shape')
        entries.append((reader.line_num,row))
    if len(entries)!=p['historical_rows'] or len({r['run_id'] for _,r in entries})!=p['historical_runs'] or sum(r['received']=='1' for _,r in entries)!=p['historical_received']:
        raise PipelineError('Historical inventory mismatch')
    sid='historical_file_'+digest(raw)[:16]; domain='HISTORICAL'
    sref=ctx.sources.ref(source,session=sid)
    ctx.record('session',sref,domain,session_kind='HISTORICAL_FILE_CONTAINER',started_utc=None,
               completion_status='HISTORICAL_UNKNOWN',recovery_required=False,issues=['Physical sessions and timezone are not recorded.'])
    ctx.boundary(sref,domain,None,None,'HISTORICAL_FILE_START')
    qfile=p['quarantine_file']; qreader=csv.DictReader(io.StringIO(ctx.sources.read(qfile).decode('utf-8-sig')))
    qrefs={}
    for r in qreader:
        if r['run_id'] in p['quarantine_run_ids']:
            if r['quality_status']!='QUARANTINE' or 'very_small_pilot' not in r['issues']:raise PipelineError('Prior quarantine decision differs')
            # Decisions are inherited by explicit run ID, never recomputed from PDR.
            qrefs[r['run_id']]=ctx.sources.ref(qfile,'csv:'+str(qreader.line_num),sid,r['run_id'])
    if set(qrefs)!=set(p['quarantine_run_ids']): raise PipelineError('Missing prior quarantine provenance')
    groups=OrderedDict()
    for line,row in entries: groups.setdefault(row['run_id'],[]).append((line,row))
    for run,items in groups.items():
        q=qrefs.get(run); firstref=ctx.sources.ref(source,'csv:'+str(items[0][0]),sid,run,int(items[0][1]['packet_id']))
        segment=run+'_segment_1'; counter=1; oldkey=None; prev_pid=None; received_before=None; flags=['INCOMPLETE_PHYSICAL_DENOMINATOR','HISTORICAL_EXPLORATORY']
        if q: flags.append('INHERITED_TINY_PILOT_PROTOCOL_INADEQUACY')
        mixed=len({(r['floor'],r['place']) for _,r in items})>1
        if mixed: flags.append('RECORDED_LOCATION_CHANGE_PHYSICAL_TIME_UNKNOWN')
        ctx.boundary(firstref,domain,None,segment,'RUN_START_LEADING_COVERAGE_UNKNOWN',unknown=True)
        for index,(line,r) in enumerate(items):
            pid=int(r['packet_id']); cfg=RadioConfig(int(r['sf']),int(r['bandwidth_khz']),int(r['coding_rate'].split('_')[-1]),int(r['tx_power_dbm']))
            ref=ctx.sources.ref(source,'csv:'+str(line),sid,run,pid); key=(r['floor'],r['place'],cfg.as_tuple())
            reason=None
            if oldkey is not None and key!=oldkey: reason='RECORDED_LOCATION_OR_CONFIGURATION_CHANGE'
            if prev_pid is not None and pid!=prev_pid+1: reason='HISTORICAL_SEQUENCE_DISCONTINUITY'
            if reason:
                counter+=1; new=run+'_segment_'+str(counter);ctx.boundary(ref,domain,segment,new,reason,unknown=True);segment=new;received_before=None
            if r['received'] not in {'0','1'}: raise PipelineError('Invalid legacy received designation')
            if r['received']=='1': kind='DIRECT_RECEIVED'; refs=[]
            else:
                following=next(((ln,v) for ln,v in items[index+1:] if v['received']=='1'),None)
                if received_before and following and (following[1]['floor'],following[1]['place'])==(r['floor'],r['place']):
                    kind='SEQUENCE_GAP_INFERRED'; refs=[received_before,ctx.sources.ref(source,'csv:'+str(following[0]),sid,run,int(following[1]['packet_id']))]
                else: kind='LEGACY_INFERRED_UNVERIFIED';refs=[]
            def optional(name,fn=float): return None if r[name] in {'','NA'} else fn(r[name])
            gps=optional('gps_fix',int);sats=optional('satellites',int)
            quality='GPS_REVIEW_REQUIRED' if gps==1 and sats==0 else 'UNVERIFIED_FIX' if gps==1 else 'NO_FIX' if gps==0 else 'NOT_AVAILABLE'
            if quality=='GPS_REVIEW_REQUIRED': flags.append(quality)
            # Explicit construction avoids type coercion of the retained original_row.
            ctx.evidence(ref,domain,segment,kind,config=cfg,packet=pid,refs=refs,quarantine=bool(q),
                reason='Original historical designation; loss is inferred, never a decoded negative measurement.',
                     legacy_received=int(r['received']),timestamp=r['timestamp'] or None,floor=r['floor'],place=r['place'],
                     gps_fix=gps,latitude=optional('latitude'),longitude=optional('longitude'),satellites=sats,
                     rssi_dbm=optional('rssi_dbm'),snr_db=optional('snr_db'),gps_quality=quality,original_row=dict(r))
            if kind=='DIRECT_RECEIVED':received_before=ref
            oldkey=key;prev_pid=pid
        ctx.boundary(ref,domain,segment,None,'RUN_END_UNKNOWN_CENSORED_TAIL',unknown=True)
        finalize_run(ctx,firstref,domain,flags,quarantine=q,mixed=mixed,day=run[4:8]+'-'+run[8:10]+'-'+run[10:12])
    ctx.boundary(sref,domain,None,None,'HISTORICAL_FILE_END')
