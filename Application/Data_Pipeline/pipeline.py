"""CLI and immutable publication. Inputs are offline files only."""
import argparse, csv, io, json, os, sys, uuid
from pathlib import Path
from . import PIPELINE_VERSION, SCHEMA_VERSION
from .core import Context, canonical, digest, strict_json, output_root
from .schemas import TABLES, PipelineError, validate
from . import historical, sessions, windows

def csv_bytes(table,rows):
    out=io.StringIO(newline=''); writer=csv.DictWriter(out,fieldnames=TABLES[table]);writer.writeheader()
    for row in rows:
        validate(table,row)
        writer.writerow({k:canonical(v) if isinstance(v,(dict,list,bool)) else '' if v is None else v for k,v in row.items()})
    return out.getvalue().encode('utf-8')

def verify_lineage(ctx):
    seen=set()
    for name,rows in ctx.tables.items():
        for row in rows:
            validate(name,row)
            if row['record_id'] in seen: raise PipelineError('Duplicate derived record ID: '+row['record_id'])
            seen.add(row['record_id'])
            for ref in row['lineage']:
                item=ctx.sources.items.get(ref['source_file'])
                if item is None or item['sha256']!=ref['source_sha256']: raise PipelineError('Unresolvable source lineage')
                if ':' in ref['source_ref']:
                    kind,line=ref['source_ref'].split(':'); line=int(line)
                    if kind not in {'csv','jsonl'} or not 1<=line<=len(item['data'].splitlines()):raise PipelineError('Unresolvable source line')
    attempts={r['record_id']:r for r in ctx.tables['attempt_evidence'] if r['is_attempt']}
    for w in ctx.tables['decision_window']:
        for identifier in w['attempt_ids']:
            a=attempts.get(identifier)
            if a is None or not a['window_admissible'] or (a['source_session_id'],a['source_run_id'],a['segment_id'],a['config_hash'])!=(w['source_session_id'],w['source_run_id'],w['segment_id'],w['config_hash']):raise PipelineError('Window crosses evidence boundary')
            if not all(ref in w['lineage'] for ref in a['lineage']):raise PipelineError('Window lost source lineage')
    for size in ctx.policy['window_sizes']:
        ids=[a for w in ctx.tables['decision_window'] if w['target_attempts']==size for a in w['attempt_ids']]
        if len(ids)!=len(set(ids)) or set(ids)!={k for k,v in attempts.items() if v['window_admissible']}:raise PipelineError('Window coverage does not conserve admitted attempts')
    return dict(records_verified=len(seen),window_sizes=ctx.policy['window_sizes'],source_files_verified=len(ctx.sources.items),status='PASS')

def source_code_inventory(root):
    return [{'source_file':p.relative_to(root).as_posix(),'sha256':digest(p.read_bytes())}
            for p in sorted((root/'Application').rglob('*.py'))]

