# Phase 4 environment contract — 0.4.0

Offline only. No serial transport import exists in Application/Environment, Replay or Simulation. No policy, fitting or training is performed.

## Architecture and APIs

`Phase2Archive(root)` verifies the pinned Phase2 manifest, every listed artifact/source, the pinned Phase3 manifest/artifacts and its source inputs; decodes using existing Phase2 schemas; checks clean/evidence agreement, chronological attempt conservation and segment/config/location identity. Failed hashes stop loading. No Raw reparsing or old publication writes.

`ObservedReplay(archive, run_id, session_id=None, size=10, reward=None)` accepts only historical evidence. `RecordedReplay(..., domain='SIMULATED')` can inspect the separate old Phase1 mock capture; it still cannot fabricate counterfactual outcomes. `SimulatedEnvironment(seed=42, size=10, schedule=..., assumptions=..., reward=...)` generates explicitly synthetic outcomes for any canonical action.

Replay reset/current_state/observed_action/get_window/step_observed/get_provenance/iter_evidence APIs separate decision state from retrospective audits. get_window includes identity/target/configuration, no next outcome. A step returns state_before, observed action, outcome, attempt records, modeled cost, reward and state_after. Requesting a different action returns UNSUPPORTED_COUNTERFACTUAL and does not move the cursor. Invalid catalog IDs raise ValueError. Segment transitions return BOUNDARY, no outcome, until advance_boundary resets history. END_OF_RUN is repeatable; run/session transitions require a new environment. All returned data are copies; external edits cannot change the archive.

Full Phase2 encounter order is retained, never sorted by packet ID across resets. Audit iter_evidence retains every marker and pilot row in source order; window stepping is a separate decision view of the unchanged Phase2 windows. Runs with no windows still have evidence/provenance. Full audit metadata can contain retrospective information and MUST NOT become algorithm features.

## State schema 4.0

| Field | Definition |
|---|---|
| state_version, provenance, source_window_id | Explicit schema/mode and last completed window identity |
| recent_pdr, received_count, attempted_count | Received / admitted recorded attempts in last closed window; null PDR initially |
| recent_loss_fraction | Recorded missed / recorded attempts; excludes unknown intervals |
| window_trailing_loss_burst, recent_maximum_loss_burst | Consecutive recorded misses in latest window |
| current_loss_burst | Consecutive recorded misses carried across adjacent windows of the same safe segment |
| rssi, snr | Received-only mean, median, minimum, count, missing flag and missing fraction across recorded attempts |
| previous_pdr, previous_loss_fraction | Prior completed window, null until available |
| trends | Deltas between the two most recently completed windows: PDR, loss fraction, mean RSSI, mean SNR |
| age_since_last_reception_s, age_status | Synthetic clock age where supported; historical null, not extrapolated using nominal cadence |
| current_action | Canonical catalog ID and SF/BW/CR/TX power; no final24 mask |
| reliability_confidence | NOT_ESTABLISHED; a short window is not statistical proof |

Empty histories and no-reception windows retain null signals. Unknown markers are not attempts. Partial windows stay partial in outcome metadata; they are descriptive past evidence but receive no reward. State clears at each Phase2 safe segment boundary. Floor/place, lineage, quarantine, quality, physical boot assertions, sessions and splits stay audit metadata, not required state features.

## Action/cost/reward versions

Action schema `legacy72-v1`: catalog_id, sf, bandwidth_khz, coding_rate_denominator, coding_rate, tx_power_dbm, catalog_version. Catalog unchanged. full72 canonical; provisional_original24 and provisional_bw_cr24 preserve the two proposals. No final RL selection.

Reward4.0, configurable `RewardConfig`: target=.90, shortfall_multiplier=4, payload_bytes=32, weights(airtime,energy,switching)=(1,0,0). r=1-c when p>=target, otherwise r=-1-4*((target-p)/target)-c. All required values finite and cost bounded[0,1]. Reliable outcomes rank above unreliable outcomes regardless of allowed cost; cheaper reliable outcomes rank higher.

Application/PHY/airtime.calculate and Phy.catalog are reused exactly, with explicit header/CRC/preamble8/required-LDRO. Fixed assumed32-byte payload gives a normalization bound equal to maximum theoretical airtime across all72 configurations; changing payload recomputes that catalog bound, never using data rows. This is a cost scenario, not reconstruction of unknown historical wire length. Default airtime-only weights avoid hidden assumptions about unavailable current/switch costs.

