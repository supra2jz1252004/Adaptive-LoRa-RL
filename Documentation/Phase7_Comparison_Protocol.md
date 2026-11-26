# Phase 7 comparison protocol — version 7.0

Analysis version 0.7.0. Build `b1e7bc2990b31fde6a970d0e`. **SIMULATED — NOT PHYSICAL MEASUREMENT.** **NO PHYSICAL RELIABILITY GUARANTEE. NO AUTONOMOUS DEPLOYMENT APPROVAL.**

This protocol executes the saved predeclaration [Phase7_Predeclared_Analysis.json](Phase7_Predeclared_Analysis.json) and [configuration](../Configuration/phase7.json). Prior TEST summaries were already known; this is retrospective synthesis, not a new untouched evaluation or selection experiment. The declaration was saved before derived tables. No threshold, learner, simulator, primary seed/checkpoint, test schedule, reward or cost model may be changed by this analysis.

The exact eight controller IDs and five pinned input builds are listed in the configuration. Q/DCTS/UCB primary IDs and both original VALIDATION selection receipts are checked. #66 retains TRAIN-only selection from all 72 settings. Saved artifact/source/model hashes, content identities, versions, all 12 TEST session identities and common-tape hashes must match. Any missing or mismatching artifact stops the affected analysis; replacement performance is never fabricated.

Primary denominator: 360 attempts × 12 sessions = 4320/controller; window 10 gives 432 windows. Initial #1 bootstrap is included for adaptive methods. Applied switches are changes between consecutive realized actions; there are 35 opportunities/session and no terminal applied switch. PDR=RX/attempts; target fraction=windows with observed PDR≥.90 / complete windows; zero-RX counts windows with zero receptions. ToA is attempt-weighted theoretical airtime; normalized cost=ToA/2269.184. Reward4.0 is rechecked per saved window. Cumulative reward sums windows; mean reward divides by window count. Energy and switching measurements remain null where absent.

Recovery uses frozen two-successive-target-window events, separate post-outage/degradation, counts successes and right-censored events, and preserves null latency for unrecovered events. Report conditional equal-session mean latency in windows and attempts. Always read latency alongside success/censoring, never as if failed events vanished.

Descriptive uncertainty unit is the independent simulated TEST session (n=12). Generate all 28 declared-order unordered pairs, left minus right, for PDR, target fraction, ToA, switches, zero-RX and mean reward. Report n, mean, median, sample SD (n−1), min and max. No bootstrap (seed null), p-values, significance selection or packet-level pseudo-replication.

Pareto sets/directions: PDR(max)/ToA(min); target(max)/ToA(min); PDR(max)/switches(min); zero-RX(min)/ToA(min); post-outage recovered fraction(max)/conditional latency(min)/ToA(min); target(max)/PDR(max)/zero-RX(min)/ToA(min)/switches(min). All objectives no worse within absolute tolerance 1e-12 and at least one better beyond tolerance. Exact ties/mixed trade-offs do not dominate. Missing/nonfinite objectives are rejected. Claims apply only to the named frozen aggregates.

Regimes use pooled RX/attempt and target/window counts with explicit denominators. OUTAGE stays in primary; NON_OUTAGE_DIAGNOSTIC is a separate breakdown. Sensitivities load original frozen gamma0/.5/.9, lambda.98/1/.95 and 5/10/20 representatives. UCB5/20 unavailable. No sensitivity promoted, no test-driven reselection, no final physical window/action set. Window quantization requires 5/5,9/10,18/20 successes and uses unequal window denominators.

Hypothetical switch costs 0/50/200/1000 ms per actual applied switch are added only in a separate post-processing table as `penalty*switches/attempts`. Neither reward nor ToA source is changed. No value is a measured overhead. Q diagnosis reads saved Q/visits and choices; bandit diagnosis reads alpha/beta/effective evidence and deterministic reasons. No policy execution, training or new simulator outcomes are needed.

Readiness roles require independent physical TEST, valid durable attempt/boot/session accounting and qualified PHY cost/recovery before reliability qualification. None qualifies. Recommendation-only future SHADOW is distinct from readiness for receiver data and approval for switching; Phase7 implements neither live adapter nor autonomous control.

Publication gates exact-source full-suite success (555 earlier passes, three unchanged expected archived failures and all Phase7 tests), source/artifact hashes, predeclaration/config hashes and matching five SVG input/source hashes. Metadata and artifacts determine a 24-hex content ID. Exclusive atomic writes reject overwrite differences; repeating identical inputs returns VERIFIED_EXISTING. Runtime/figure environments and commands are in manifest/report. Full raw reports and delivery receipts remain outside the immutable build to avoid timestamps changing its identity.

From the authoritative project directory in PowerShell:

```powershell
Set-Location -LiteralPath 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project'
.\Run_Phase7_Comparison_Demo.bat
.\Run_Tests.bat
```

Exact comparison reproduction sequence (PowerShell; an existing matching staging folder is safe):

```powershell
.\.venv\Scripts\python.exe -B -m Application.Comparison.publication --prepare-figures Results\Phase7_Figure_Reproduction
& 'C:\Users\Supratim Das\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -B Application\Comparison\figures.py --input Results\Phase7_Figure_Reproduction\figure_data.json --output Results\Phase7_Figure_Reproduction
.\.venv\Scripts\python.exe -B -m Application.Comparison.publication --test-report Results\Reports\phase7_tests_workspace_20261008T155852791780Z.json --figures Results\Phase7_Figure_Reproduction
```

The original creation used the same module command, the named workspace test report and the verified staging folder `work/phase7_figures_release`. Repeating returned **VERIFIED_EXISTING** for `b1e7bc2990b31fde6a970d0e`. No learner, simulator episode, RNG sampling or policy update executes in comparison publication. The publication fails closed on absent/tampered input, changed source/tests, differing immutable output or unverified figures.


Full results and interpretation: [PHASE_7_REPORT.md](../PHASE_7_REPORT.md). **STOP FOR REVIEW. Phase 8 has not started.**
