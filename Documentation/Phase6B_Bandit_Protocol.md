# Phase 6B offline contextual-bandit protocol

**SIMULATED — NOT PHYSICAL MEASUREMENT. SIMULATION-TRAINED — NOT PRODUCTION APPROVED. NO FINAL ALGORITHM WINNER.**

Phase 6 remains the completed, frozen tabular Q experiment. Phase 6B adds an independent discounted contextual-bandit comparator. Phase 7 is a later, separately approved offline comparison/preliminary-selection phase. No hardware, live mode, radio control or firmware operation is authorized here.

## Predeclaration and preserved evidence

Configuration/phase6b.json and Phase6B_Predeclared_Protocol.json were saved before benchmark training. Configuration SHA-256: `ab54d60a39df83b88ffc10ae23569daedc6ec73275c1abcaa32ee40e7984c295`.

Frozen references: Phase 6 build `b893b9679aa9eba3a6e79438`, primary Q model `369939d72126e22db5615161`, Q selection `362f6fa061a6043b66d2377a`; Phase 5 build `f0435d7a6d09ccdf32268391`; Phase 4 build `908ddd4dc0c315fa6734c059`; Phase 3 PHY build `95d8560778d151706a53d106`. Their artifacts, original source files, all Q checkpoints, raw/research/backup evidence and earlier reports remain unchanged. All 1,402 protected prior files are hash checked. Nine living files were archived under Documentation/History/Phase6 before edits.

The 1,752 historical rows remain exploratory/descriptive, including seven quarantined pilots and unknown/censored intervals. Historical counterfactuals remain UNSUPPORTED_COUNTERFACTUAL and censored rewards remain null. No historical or external numerical evidence supplies priors, posterior updates or training rewards. Q is not a warm start. TEST channels already existed and their baseline/Q results were visible in prior phases; the new design is frozen before bandit training, not described as previously unseen project-wide data.

## Context, action and chronology

Earlier bandit planning prose proposed coarse features but did not freeze an exact context count. This phase uses the user's explicit 12-context definition: the exact Phase 6 PDR bins `[0,.5)`, `[.5,.9)`, `[.9,1)`, `{1}` crossed with trailing-loss bins `0`, `1–2`, `>=3`. Index = `pdr_bin*3 + burst_bin`. Current action remains diagnostic/switching metadata, not a required context dimension. Q retains its different, action-aware 288-state representation. The optional 288-context bandit ablation is omitted to keep this phase focused.

PHASE6B_BANDIT_BENCHMARK24 has the same membership and canonical tuples as PHASE6_Q_BENCHMARK24:

`1,2,3,9,13,14,15,18,25,26,27,33,37,38,39,42,49,50,51,61,62,63,66,69`.

There are 12×24=288 posterior cells per model. All 72 entries remain canonical. The 24 mask remains provisional, simulation-only and not an empirical Pareto or final physical set. RSSI/SNR remain received-only diagnostics. Hidden regime, scenario, session seed, future outcome, building/floor and packet position never enter context. Structural geometry makes some of the 12 bin combinations unreachable at a given window size; reported coverage retains the requested denominator.

Each session starts with a full observation window using #1. It contributes to all performance metrics, but has no preceding context, decision, posterior update or discount tick. The first closed observation establishes context. Then select an action, simulate its NEXT window, update the selected previous-context/action cell from that outcome, and construct the next context. The last selected outcome still updates TRAIN evidence; no unexecuted terminal action is counted. Trailing loss carries across windows and resets with the episode. Learned evidence carries across TRAIN sessions and epochs; ordinary regime changes do not reset it.

## Posterior and global discount

Every cell starts independently at Beta(1,1). Store nonnegative success/failure evidence above the prior, s/f. Each complete selected window supplies exactly one effective observation: `s += p`, `f += 1-p`, where p is its observed simulated PDR. This is a fractional Beta sufficient-statistic update, not ten independent Bayesian packet trials.

