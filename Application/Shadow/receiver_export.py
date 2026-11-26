"""Immutable consumed-evidence exports in a new Phase8B-only tree."""
from .integrity import ROOT, digest, json_bytes, model_hashes
from Application.Learning.q_persistence import atomic_versioned


def documents(session):
    session.policies.verify_unchanged()
    return {
        'raw_serial.jsonl':b''.join(json_bytes(r) for r in session.raw_records),
        'receiver_events.jsonl':b''.join(json_bytes(r) for r in session.accepted),
        'shadow_log.jsonl':b''.join(json_bytes(r) for r in session.events),
        'summary.json':json_bytes(session.view()),
        'provenance.json':json_bytes(dict(schema='8B.0',phase='PHASE8B_STAGE_A',source_origin=session.origin,
            evidence_label=session.label,host_session_id=session.session_id,partial=not session.ended,
            models=session.policies.hashes,hardware_access=False,radio_commands=0,
            tx_denominator=None,verified_pdr=None,stage_b='NOT AUTHORIZED',
            note='Mock evidence only; no physical measurements or counterfactual outcomes')),
    }


def save(session,root=ROOT):
    if session.origin!='MOCK_SERIAL': raise ValueError('Stage A export accepts only mock evidence')
    files=documents(session)
    hashes={n:digest(raw) for n,raw in files.items()}
    identifier=digest(hashes)[:24]
    dest=root/'Results/Phase8B_Exports'/identifier
    for name,raw in files.items(): atomic_versioned(dest/name,raw)
    atomic_versioned(dest/'manifest.json',json_bytes(dict(artifact_sha256=hashes,export_id=identifier)))
    return dict(path=dest.relative_to(root).as_posix(),partial=not session.ended,export_id=identifier)