def publish(ctx,summary,verification):
    root=ctx.sources.root; code=source_code_inventory(root)
    for relative in ('Data/Clean','Data/Derived','Data/Recovery'):output_root(root,relative)
    key=digest([PIPELINE_VERSION,ctx.policy_hash,ctx.sources.manifest(),code])[:24]
    clean_rel='Data/Clean/phase2_'+key; derived_rel='Data/Derived/phase2_'+key
    clean=root/clean_rel; derived=root/derived_rel
    for path in (clean,derived,root/'Data/Recovery'):
        if path.resolve()!=path or path.is_symlink(): raise PipelineError('Output path is redirected')
    if derived.exists():
        try:
            manifest=strict_json((derived/'data_pipeline_manifest.json').read_text(encoding='utf-8'))
            if manifest['build_id']!=key or manifest['sources']!=ctx.sources.manifest() or manifest['pipeline_config_hash']!=ctx.policy_hash: raise ValueError('Manifest inputs differ')
            for item in manifest['artifacts']:
                if digest((root/item['path']).read_bytes())!=item['sha256']:raise ValueError('Published artifact hash mismatch: '+item['path'])
            ctx.sources.verify()
            return manifest,True
        except (OSError,KeyError,ValueError) as exc: raise PipelineError('Published build is incomplete/altered; no overwrite: '+str(derived)) from exc
    # A two-directory publish uses the Derived manifest as commit marker. A verified
    # orphan Clean directory can be adopted after a crash; never overwritten.
    generation=ctx.generated
    if clean.exists():
        try:
            receipt=strict_json((clean/'publication.json').read_text(encoding='utf-8'))
            if receipt['build_id']!=key or digest((clean/'clean_attempts.csv').read_bytes())!=receipt['sha256']:raise ValueError('Orphan checksum mismatch')
            generation=receipt['generated_utc']
        except (OSError,KeyError,ValueError) as exc:raise PipelineError('Unverified orphan Clean output; retained without overwrite') from exc
    for rows in ctx.tables.values():
        for row in rows:row['generated_utc']=generation
    metadata=dict(schema_version=SCHEMA_VERSION,pipeline_version=PIPELINE_VERSION,generated_utc=generation,
                  pipeline_config_hash=ctx.policy_hash,sources=ctx.sources.manifest(),
                  source_run_ids=sorted({r['source_run_id'] for r in ctx.tables['run']}),
                  source_session_ids=sorted({r['source_session_id'] for r in ctx.tables['session']}))
    artifacts={}
    clean_rows=[r for r in ctx.tables['attempt_evidence'] if r['is_attempt']]
    artifacts[clean_rel+'/clean_attempts.csv']=('attempt_evidence',len(clean_rows),csv_bytes('attempt_evidence',clean_rows))
    names={'attempt_evidence':'evidence_records','run_quality':'run_quality_v2','transport_event':'transport_events','session':'sessions','run':'runs','boundary':'boundaries','split_metadata':'split_metadata'}
    for table,name in names.items():artifacts[derived_rel+'/'+name+'.csv']=(table,len(ctx.tables[table]),csv_bytes(table,ctx.tables[table]))
    for size in ctx.policy['window_sizes']:
        rows=[r for r in ctx.tables['decision_window'] if r['target_attempts']==size]
        artifacts[f'{derived_rel}/decision_windows_{size}.csv']=('decision_window',len(rows),csv_bytes('decision_window',rows))
    for name,value in [('data_quality_summary',summary),('traceability_verification',verification)]:
        artifacts[derived_rel+'/'+name+'.json']=(name,None,(canonical(metadata|{'schema_name':name,'result':value})+'\n').encode())
    clean_data=artifacts[clean_rel+'/clean_attempts.csv'][2]
    receipt=dict(metadata,build_id=key,schema_name='clean_publication',sha256=digest(clean_data))
    artifacts[clean_rel+'/publication.json']=('clean_publication',None,(canonical(receipt)+'\n').encode())
    staging=root/'Data/Derived'/('.partial_'+key+'_'+uuid.uuid4().hex)
    staging.mkdir(parents=True);(staging/'clean').mkdir();(staging/'derived').mkdir()
    try:
        for path,(_,_,data) in artifacts.items():
            area='clean' if path.startswith(clean_rel) else 'derived'
            (staging/area/Path(path).name).write_bytes(data)
        semantic=digest({name:[{k:v for k,v in r.items() if k!='generated_utc'} for r in rows] for name,rows in ctx.tables.items()})
        manifest=dict(metadata,schema_name='data_pipeline_manifest',build_id=key,semantic_sha256=semantic,pipeline_code=code,
            clean_directory=clean_rel,derived_directory=derived_rel,hardware_io_performed=False,phase='PHASE_2_ONLY_STOP_FOR_REVIEW',
            artifacts=[dict(path=path,schema_name=table,row_count=count,sha256=digest(data)) for path,(table,count,data) in sorted(artifacts.items())],
            recovery_manifests=[{k:v for k,v in r.items() if k!='artifacts'} for r in ctx.recoveries])
        (staging/'derived/data_pipeline_manifest.json').write_text(canonical(manifest)+'\n',encoding='utf-8')
        ctx.sources.verify()
        clean.parent.mkdir(parents=True,exist_ok=True)
        if clean.exists():
            if (clean/'clean_attempts.csv').read_bytes()!=clean_data:raise PipelineError('Orphan Clean semantic mismatch')
        else:(staging/'clean').rename(clean)
        (staging/'derived').rename(derived)
        # Keep empty staging directories if an interrupted/orphan adoption left one;
        # remove only empty directories created by this invocation.
        if (staging/'clean').exists():
            # Verified duplicate staging artifacts are retained as an unpublished audit copy.
            pass
        else:staging.rmdir()
        return manifest,False
    except OSError as exc:raise PipelineError(f'Publication storage failure; sources untouched; unpublished stage retained: {staging}: {exc}') from exc

def run(root,*,include_historical=True,session_dirs=None):
    root=Path(root).resolve()
    policy_file='Configuration/data_pipeline_v2.json';policy=strict_json((root/policy_file).read_text(encoding='utf-8'))
    if (policy['schema_version']!='2.0' or policy['window_sizes']!=[5,10,20] or policy['learning_enabled'] is not False
            or policy['formal_evaluation_enabled'] is not False):raise PipelineError('Unsupported Phase 2 policy')
    ctx=Context(root,policy);ctx.sources.read(policy_file)
    if include_historical:historical.ingest(ctx)
    directories=sorted(p.parent.relative_to(root).as_posix() for p in (root/'Data/Sessions').glob('*/session.json')) if session_dirs is None else session_dirs
    for directory in directories:sessions.ingest_session(ctx,directory)
    windows.build(ctx);verification=verify_lineage(ctx);summary=windows.summarize(ctx)
    ctx.sources.verify();manifest,reused=publish(ctx,summary,verification)
    return ctx,manifest,summary,reused

def main():
    parser=argparse.ArgumentParser(description='Offline Phase 2 data pipeline; never opens serial hardware.')
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);args=parser.parse_args()
    try:
        _,manifest,summary,reused=run(args.root)
        print(json.dumps(dict(build_id=manifest['build_id'],reused=reused,clean_directory=manifest['clean_directory'],
                              derived_directory=manifest['derived_directory'],summary=summary),indent=2))
    except (PipelineError,OSError,ValueError,KeyError) as exc:
        print('Phase 2 failed safely: '+str(exc),file=sys.stderr);return 1
    return 0

if __name__=='__main__':raise SystemExit(main())