Primary discount is lambda=.98 per training decision/outcome. Before adding the new observation, all prior evidence ages: `s <- lambda*s`, `f <- lambda*f`, equivalently `alpha <- 1+lambda*(alpha-1)` and likewise beta. No decay occurs during bootstrap, VALIDATION or TEST. A global decision tick and per-cell last-update tick implement lazy aging: stored evidence times `lambda**age`. This is mathematically the global recurrence, subject to ordinary floating-point rounding; an independent eager-recurrence regression checks it. Unselected arms and unselected contexts age too. Snapshots materialize every cell at one global tick without mutating the learner.

Total effective evidence after N unit-weight updates is `(1-lambda**N)/(1-lambda)`, tending to 50 across the ENTIRE 288-cell model at .98, not 50 per cell. Lambda1 retains N; lambda.95 tends to20. Lifetime visit counts are separately retained and never discounted. Coverage therefore means ever updated, not currently supported by substantial evidence. Old rare contexts can lose nearly all effective support.

## DCTS_V1 primary and DCUCB_V1 secondary

DCTS TRAIN draws one `theta ~ Beta(1+s,1+f)` for each permitted arm in the current context. Among samples >=.90, choose lowest modeled cost, then higher theta, then lower canonical ID. If none is feasible, choose highest theta, then lower cost, then lower ID. Seeded `random.Random(learner_seed)` supplies draws. There is no epsilon layer, hysteresis or rule override.

DCUCB TRAIN uses n=s+f, empirical mean s/n and coefficient1. Score = `min(1, mean + sqrt(log(max(2,total_context_evidence+1))/max(n,1e-12)))`. Arms with n<=1e-12 explicitly receive score1. Select the cheapest score>=.90; tie higher score then lower ID. Otherwise choose highest score, lower cost, lower ID. Clipping and cheapest-feasible preference can favor an already cheap arm over other maximally uncertain arms; the specified rule is not replaced with forced round-robin exploration. DCUCB has deterministic action ties; its five replicates differ in session order only.

Both frozen evaluators use the same posterior-style rule: alpha=1+s, beta=1+f, mean=alpha/(alpha+beta), effective evidence=s+f. That operation order is retained for reproducible floating-point ties. An arm is feasible if mean>=.90 AND evidence>=3. Choose cheapest feasible, then higher mean, greater evidence and lower ID. If no feasible arm, choose highest mean, then greater evidence, lower cost and lower ID. If every arm has evidence<=1e-12, choose lowest cost then lowest ID. #9 is the lowest-cost allowed arm under the unchanged 32-byte model; #1 remains the prescribed initial observation action. No Thompson samples, UCB bonus, learning, decay or RNG changes occur in frozen evaluation.

The three-count gate is not a statistical confidence guarantee. With Beta(1,1), even all-success evidence needs at least eight effective counts to reach posterior mean.90. The gate and prior are kept as specified; feasible-cell counts are reported rather than tuning the threshold to open it.

## Training, checkpoints and selection

Whole-session splits remain TRAIN1000–1011, VALIDATION2000–2005, TEST3000–3011. Each session has360 attempts; original Phase5 scenarios, blocks and random tapes are unchanged. Each learner trains100 epochs over all12 TRAIN sessions. A separate `random.Random(learner_seed+100000)` shuffles a fresh whole-session list per epoch; attempts/windows retain chronology. Five seeds7100–7104 are used for each group.

Six groups produce30 runs: primary DCTS10/.98, secondary DCUCB10/.98, report-only DCTS10/1.00 and10/.95, and separately trained DCTS5/.98 and20/.98. Primary DCTS is trained, frozen, round-trip verified and evaluated on VALIDATION before the later window-sensitivity runs. There is no algorithm/lambda/window winner selection on TEST. Across all runs, 1,368,000 posterior updates are expected:42,000/run at size10,85,200/run at size5,20,400/run at size20. Repeating12 tapes100 times does not create1,200 independent channels or physical evidence.

