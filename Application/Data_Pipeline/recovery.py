"""Conservative journal inspection and idempotent, non-destructive recovery."""
from pathlib import Path
import math, uuid
from . import PIPELINE_VERSION, SCHEMA_VERSION
from .core import canonical, digest, strict_json, utc, output_root
from .schemas import PipelineError

def envelope(obj,session_id=None,domain=None):
    required={'schema_version','session_id','run_id','epoch_id','observed_utc','observed_monotonic','evidence','kind','payload'}
    if not isinstance(obj,dict) or set(obj)!=required or type(obj['schema_version']) is not int or obj['schema_version']!=1: return False
    if any(not isinstance(obj[k],str) or not obj[k] for k in ('session_id','epoch_id','observed_utc','kind')): return False
    if obj['run_id'] is not None and not isinstance(obj['run_id'],str): return False
    at=obj['observed_monotonic']
    return (type(at) in (int,float) and math.isfinite(at) and at>=0 and isinstance(obj['payload'],dict)
            and obj['evidence'] in {'SIMULATED','LIVE_EXPLORATORY'}
            and (session_id is None or obj['session_id']==session_id) and (domain is None or obj['evidence']==domain))

def inspect(ctx,session_dir,session_id,domain):
    rel=session_dir+'/events.jsonl'; raw=ctx.sources.read(rel); records=[]; issues=[]; offset=0
    for line,part in enumerate(raw.splitlines(keepends=True),1):
        problem=None; obj=None
        if not part.endswith(b'\n'): problem='UNCOMMITTED_OR_TRUNCATED_FINAL_LINE'
        else:
            try:
                obj=strict_json(part.decode('utf-8'))
                if not envelope(obj,session_id,domain): problem='INVALID_EVENT_ENVELOPE'
            except (ValueError,UnicodeError): problem='INVALID_JSONL_RECORD'
        if problem: issues.append(dict(line=line,byte_offset=offset,byte_length=len(part),reason=problem))
        else: records.append(dict(line=line,byte_offset=offset,byte_length=len(part),event=obj,raw=part))
        offset+=len(part)
    completion_rel=session_dir+'/completion.json'; completion='MISSING'; completion_obj=None
    if (ctx.sources.root/completion_rel).exists():
        try:
            completion_obj=strict_json(ctx.sources.read(completion_rel).decode('utf-8'))
            if not isinstance(completion_obj,dict) or completion_obj.get('status') not in {'completed','failed','interrupted'} or not isinstance(completion_obj.get('ended_utc'),str): raise ValueError('Invalid completion')
            completion=completion_obj['status'].upper()
        except (ValueError,UnicodeError): completion='INVALID'
    if completion!='COMPLETED': issues.append(dict(line=None,reason='COMPLETION_'+completion))
    return dict(source_file=rel,records=records,issues=issues,completion_status=completion,completion=completion_obj,
                session_id=session_id,domain=domain,session_dir=session_dir)

def recover(ctx,inspection):
    """Copy original bytes and valid committed records; never change source evidence."""
    prefix=inspection['session_dir']+'/'
    sources=[x for x in ctx.sources.manifest() if x['source_file'].startswith(prefix)]
    key=digest([PIPELINE_VERSION,sources])[:24]
    parent=output_root(ctx.sources.root,'Data/Recovery'); destination=parent/('phase2_'+key)
    if destination.resolve()!=destination:raise PipelineError('Linked recovery destination is prohibited')
    if destination.exists():
        try:
            manifest=strict_json((destination/'recovery_manifest.json').read_text(encoding='utf-8'))
            if manifest['sources']!=sources: raise ValueError('Source inventory mismatch')
            for item in manifest['artifacts']:
                if digest((destination/item['path']).read_bytes())!=item['sha256']: raise ValueError('Recovery hash mismatch')
        except (OSError,ValueError,KeyError) as exc: raise PipelineError('Existing recovery is incomplete or altered: '+str(destination)) from exc
        return manifest
    parent.mkdir(parents=True,exist_ok=True)
    stage=parent/('.partial_'+key+'_'+uuid.uuid4().hex)
    stage.mkdir()
    try:
        (stage/'original').mkdir()
        for item in sources:
            (stage/'original'/Path(item['source_file']).name).write_bytes(ctx.sources.items[item['source_file']]['data'])
        (stage/'recovered_events.jsonl').write_bytes(b''.join(r['raw'] for r in inspection['records']))
        mapping=[{k:v for k,v in r.items() if k not in {'raw','event'}} for r in inspection['records']]
        (stage/'source_line_map.json').write_text(canonical(mapping)+'\n',encoding='utf-8')
        artifacts=[dict(path=p.relative_to(stage).as_posix(),sha256=digest(p.read_bytes())) for p in sorted(stage.rglob('*')) if p.is_file()]
        manifest=dict(schema_name='recovery_manifest',schema_version=SCHEMA_VERSION,pipeline_version=PIPELINE_VERSION,
                      generated_utc=utc(),pipeline_config_hash=ctx.policy_hash,source_session_id=inspection['session_id'],
                      sources=sources,issues=inspection['issues'],recovered_records=len(mapping),artifacts=artifacts,
                      interpretation='Only complete, valid, newline-committed envelopes recovered. No missing attempts reconstructed.',
                      source_run_ids=sorted({r['event']['run_id'] for r in inspection['records'] if r['event']['run_id']}))
        (stage/'recovery_manifest.json').write_text(canonical(manifest)+'\n',encoding='utf-8')
        ctx.sources.verify()
        stage.rename(destination)
        return manifest
    except OSError as exc:
        raise PipelineError(f'Recovery storage failure; original untouched; unpublished stage retained: {stage}: {exc}') from exc
