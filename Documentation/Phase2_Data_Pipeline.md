# Phase 2 data pipeline

Version 0.2.0 / schema 2.0. **STOP FOR REVIEW.**

Run `Run_Data_Pipeline.bat`, or from this project directory:

```powershell
& .\.venv\Scripts\python.exe -m Application.Data_Pipeline.pipeline
```

The CLI reads immutable Data/Raw/indoor_dataset.csv and each Data/Sessions/*/session.json with events.jsonl and optional completion/run summaries. No serial object is opened. The historical SHA/count contract and prior quarantine IDs are in Configuration/data_pipeline_v2.json. A different historical source requires an explicit reviewed policy/version change. Future Phase 1-compatible LIVE_EXPLORATORY session files can be imported offline; simulator records remain SIMULATED.

## Implemented modules

| Module | Responsibility |
|---|---|
| core.py | Source byte snapshots/hashes, stable IDs, provenance records, approved output-path checks |
| schemas.py | Explicit column types, nullability, evidence invariants and validation |
| historical.py | Preserve every original row string, admit recorded evidence, retain quarantine, segment label changes |
| recovery.py | Inspect envelopes/completion, preserve damaged originals, recover committed lines idempotently |
| sessions.py | Replay canonical raw transport/run events using Phase 1 accounting; retain all original event records |
| windows.py | Safe-segment 5/10/20 windows, partials, signal statistics and separate-domain summaries |
| pipeline.py | Input policy, full lineage/conservation checks, immutable staged publication, CLI errors |

## Admission rules

DIRECT_RECEIVED requires the strict packet parser or a validated historical received row. SEQUENCE_GAP_INFERRED requires an uninterrupted bounded sequence range. TIMING_INFERRED is limited to the validated fresh matching SF7/BW125 nominal leading anchor and recorded settings. LEGACY_INFERRED_UNVERIFIED retains the old leading designation without claiming a known inference method. EXPLICIT_ATTEMPT_MISSED currently requires SIMULATED source evidence, a persisted MOCK_GROUND_TRUTH boundary matching source epoch/configuration, at least one accepted reception, connected observation, and a bounded uint32 end ID. This is simulator evidence, not RF measurement. A real TX-ledger adapter is not implemented and unsupported tail evidence stays unknown.

UNKNOWN_CENSORED has no packet cardinality and is never an attempt. DUPLICATE, PRESTART_EXCLUDED, REJECTED_INPUT and DISCONTINUITY remain in the evidence table outside the clean denominator. Simulator mock_loss notices are retained as transport audit records; their free-text description alone is not a complete attempt-range proof. Parsed/accounting journal events corroborate raw transport records and are never counted a second time.

Run starts/ends, configuration/control changes, known or suspected boot/ID decreases/wraps, unexplained source epochs, disconnect/reconnect, invalid/framing input, journal damage, nonmonotonic clocks and huge gaps break inference. Timeout alone is not a loss or a disconnect. Session/file edges are explicit. Silent explicitly started runs get metadata and unknown intervals; invisible legacy runs are not invented.

## Output and interpretation

Current build `751911d125205c47d1037d26` uses `Data/Clean/phase2_751911d125205c47d1037d26` and `Data/Derived/phase2_751911d125205c47d1037d26`. All historical rows, including pilots, are in clean_attempts.csv; `window_admissible` excludes only non-attempt evidence and the seven inherited pilots. Lost signal values are never imputed. `original_row` preserves all 16 raw strings while numeric fields normalize NA/blank to null and CR4_N to its denominator. GPS quality flags do not alter coordinates or RF counts.

All windows are disjoint within one run/session/safe segment/configuration/location label. Each admissible attempt appears exactly once per size, including partials. PDR = received / (received + inferred_lost + explicit_missed). Unknown intervals are excluded; unknown_count is null, never zero-loss padding. `complete` means the target recorded count is reached; `censored=true` means total physical attempts remain uncertified. A segment's known unknown-marker count is attached once to its first window; a segment with no attempts creates no window. The evidence table remains authoritative for unknown intervals on empty segments. `no_reception=true` needs a positive supported denominator. RSSI/SNR statistics are direct-reception-only and null on all-missed windows. No row/window is admitted for learning or formal evaluation in Phase 2.

Run-quality precedence: inherited pilot quarantine; mixed recorded location; otherwise conditional historical exploratory admission. Journal runs are CENSORED for damaged/missing completion or unproven tails. An intact simulated explicit-tail run can be ACCEPT_EXPLORATORY; this never certifies its physical denominator. Status enum support is not a claim that every status is assigned.

Split metadata retains run/session/day/route groups and UNASSIGNED status. Historical sessions are explicitly synthetic file containers, dates come from recorded run IDs, timezone is unknown, and route is null. All segments from the mixed-floor run share one run grouping. No row-random split, learner or policy comparison exists.

## Publication / recovery

Build IDs depend on source bytes, canonical policy, pipeline version and Application source hashes. Same inputs reuse existing artifacts after checksums verify; generation time is retained. Semantic record hashes ignore generation UTC. New input/code/policy creates a new directory. Existing outputs are never overwritten. Derived/data_pipeline_manifest.json is the commit marker; orphan Clean output is adopted only if its receipt/hash and regenerated bytes match. Storage failures preserve unpublished `.partial_*` directories. Inspect these manually; the pipeline never deletes evidence to retry.

Recoveries live under Data/Recovery/phase2_<source digest>. They copy original metadata/journal/run/completion bytes loaded as evidence, a committed valid-record journal, line/byte-offset map and recovery manifest. A final JSON object lacking newline is uncommitted even if syntactically valid. Interior invalid lines are explicit gaps. Recovery verifies hashes on an identical rerun. An invalid session.json cannot safely establish identity/settings and fails closed; the original remains intact for review. Sources should be quiescent offline snapshots; changed loaded files abort publication.

## Trace one row

Open clean_attempts.csv or a decision-window CSV. Follow `source_file`, `source_sha256`, `source_session_id`, `source_run_id` and `source_ref` (1-based physical CSV/JSONL line). Every additional anchor/boundary/settings source is in `lineage`. Window `attempt_ids` resolve against clean/evidence record_id. `original_row` exposes untouched historical strings. The manifest maps every artifact to SHA-256 and source/code/policy versions. `traceability_verification.json` records automatic resolution and conservation results. Primary source packet ID may be the received event that brackets an inferred attempt; the derived `packet_id` is the inferred ID, and both endpoints are in lineage.

No COM access, firmware compilation/flashing, installed-library patch, autonomous RF control, RL or final action pruning was implemented. LDRO remains unresolved. See PHASE_2_REPORT.md for counts, known limitations and the review boundary.
