"""Complete consumed trace exports. Atomic, content addressed, additive only."""
from pathlib import Path
from Application.Comparison.publication import csv_bytes,atomic
from . import VERSION,SCHEMA,PHASE7_BUILD,Q_MODEL,DCTS_MODEL
from .integrity import digest,json_bytes,source_hashes,ROOT
from .metrics import summarize_window

def trace_files(engine,root=ROOT):
    engine.policies.verify_unchanged()
    windows=[dict(w,playback_window_status='CLOSED') for w in engine.windows]
    if engine.buffer:
        windows.append(dict(summarize_window(engine.buffer,None,engine.mode,engine.burst),playback_window_status='OPEN_INCOMPLETE'))
    provenance=dict(dashboard_version=VERSION,event_schema=SCHEMA,configuration_schema=SCHEMA,
        source_mode=engine.mode,evidence_label=engine.summary()['evidence_label'],source=engine.metadata,
        phase7_build_id=PHASE7_BUILD,q_model_id=Q_MODEL,dcts_model_id=DCTS_MODEL,
        model_sha256=engine.policies.hashes,source_sha256=source_hashes(root),
        radio_control=False,model_updates=False,historical_counterfactuals='UNSUPPORTED_COUNTERFACTUAL',
        recommendations_applied=False,partial_playback=not engine.ended,
        export_scope='ALL CONSUMED EVENTS; UNCONSUMED FUTURE IS NOT EXPORTED',
        reset_scope='Reset starts a fresh trace; export before reset to preserve the previous trace')
    return {'shadow_events.jsonl':b''.join(json_bytes(e) for e in engine.events),
        'window_metrics.csv':csv_bytes(windows) if windows else b'source_mode,evidence_label,window_id,complete,verified_pdr\n',
        'policy_recommendations.csv':csv_bytes(engine.recommendations) if engine.recommendations else b'source_mode,evidence_label,policy,recommended_configuration\n',
        'demo_summary.json':json_bytes(engine.summary()),'provenance.json':json_bytes(provenance)}

def save(engine,root=ROOT):
    root=Path(root);files=trace_files(engine,root);identity={n:digest(b) for n,b in sorted(files.items())}
    identifier=digest(identity)[:24];folder=root/'Results/Phase8A_Exports'/identifier
    if folder.exists() and {p.name for p in folder.iterdir()}!=set(files): raise ValueError('Existing export has unexpected contents')
    for name,raw in files.items(): atomic(folder/name,raw)
    return dict(export_id=identifier,path=str(folder),file_sha256=identity,partial=not engine.ended)
