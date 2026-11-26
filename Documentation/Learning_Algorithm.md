# Learning design for review

No learner is implemented or selected by experimental evidence in Phase 0. Start with interpretable fixed/rule controllers and compare tabular Q-learning with a discounted contextual bandit. A contextual bandit is the provisional engineering preference because there are few actions, little data and costly physical trials. This is a hypothesis to test, not a measured winner or a claim that all LoRa dynamics are memoryless.

## Actions and collection priority

The firmware supports 72 tuples; `Data/Derived/configuration_catalog.csv` enumerates all. Proposed core manual baseline: every SF7–12, BW125, CR4/5, powers 10/14/17 (18 tuples). Existing data covers three of those tuples, but not a controlled/repeated/uncensored evaluation. Reuse them for exploratory descriptions only.

Provisional 24-action catalog = the 18 core tuples plus:

| Legacy ID | SF | BW kHz | CR | Power dBm | Purpose |
|---|---:|---:|---|---:|---|
| 9 | 7 | 250 | 4/5 | 17 | Cheap wide-band option |
| 33 | 9 | 250 | 4/5 | 17 | Mid-SF bandwidth comparison |
| 69 | 12 | 250 | 4/5 | 17 | High-SF airtime comparison; LDRO issue must be resolved |
| 18 | 8 | 125 | 4/7 | 17 | Lower-SF redundancy comparison |
| 42 | 10 | 125 | 4/7 | 17 | Mid-SF redundancy comparison |
| 66 | 12 | 125 | 4/7 | 17 | High-SF redundancy comparison |

IDs: 1,2,3,9,13,14,15,18,25,26,27,33,37,38,39,42,49,50,51,61,62,63,66,69. This preserves every SF, all three powers, both bandwidths and both coding rates, but not every interaction. Existing #4/#5 CR4/7 data remain useful; measure #6 as a bridge if comparing coding rates at SF7. Add a small number of crossed BW/CR tuples only if measurements justify it. Do not describe this theoretical coverage design as empirical Pareto pruning. There are no measured SF8–12 outcomes in the supplied CSV.

Final pruning requires matched-route PDR uncertainty, latency, recovery success, switching overhead and estimated cost. A tuple is empirically dominated only when another is credibly no worse on reliability and strictly cheaper under matched conditions; high-airtime tuples can remain necessary in weak links. A candidate action must also pass the firmware safety tests and applicable operating constraints.

## Windows and features

Benchmark nonoverlapping 5,10,20 **attempt** windows. Use 10 initially for responsiveness: approximately 20 seconds only at the current SF7 cadence. At target 90%, 5 attempts permits no failure (4/5=80%), while 10 permits one. Twenty smooths fading but reacts more slowly and leaves fewer complete windows. Use a second longer reliability history (e.g. 50 attempts), a no-reception watchdog and hysteresis. Ten successes do not prove population PDR≥90%: a two-sided 95% Wilson lower bound for 10/10 is about 72.2%. Loss correlations make simple binomial confidence optimistic; formal evaluation must cluster by run/route/session.

Before action selection compute previous-window PDR, mean/median/min RSSI and SNR over received packets only, maximum loss burst, PDR difference from the preceding comparable window, time since last DATA and no-reception flag. Include current actual config. No receptions means missing RSSI/SNR with explicit masks, not zero or invented sentinel measurements. Floor/place are analysis labels, not required live inputs. GPS distance is an optional ablation, not a requirement for operation. Never include outcome-window PDR or later location in current state.

For a small initial Q-table use PDR bins `[0,.5),[.5,.9),[.9,1),{1}`; loss-burst category `0,1–2,≥3`; and current action ID. This is 4×3×24=288 states and 6,912 state-action values, already large compared with 160 ten-attempt historical windows. RSSI/SNR stay in logs and rule baselines initially. Adding an SNR category is an ablation with explicit sparsity counts; avoid an unexamined full cross-product. For total no reception, PDR=0 and max burst=window length, with missing-signal masks retained in experience records.

## Q-learning comparator

Store `Q[s,a]`, visits and last-update time. Update:

```text
Q[s,a] <- Q[s,a] + alpha * (r + gamma * max_allowed Q[s_next,*] - Q[s,a])
```

For terminal/reset/recovery boundaries omit the bootstrap term. Start investigation with alpha=0.1, gamma=0.5 and epsilon=0.20; compare gamma=0 (immediate objective) and 0.9 to assess whether future consequences matter. Epsilon decays toward 0.03 in LEARN; EVALUATE uses zero. Explore only approved actions under the shared safety budget, initially one measured cost step from the current tuple. Do not assume higher SF always gives monotonic improvement. Record the chosen action and its selection probability. Unseen entries need explicit optimistic/uncertain initialization, not a false assertion of reliable performance.

## Contextual-bandit comparator

A transparent starting model uses the same coarse context and per-action success/failure sufficient statistics, rather than a deep model. A Beta(1,1) weak prior per context/action can estimate PDR, with estimated deterministic costs from the catalog. Cap any historical warm-start at a small effective sample size (proposed ≤5 attempts per supported context/action) and log provenance; never initialize unseen configurations from invented outcomes. Treat within-window outcomes as correlated; benchmark whole-window or capped-effective-count updates instead of interpreting every packet as independent evidence.

Investigate discounted Thompson sampling and discounted UCB. At each observed outcome, multiply past sufficient counts above prior by λ (candidate 0.98 per decision), then add that window's capped successes/failures. Decay globally with elapsed decisions/time, not only when an action is selected, so stale arms lose confidence. Maintain a separate cost estimate and probability/lower-confidence estimate of meeting target. Choose the cheapest credibly feasible action; if none is credible, explicitly enter insufficient-evidence fallback and controlled exploration. A confidence gate at 90% needs substantially more than ten trials, so do not design a permanently closed learning gate.

For smooth generalization, benchmark LinUCB with normalized past-link features, current-config encoding and missingness masks. Document its linearity assumptions and sample needs; it is optional until the tabular contextual model is understood. Standard bandits neglect action effects on later context and switching downtime, so include current config/switch cost, minimum dwell, and compare against Q-learning rather than declaring the bandit optimal in advance.

## Baselines, persistence and evidence

Fixed baselines: #1 cheap, #27 intermediate, #63 robust candidate, plus a best fixed tuple selected **only on training/validation data**. All use identical payloads, attempt schedules, routes, safety/recovery infrastructure and logging. Freeze their settings for evaluation.

Rule baseline proposal: escalate along a measured robustness ordering after PDR<90% for two windows; recover immediately after the no-reception timeout; downshift one cost step only after three windows≥95% and sufficient confidence; minimum dwell two windows. Predeclare thresholds and tune only on validation data. Recovery actions count in the results.

Select the final algorithm from repeated real paired-route trials using reliability shortfall first, then cost among reliable policies, recovery rate, sample efficiency, convergence, interpretability and implementation stability. Hold out complete routes/days, never randomly split adjacent packets. Use equal training budgets and no updates in evaluation. Preserve failure episodes and report both per-attempt and wall-clock service metrics. The supplied logs cannot yield an unbiased counterfactual policy comparison.

Persistence follows `System_Architecture.md`: append every experience, compatible atomic checkpoints, last-known-good recovery, versioned state/actions/reward and reproducible RNG. Recency weighting helps mobility but can forget rare weak regions; compare decay and change-detection settings on held-out sessions. A frozen evaluation has no exploration, weight updates or recency adaptation of the learned policy.