Selection-eligible validation snapshots occur at10,20,...,100. Diagnostic-only snapshots at25/75 support sample-efficiency reporting and cannot win model selection. This retains360 snapshots:300 eligible plus60 diagnostic. Select a checkpoint within each run, then a representative seed per group, by: highest target-window fraction; highest PDR; lowest zero-RX fraction; lowest airtime; highest mean reward; fewest switches; earliest epoch; lowest seed. DCTS/.98/window10 stays primary regardless of other TEST scores. All30 selected learner results are retained.

A complete immutable selection receipt, all360 model hashes, exact eligible schedules, validation ranking and source/config identity are verified before enabling any bandit TEST simulation. VALIDATION and TEST receive immutable snapshots, never the mutable learner.

## Sample efficiency and fair simulator reuse

Report DCTS VALIDATION at10%,25%,50%,75%,100% of the fixed epoch/update budget, across all five seeds. Compare saved primary-gamma Q checkpoints across its five original seeds. Q has exact10/50/100 snapshots; it has no exact25/75 snapshot. Mark those values unavailable, and show original20/30 and70/80 as explicitly unequal-budget brackets. No interpolation, fabricated exact value, Q retraining, new seed selection or TEST curve enters this analysis.

The new TapeBank reuses the unchanged Phase6 exact cache of Phase4 simulator calls with saved Phase5 variates. It adds its own Phase6B selection authorization; it does not alter the old Q gate. Frozen Q loading verifies the original recorded source set and artifacts, rather than pretending new Bandits files belonged to the old training source inventory. Cached mixed-action traces are checked against original uncached Phase4 steps at5/10/20. Only the chosen sample is returned to the episode runner; learners receive past context only.

## Costs, metrics and uncertainty

Reward4.0 remains target.90, `1-c` for target-meeting windows and `-1-4*((.90-p)/.90)-c` otherwise. Bandit updates use PDR, not reward. Primary cost remains theoretical32-byte airtime divided by the original full72 catalog maximum2269.184ms. RF power, theoretical airtime and estimated electrical energy stay separate. Current at10/14dBm is unknown;17dBm uses only the existing3.3V/90mA radio-TX datasheet estimate. Unknown energy is never zero. Switching/control delay and energy remain unknown and uncharged.

Reuse Phase5 session metrics and recovery definitions. Recovery requires two consecutive target windows. Degradation is searched within the new contiguous regime; post-outage recovery until next OUTAGE/session end. Unrecovered events retain right-censoring and null latency, with recovered/censored counts beside conditional means. Scenario improvement can cause apparent recovery; it is not measured radio resynchronization.

Report PDR/target/zero-RX, bursts, airtime/cost, reward, switches, occupancy and recovery before interpreting scalar reward. Switching diagnostics include same-action decisions, self/nonself transition counts, action persistence, contiguous dwell windows including initial/final censored dwell runs, and high-cost occupancy. No extra hysteresis is added. Session mean/median/sample-SD/min/max use12 independent TEST seeds; five learners on the same12 channels are not60 independent channels. Learner variability is separate. All weak learners and poor sessions remain visible.

## Persistence, demos and review boundary

Models are atomic content-addressed JSON under Learned_Models/Phase6B, with posterior evidence, lifetime visits, priors/schema/mask, discount/threshold/weight/coefficient, seed/epoch/window, RNG states, source/config hashes, splits and prior phase IDs. Incompatible or modified files are rejected; differing existing bytes are never overwritten. Publication requires a passing full regression report for the exact current source hashes. Saved TEST comparison artifacts and exact copies of frozen Phase5/Q evidence are hashed in a Phase6B manifest; repeated publication must verify identical bytes.

Run_Phase6B_Bandit_Demo.bat loads a frozen posterior and saved TEST trace without training. Run_Phase6B_Bandit_Training_Summary.bat reads saved validation checkpoints. Serial open/enumeration traps remain active in tests, training, publication and demos. Existing host C++ regression compilation uses simulated stubs, not Arduino/ESP32 firmware. No dependencies added.

**STOP FOR REVIEW after Phase6B. Phase7, hardware access, firmware changes, deployment and autonomous radio switching do not start automatically.**
