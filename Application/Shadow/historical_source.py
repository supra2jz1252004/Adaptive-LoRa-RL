"""Encounter-order adapter over the accepted Phase2/4 archive; no raw rewriting."""
from Application.Replay.archive import Phase2Archive
from Application.Environment import PHASE2_BUILD
from . import HISTORICAL
from .events import from_record
from .integrity import ROOT

def load(root=ROOT):
    archive=Phase2Archive(root)
    closures={w['attempt_ids'][-1]:w for w in archive.windows(10)}
    events=[from_record(r,i+1,HISTORICAL,closed_window=closures.get(r['record_id']))
            for i,r in enumerate(archive.table('attempt_evidence','HISTORICAL'))]
    return events,dict(source_mode=HISTORICAL,source_version='phase2_'+PHASE2_BUILD,
        input_sha256=archive.inputs,verified_attempt_denominator=False,exploratory=True,
        quarantined_runs_retained=7,boot_identity='UNKNOWN',counterfactual='UNSUPPORTED_COUNTERFACTUAL',
        source_influenced_by_recommendations=False)
