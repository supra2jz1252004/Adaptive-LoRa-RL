# Phase 8A SHADOW architecture

Dashboard 0.8a.0; configuration/event schema 8A.0. Build `23b056dae8a7a24548aafa17`. Offline recommendation display only.

```text
Prebuilt fixed-action mock tape / pinned Phase2 historical archive
  -> strict nullable event validator
  -> encounter-order processor + admitted windows + received-only signals
  -> actual observed configuration and past-only link metrics
  -> fixed / observational rule / immutable Q / immutable DCTS recommendations
  -> localhost dashboard + complete consumed-trace export
  -> NO RADIO COMMAND OR SOURCE FEEDBACK
```

| Module | Responsibility |
|---|---|
| events.py | Strict types, finite signals, catalog tuples, outcome consistency, nullable historical identity/denominator, closure contract |
| mock_source.py | Unchanged Phase4 simulator, seed8100, 15 windows of10, fixed observed action1; precompute independent tape |
| historical_source.py | Accepted Phase2Archive/Phase4 loader, original 1,930-record order, exact accepted window membership, raw lineage and quarantine |
| metrics.py | Reuse validated Environment.state.summarize; RX-only means; synthetic PDR versus historical legacy estimate; partial/censored evidence |
| policy_adapters.py | Reuse FixedController, RuleController.observe, FrozenQ and FrozenBandit; exact model and schema validation |
| engine.py | Past-only event cursor, observation boundaries, counters, current-window buffer, closed-window recommendations, reset/end state |
| dashboard.py / static/ | Thread-safe playback; one standard-library HTTP UI on127.0.0.1, local assets, no external calls; console fallback |
| export.py | JSONL/CSV/JSON with hashes/provenance, complete consumed log, open-window metrics, immutable exclusive file creation |
| integrity.py / guards.py | Pinned Phase7 manifest, model/source hashes, baseline preservation; intercepted serial/subprocess/mutable learner/Thompson sample operations |
| publication.py | Exact-source passing-test gate, two complete traces, environment/configuration/test summary, content-addressed immutable build |

Event fields include source mode/label, event index and evidence identity, source session/run/segment, nullable boot ID/time/payload, observed config ID+canonical tuple, attempt/outcome/evidence type, denominator status, nullable RSSI/SNR, quarantine/admission/censor flags, quality, original source record and accepted closure. Historical session identifies a file container; it is not proof of a physical boot session. Unknown intervals have no inferred attempt cardinality. Mock payload32 is an explicit synthetic assumption. Logical simulator time (2 seconds/attempt here) differs from UI presentation (1.2 seconds/event at1×).

No live adapter is implemented. A later separately authorized adapter must supply this validated observation contract, preserving new schema/version and denominator meaning. The present historical path fails closed on all censored windows, and no live provenance is admitted by this version.

Rule semantics use the accepted ladder[1,27,63], two bad windows, three good windows/30 attempts, two-window dwell and immediate zero-RX fallback. After obtaining a decision from a clone of the accepted controller, the adapter restores observed action and retains the pre-switch observation counters. A proposal never resets dwell or becomes the next applied state; actual source changes reset it. Unsupported action/censored/partial contexts are labelled explicitly.

Q reuses the frozen PDR/burst/current-action discretization and provisional24 mask, greedily selects Q then cost then ID, reports Q value and visits, and warns on unsupported observed settings. Q values are simulator estimates. DCTS uses deterministic frozen evaluation, including exact tie rules, no samples, no updates and no decay. It displays no-feasible-arm/highest-mean or negligible-evidence/cheapest fallback. Neither is a reliability confidence certificate.

The UI exposes playback/export only. There is no request parameter for a radio action, port, firmware, model training or filesystem destination. Server binding rejects non127.0.0.1 hosts; Host/Origin checks and whitelisted assets prevent cross-origin control and arbitrary path reads. Entry guards are defense in depth; the engine/adapters have no hardware dependencies. Serial guard imports only install intercepted APIs, without discovery or device construction. Mutable learner classes are never instantiated by the application.

Playback READY/RUNNING/PAUSED/ENDED uses monotonic time. Polling advances elapsed playback; pause preserves fractional time, speed only changes presentation, step/window pauses after advancement, reset rebuilds observational state, mode changes replace the source. A single server shares one playback state across local tabs. No browser polling means the next state request catches up on elapsed running time; no silence is inferred as packet loss.

Export scope is all consumed events, not future outcomes. Tables include source labels, window evidence, observed/recommended IDs, reasons/support, missing signal flags and radio_command_sent=false. JSON null and empty CSV cells retain unknowns. Existing exclusive atomic publication writer refuses different bytes at an existing path; redirected output paths are rejected. Files live only in new Results/Phase8A or Results/Phase8A_Exports trees. No previous publication is regenerated.

716 tests executed: **713 passed**, including **84 new Phase 8A tests** and all **629 prior passes**; **three unchanged expected archived-recorder failures**. Zero unexpected failures, errors, skips or unexpected successes.

**STOP FOR REVIEW. PHASE 8B NOT STARTED.**
