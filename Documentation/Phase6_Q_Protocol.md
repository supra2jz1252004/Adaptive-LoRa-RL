# Phase 6 offline tabular Q-learning protocol

**SIMULATED — NOT PHYSICAL MEASUREMENT. SIMULATION-TRAINED. NOT PRODUCTION APPROVED.**

This implements tabular Q-learning only. No contextual bandit, Thompson Sampling, UCB, deep RL, physical control or final algorithm winner. Stop for review after Phase 6.

## Frozen design and evidence

`Configuration/phase6.json` and `Phase6_Predeclared_Protocol.json` were written before training. Configuration SHA-256: `bfec0cf7b2bf98636f904a66cc2dbdfb1574cf064e81036ac395acdaf02b91e7`. The accepted Phase 5 build is `f0435d7a6d09ccdf32268391`; its manifest hash is `370251995474a7b2ab4306b87d2456703d1771a4815bbda1ac72f108764173f4`. No prior simulator, reward, baseline, catalog or test source is edited.

Historical data remains OBSERVED_REPLAY, descriptive and censored. No historical or external dataset supplies Q updates, fabricated rewards or counterfactual outcomes. The 1,752 historical rows, 44 run streams, seven quarantined pilots and 89 unknown markers retain their prior status. The simulator remains heuristic and uncalibrated.

## Action and state spaces

`PHASE6_Q_BENCHMARK24` contains canonical IDs:

`1, 2, 3, 9, 13, 14, 15, 18, 25, 26, 27, 33, 37, 38, 39, 42, 49, 50, 51, 61, 62, 63, 66, 69`.

Every tuple is obtained from the unchanged 72-entry catalog. This is the existing provisional original 24-action proposal, frozen for a simulation benchmark only. Neither physical action pruning nor empirical Pareto optimality is claimed. The other 48 catalog entries remain available. No additional action-space ablation is needed for this phase.

The existing exact definition in `Documentation/Learning_Algorithm.md:30` takes precedence over the user prompt's fallback bin edges:

| PDR bin | Closed-window PDR |
|---|---|
| 0 | 0 <= PDR < 0.50 |
| 1 | 0.50 <= PDR < 0.90 |
| 2 | 0.90 <= PDR < 1.00 |
| 3 | PDR = 1.00 |

Burst bins are 0, 1–2, and >=3 consecutive trailing losses. The trailing burst carries across adjacent windows and resets on reception or episode reset. The state is `(PDR bin, burst bin, current canonical action)`; index is `(pdr_bin*3 + burst_bin)*24 + action_index`. This gives exactly 288 table rows and 6,912 Q entries. RSSI/SNR are diagnostics only. No regime, seed, scenario, future outcome, packet position or elapsed time enters the Q state.

Some table rows are structurally unreachable for a given window size: perfect PDR cannot have a positive trailing burst, for example. Requested coverage fractions use the full 288/6,912 denominators. Sparse or unvisited entries must not be described as calibrated estimates. There is no extra unknown state.

## Decision and update timing

Each episode resets its environment history and starts at canonical #1. The first full window is observation only; no Q state is fabricated for empty history and no Q update is made for that window. It is included in all comparative packet, reward and cost totals. The next action is selected from the first closed state, then applied to the simulator's second window. That second window supplies the first reward and next state used in an update.

TRAIN uses `Q(s,a) += alpha * (r + gamma*max_allowed Q(s_next,.) - Q(s,a))`. At the final window the target is only `r`; there is no bootstrap across session end/reset. Ordinary transitions between STRONG, MODERATE, WEAK, VERY_WEAK, OUTAGE and RECOVERY are not terminal. There is no embedded rule fallback, dwell gate or action restriction beyond the 24 mask.

Q values and visits start at zero. Visits count update-bearing state/action pairs, not bootstrap windows or held-out evaluation. The primary alpha is 0.10 and gamma is 0.50. Gamma 0.00 and 0.90 remain separate ablations, regardless of TEST results.

During TRAIN, epsilon decays linearly from 0.20 to 0.03 over every decision in the entire fixed schedule, including both endpoints. A seeded `random.Random(learner_seed)` controls exploration and uniform tie-breaking among exactly equal Q values. Frozen evaluation uses epsilon zero, highest Q, then lower existing modeled normalized cost, then lower canonical ID. Evaluation never updates Q, visits or RNG state.

## Training and selection

TRAIN seeds 1000–1011, VALIDATION 2000–2005 and TEST 3000–3011 are the unchanged Phase 5 whole-session groups. There are 30 independent channel sessions in total. Each has 360 attempts in six 60-attempt regime blocks. Regimes/scenarios and all packet variates remain exactly those of Phase 5.

There are 25 independent learner runs: five seeds (6100–6104) at each of three gammas for window 10, plus five seeds at gamma 0.50 for each separate window 5 and 20 model. Every run trains for 100 epochs, each processing all 12 TRAIN sessions. A separate RNG seeded `learner_seed + 100000` shuffles a fresh session list each epoch. Attempts/windows within a session are never shuffled. Repeated epochs reuse the same 12 training tapes; they are not 1,200 independent channel realizations.

