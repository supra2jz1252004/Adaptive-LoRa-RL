# Phase 5 protocol and metric contract

**SIMULATED — NOT PHYSICAL MEASUREMENT.** This is a non-learning reference benchmark. No final algorithm winner or physical reliability claim.

## Predeclaration and evidence

Configuration/phase5.json was frozen in Documentation/Phase5_Predeclared_Protocol.json before benchmark execution. Its SHA-256 is 2c9d232e2513421e9a0005706c81711391e5eb2d3c44f63834b4b4e4817ec412. No threshold tuning occurred after observing outcomes. TRAIN/VALIDATION/TEST are whole simulated sessions with distinct seeds; window sensitivity reuses the same sessions. Historical data is never input to a performance benchmark. Phase 4 historical replay, its unsupported-counterfactual result, censored rewards, missing signals and quarantine remain unchanged. No optional historical shadow implementation was added.

## Controller definitions

Frozen FixedController always returns its catalog ID and stores no outcome-dependent state. Best-fixed selection evaluates every canonical action on TRAIN only at window 10. Sort descending target-window fraction, descending PDR, ascending zero-RX fraction, ascending theoretical airtime, then ascending catalog ID. Freeze one ID and evidence/config hashes before validation/test and use it unchanged across 5/10/20 sensitivity. BEST_FIXED_TRAIN_SELECTED is a selection protocol, not an optimality claim, RL model or trained checkpoint.

RuleController accepts only a frozen ClosedWindow containing ID, applied action, attempted/received counts, complete/censored flags and provenance. It receives no scenario, regime, seed, next outcome or entire environment. Duplicate windows and mismatched applied-action evidence are rejected. Counts imply PDR; no signal threshold is fitted. Incomplete/censored/historical feedback cannot trigger changes and breaks streaks. Boundary reset clears counters and duplicate IDs.

PHASE5_BENCHMARK_ACTION_LADDER=[1,27,63]. All have BW125/CR4/5; SF rises 7→9→12, power10→17→17. At assumed 32B, exact Phase 3 modeled ToA is71.936,246.784,1810.432ms. Phase 4 nominal success adjustments also increase; this is a transparent simulator/proposal rationale, not measured robustness. All 72 remain canonical and both 24 proposals provisional. The rule's three-action scope differs from the all 72 training-selected search and is reported explicitly.

Default target .90, downshift target .95, two consecutive bad windows, three consecutive good windows, dwell two completed windows, at least30 attempts in the good streak. A fully defined simulated no-reception window triggers #63 immediately; a repeated trigger already at #63 is FALLBACK_HOLD, not a switch. Adequate evidence here is an engineering guard, not a confidence bound. After a normal/emergency action change all counters restart. Decisions apply to the next window; initial configuration is free initialization and the final unexecuted recommendation is excluded from switch counts.

## Paired simulator protocol

Application/Simulation/environment.py and every Phase 4 model/source/artifact stay byte-identical. Its single RNG normally draws signals only after successful reception; using the same initial seed alone would therefore let actions shift later success draws. Phase 5 supplies a PairedRandom adapter to the existing env.rng interface. It pre-generates a uniform U and two independent standard-normal variates for every packet attempt, before any controller runs. Phase 4's unmodified step uses U for success and transformed normals for received-only RSSI/SNR. Missing packets still have no signals. Skipped Gaussian calls cannot shift the next packet's U. No probability, signal, timing or cost formula is replaced or fitted. Common tapes and hashes are saved.

Scenarios consist of six 60-attempt blocks (360 attempts):

- GRADUAL: STRONG → MODERATE → WEAK → VERY_WEAK → OUTAGE → RECOVERY.
- ABRUPT: STRONG → OUTAGE → VERY_WEAK → WEAK → MODERATE → RECOVERY.
- FLUCTUATING: MODERATE → STRONG → WEAK → RECOVERY → OUTAGE → RECOVERY.

TRAIN seeds1000–1011, VALIDATION2000–2005, TEST3000–3011. Round-robin scenario assignment gives4/2/4 seeds per scenario within each split. One session per unique seed. Each block contains12/6/3 windows at size 5/10/20. This holds attempts, regime boundaries and channel variates constant. Higher airtime changes modeled elapsed seconds but not the attempt-indexed channel schedule; this is not a wall-clock mobility model.