Application/PHY/cost.nominal_current/transmit_energy/rf_output_mw are reused. 10/14dBm electrical current and energy remain null;17dBm uses only existing3.3V/90mA DATASHEET_TYPICAL_ESTIMATE/RADIO_TX_ONLY with unvalidated transfer to real modules. Energy normalization bound=maximum modeled airtime*3.3*.09. Configured RF milliwatts are not battery power. Switching is null unless an explicit normalized hypothetical input is supplied. Positive weight on an unknown component yields unknown cost, with no silent weight redistribution. The conceptual .45/.45/.10 mix is supported, but cannot produce a number with missing required inputs.

Admission is conservative: censored, unknown, partial, undefined-PDR or required-unknown-cost outcomes yield null reward with a reason. All659 historical windows are censored, hence zero scalar historical rewards. A recorded-attempt PDR is still displayed descriptively. Defined synthetic windows receive SIMULATED rewards. Reward is not a reliability certificate, safety gate or trained policy.

## Simulator 4.0

No fitting, external dataset, interpolation or train/test optimization. Independent Bernoulli attempts; successful packets only get independent Gaussian signal draws. Baseline probability/RSSI mean/SNR mean:

| Regime | p | RSSI dBm | SNR dB |
|---|---:|---:|---:|
| STRONG | .98 | -65 | 10 |
| MODERATE | .75 | -98 | 4 |
| WEAK | .40 | -117 | -5 |
| VERY_WEAK | .10 | -126 | -12 |
| OUTAGE | 0 | -140 | -20 |
| RECOVERY | .90 | -85 | 7 |

OUTAGE always has p=0. Otherwise clip p=base+.035*(SF-7)+.006*(power-10)+.02*(CRden-5)-.04*(BW==250) to[.01,.995]. These gains are arbitrary transparent software scenarios, not calibration or reliable action rankings. RSSI mean additionally shifts by power-10; sigma3dB; SNR sigma1.5dB. Signals clipped to parser ranges[-164,91] and[-32,31.75]. Failed attempts have null signals. Virtual completion epochs are separated by max(2s,theoretical_ToA+.450s), an explicit synthetic schedule, not measured wall time.

Default seed42 and three windows each in STRONG→MODERATE→WEAK→VERY_WEAK→OUTAGE→RECOVERY. Configuration/phase4.json prescribes [1,3,37] repeatedly for API demonstration only. No selection logic, optimization, benchmark score or algorithm winner. 18windows each for5/10/20 =90/180/360 simulated attempts in separate artifacts. Scenario parameters, schedule, seed and action tape are saved. Python3.13.5 defines the pinned random implementation. No future regime enters state. All events, windows, state, costs and rewards carry SIMULATED.

## Leakage and reproducibility

Past-only state; no cross-segment history; no future outcome in decision metadata. Full retrospective provenance has a separate audit interface. All45 original run/session/day/route group entries remain UNASSIGNED in a hashed split manifest. No random row split; no fitting; no normalizers learned from test/future material.

Immutable build `908ddd4dc0c315fa6734c059` pins Phase2`751911d125205c47d1037d26`, Phase3`95d8560778d151706a53d106`, exact source/input hashes, settings/versions/seeds/window sizes, grouped split metadata, normalized bounds, tests and environment. Each artifact has a hash; existing identical builds are verified/reused and differing bytes are never overwritten. Interrupted incomplete builds fail closed, needing manual inspection; there is no destructive cleanup command.

Canonical root-relative commands are stored in the manifest. Actual test executable/cwd/argv are in timestamped Results/Reports/phase4_tests_*.json. Source changes require a fresh passing report. Platform/environment changes can create a different content-addressed build. .venv stays isolated, Python3.13.5/pip25.1.1/pySerial3.5; no new dependency.

## Known limits and review gate

Historical data covers one day and only catalog IDs1–5, has inferred losses, censored physical denominators and unknown boot/attempt coverage; it is exploratory only. Historical reception age and rewards deliberately unavailable. Payload size is assumed for costs. Simulator ignores calibrated propagation, interference correlation, collision/duty-cycle/channel occupancy and production recovery/control timing. No physical validity or long-range reliability claim follows from its outcomes. Prior limited physical LDRO/register and30-packet diagnostic evidence remains accepted; production recovery/attempt durability and energy/current measurements remain later work. Stop after Phase4; no Phase5/6 algorithm implemented.
