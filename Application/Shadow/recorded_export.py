"""Separate, immutable corrected-parser evidence; never overwrite first capture."""
from .integrity import ROOT, digest, json_bytes
from .receiver_parser import PARSER_VERSION
from .recorded_capture import RECORDED, RECORDED_NOTICE
from Application.Learning.q_persistence import atomic_versioned


def documents(session):
    if session.origin!=RECORDED: raise ValueError('Recorded capture evidence required')
    session.policies.verify_unchanged()
    return {
        'replayed_reads.jsonl':b''.join(json_bytes(r) for r in session.raw_records),
        'corrected_receiver_events.jsonl':b''.join(json_bytes(r) for r in session.accepted),
        'corrected_parser_log.jsonl':b''.join(json_bytes(r) for r in session.events),
        'summary.json':json_bytes(session.view()),
        'provenance.json':json_bytes(dict(schema='8B.1',phase='PHASE8B_LEGACY_COMPATIBILITY',
            parser_version=PARSER_VERSION,source_origin=RECORDED,evidence_label=session.label,
            notice=RECORDED_NOTICE,host_session_id=session.session_id,partial=not session.ended,
            source_capture=session.capture_provenance,models=session.policies.hashes,
            hardware_access=False,serial_opens=0,serial_writes=0,serial_enumerations=0,radio_commands=0,
            tx_denominator=None,verified_pdr=None,live_shadow_new_parser='NOT YET REVALIDATED ON HARDWARE')),
    }


def save(session,root=ROOT):
    files=documents(session)
    hashes={n:digest(raw) for n,raw in files.items()};identifier=digest(hashes)[:24]
    dest=root/'Results/Phase8B_Legacy_Compatibility'/identifier
    for name,raw in files.items(): atomic_versioned(dest/name,raw)
    atomic_versioned(dest/'manifest.json',json_bytes(dict(artifact_sha256=hashes,export_id=identifier)))
    return dict(path=dest.relative_to(root).as_posix(),partial=not session.ended,export_id=identifier)