Only training sessions enter selection. The selected ID and thresholds are frozen before held-out evaluation. TRAIN controller rows are retained as in-sample audit diagnostics, never as independent performance evidence for the selected fixed action. Comparative performance conclusions use held-out TEST sessions. Validation is reported as a separate holdout; it is not used to select or tune. All benchmark tables carry SIMULATED and NOT PHYSICAL MEASUREMENT plus controller/config/metric/protocol/simulator/reward/state/catalog versions.

## Costs, reward and energy

Unchanged Phase 4 reward4.0 at 32 assumed bytes: cost=theoretical airtime / catalog maximum(2269.184ms); airtime/energy/switching weights1/0/0. For p>=.90 reward=1-c; otherwise -1-4*((.90-p)/.90)-c. Cost is bounded, not measured. Comparison hierarchy is target behavior, outage/recovery (including censored episodes), airtime/cost, switching overhead, then reward. A high scalar reward cannot certify reliability.

Phase 3 radio-TX energy at 17dBm uses the existing3.3V/90mA datasheet estimate. 10/14dBm remain unknown. Known energy components are summed separately, but any unknown action makes the total unknown; missing energy is not zero. All attempted transmissions, including failures, contribute theoretical airtime and supported estimated TX energy. MCU/GPS/RX/startup/regulator/idle are excluded. No battery measurement or energy calibration.

Simulated action changes take effect immediately between windows. Switch count is measured within the simulated sequence; physical handshake delay, overhead airtime and energy remain unknown and uncharged. This can make adaptation appear cheaper than it would be physically. Fallback counts count actual fallback changes; fallback_triggers additionally includes zero-RX holds at the top. Terminal proposals are not executed. No hardware recovery protocol is exercised.

## Metrics and censoring

Per-window tables retain action, attempt interval, reception mask, received-only signal arrays/means, PDR, cost/reward, completed/censored flags, controller input, decision reason/counters, recommended action and whether it was applied. Session metrics include counts/PDR, target/below-target counts/fractions, zero-RX windows, longest consecutive zero-RX windows and packet loss burst, mean/total theoretical airtime, mean cost, mean/cumulative reward, switches/escalations/downshifts/fallbacks, action occupancy, high-cost duration/share and energy coverage.

High cost means normalized cost>=.5. Occupancy is reported in attempts; high-cost time uses synthetic attempt durations max(2s,ToA+.450s), never measured wall time. Per-regime aggregation breaks loss runs across noncontiguous blocks. Switches in a regime are attributed to the closed source window that caused them, not the following destination regime.

Recovery requires two consecutive completed target-meeting windows. A degradation event is a transition to a lower predeclared baseline success-probability regime; evaluator metadata may identify it after the fact, but controllers never receive it. Degradation recovery is searched only within the new regime's contiguous block. Post-OUTAGE recovery begins with the next non-OUTAGE block and is searched until another OUTAGE or session end. Minimum reported latency is two windows; attempts=windows×size. Unrecovered episodes remain right-censored with horizon recorded and null latency, not zero or infinity. Every recovery mean is conditional on observed recovery; report recovered/censored counts beside it. Recovery can follow an improving scenario, not solely a controller action, and says nothing about production radio resynchronization.

Summary means, medians, sample SD, minimum/maximum and valid N use independent session/seed summaries. Packet/window rows are not independent experimental replicates. Paired differences are RULE minus each fixed controller on identical session/size; missing recovery differences stay null. Statistics are variability under the prescribed simulator, not confidence about real-world physics. No packet bootstrap or real-world CI. Window-size target fractions have discrete resolution and should not be interpreted as directly comparable reliability proofs. Cumulative rewards across sizes have different numbers of decisions.

## Reproduction and storage

Run_Tests.bat saves complete named-test logs with actual argv/cwd/interpreter/environment; the publisher requires a passing report matching current source hashes. Publish using .venv\Scripts\python.exe -B -m Application.Baselines.publication --test-report <report.json>. Versioned result directories are content addressed; identical runs verify existing bytes and tampering is refused. Results/Phase5/ACTIVE.json is only a mutable demo pointer, not an immutable experiment. The loader verifies the manifest identity and all artifact hashes. An existing pointer is not silently replaced by publication; explicit release promotion is recorded in the build index.

No new dependencies: existing isolated Python3.13.5, pip25.1.1, pySerial3.5. Old host C++ reference tests still compile against simulated stubs using MinGWg++6.3.0; no Arduino/ESP32 build, port enumeration/opening, flashing, reset, RF or restoration. Prior phases/research/Raw/backups remain unchanged. STOP FOR REVIEW before Phase 6.