At window 10, each model makes 42,000 updates; window 5 makes 85,200; window 20 makes 20,400. Across 25 models there are 1,158,000 updates. Validation occurs at epochs 10, 20, ..., 100. All 250 checkpoints and all 25 selected learner results are retained.

Select a checkpoint within each learner run using VALIDATION only, in order: highest target-window fraction; highest PDR; lowest zero-RX fraction; lowest theoretical airtime; highest mean reward; earliest epoch. Then select the representative learner within each size/gamma group using the same criterion, followed by lowest learner seed if otherwise tied. Gamma is never selected: 0.50 stays primary. Retain and report every learner seed rather than hiding weaker replicates.

All 25 selected checkpoints and five group representatives are persisted in an immutable, hash-verified selection receipt before TEST policy evaluation is enabled. TEST cannot choose epochs, seeds, gamma, bins, epsilon, training length or reward. TapeBank refuses TEST outcome construction without a valid complete selection receipt. TEST channels already existed in Phase 5; this phase's design is predeclared, not a claim that the whole project has never previously seen those channels.

## Exact simulator reuse and speed

Phase 5 saved per-attempt uniform and two-normal variates are supplied to the unchanged Phase 4 `SimulatedEnvironment.step` through the unchanged `PairedRandom` adapter. Each possible allowed action/window sample is memoized exactly to accelerate repeated epochs. The cache does not fit a model, interpolate outcomes or change probabilities, signals, reward or PHY cost.

This cache is valid for the existing simulator because packet outcome distributions depend only on the current action, current regime and current saved packet variates. Previous actions do not change its channel process. Cross-window trailing loss history and synthetic elapsed time are updated for the actual chosen action sequence; counterfactual cached state histories are not used. Only a selected action's closed sample reaches evaluation; the Q controller receives only its compact observation/state. Tests compare mixed-action cached trajectories with fresh uncached simulator trajectories at all three window sizes, including signals, costs, reward, trailing losses and elapsed time.

This is a simulator implementation equivalence, not a claim that physical LoRa channels are action-independent or memoryless. The channel schedule advances by attempted packet count, not wall-clock time. Switching delay/energy and autonomous recovery remain unmodeled.

## Cost, metrics and uncertainty

Reward4.0 and Phase 5 assumptions remain unchanged: target .90, shortfall multiplier 4, assumed 32-byte payload and weights airtime/energy/switching = 1/0/0. Normalized cost is theoretical airtime divided by the full-catalog maximum. Energy at 17 dBm is the existing 3.3 V / 90 mA radio-TX-only estimate; 10/14 dBm remains unknown. Unknown energy is never zero. No battery or physical airtime measurement is made.

Reuse Phase 5 window/session metrics and recovery definitions. Recovery requires two consecutive target-meeting windows. Degradation recovery has the same within-regime horizon; post-outage recovery is searched until next OUTAGE/end. Unrecovered episodes remain censored with null latency; report counts beside conditional recovery means. Recovery reflects the imposed scenario as well as policy actions, not a verified radio resynchronization mechanism.

Count configuration switches only when the next window actually uses a different action. Initial configuration is not a switch. The final window has no next decision. Q does not have rule-defined escalations or fallbacks; its changes are reported as generic switches. High-cost occupancy uses the same cost>=.5 threshold and synthetic timing as Phase 5.

Each learner's held-out metrics use 12 independent TEST session summaries, with mean, median, sample SD, min/max and valid N. Paired differences subtract each frozen Phase 5 controller on the same session/tape/window. Separate variability across the five learner seeds describes training instability on these same channels; 5×12 evaluations are not 60 independent channel experiments. All bootstrap-window attempts remain in the comparison.

Training curves include epsilon endpoints per epoch, signed and absolute mean TD error, reward, target-window fraction, state/pair coverage, visit-count distribution and Q range. Policy changes between checkpoints are counted across all 288 rows, including unvisited rows. These are diagnostics, not a mathematical convergence guarantee.

## Persistence, reproduction and safety

Checkpoints live under `Learned_Models/Phase6/<model_id>.json`. Payloads include Q/visit tables, bin/mask definitions, model hyperparameters, learner and shuffle RNG states, checkpoint identity, complete configuration/split metadata, exact source hashes, prior phase IDs, dataset hash and explicit TEST prohibition. Atomic exclusive publication uses an owned temporary file followed by a hard link; differing existing bytes are refused. All models are labelled SIMULATION-TRAINED / NOT PRODUCTION APPROVED.

The result publisher accepts only passing test reports for exact current sources and a valid frozen selection receipt. It copies frozen Phase 5 comparison artifacts without rewriting their originals. Content-addressed results and per-artifact/model hashes allow identical reproduction; partial or altered existing output fails closed. `ACTIVE.json` is only the current demo pointer.

Serial opening and enumeration guards are active in tests, training, publication and demo entry points. Any intercepted runtime attempt fails the run even if an inner caller tries to suppress the exception. No firmware tools or live SHADOW/LEARN paths are used. Existing host-only C++ stub/oracle regression tests remain offline and do not compile ESP32 firmware. No dependencies are added.

Living guides are archived under `Documentation/History/Phase5` before editing. All 1,064 other pre-existing files remain protected, including prior reports, raw data, catalog, research evidence, immutable results, original firmware and flash backups. **STOP FOR REVIEW before any contextual-bandit or hardware phase.**
