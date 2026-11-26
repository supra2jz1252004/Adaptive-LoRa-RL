> **Current checkpoint — 20 October 2026 evening:** Both FULL72 installations and original 4 MiB backups already passed; do not repeat them. All72 remain implemented. Earlier six real FULL72 #1 packets are preserved; zero complete new learning windows, five original-profile updates retained. Latest RX COM8 checks returned repeated `e0` only and stopped with zero writes; TX COM3 was not accessed. New FULL72 launcher, window-progress display, bounded invalid startup stream and 49 passing focused tests are complete. Independent ACCEPT/REJECT/HOLD/OVERRIDE control and target-only learning pass software integration tests. FULL72 commissioning0, RF-qualified0, autonomous-eligible0; automatic physical adaptation not yet verified. Current instructions and every change: `Documentation/PORTABLE_FIELD_OPERATION.md`; concise context: `Documentation/CODEX_HANDOFF_LATEST.md`; evidence: `Results/Portable_Field_20261020/verification.json`. Earlier checkpoints below are historical and their backup/installation-pending claims are superseded.

---

> **20 October 2026, RX connection fixed:** One COM12 diagnostic succeeded on SYNC #4 and restored BASE/RX/disarmed/#1 with passing radio registers. No COM3, flash, RAM helper or RF activity. Fresh full backups and actual partition compatibility remain pending; RX/TX flashes require separate approval. Practical workflow and changes: [BTECH_OPERATION.md](BTECH_OPERATION.md).

# 20 October 2026 — 72-configuration candidate completion

Current authority: [Complete changes, firmware hashes and field procedure](IMPLEMENTATION_72_CONFIGURATIONS.md).
TX COM3 / RX COM12 actually verified, both PORTABLE_V2/disarmed/#1. Real RX-only dashboard30s passed with zero writes;5 genuine updates unchanged. All72 ranked; original BASE16 unchanged, POWER1 candidate48 unchanged, new FULL72 candidate72 built but unflashed. 110 distinct Python tests,144 native cases/10224 directed pairs, both builds and launcher checks pass. RF-qualified0, autonomous eligible0; real automatic adaptation not yet verified. Fresh backups/map/installation approval and actual RF equipment evidence remain required.

Earlier entries below are historical; current detailed record is `Documentation/IMPLEMENTATION_72_CONFIGURATIONS.md`, concise handoff `Documentation/CODEX_HANDOFF_LATEST.md`, evidence `Results/Portable72_20261020/verification_manifest.json`.

---

> **20 October 2026 completion:** Resumed the interrupted report/integrity step only. Existing TX/RX builds, 78 Python tests, native checks and launcher/replay checks had already passed and were not repeated. Both original Arduino sketches/copies, six Portable V2 firmware sources, all prior live-session files and five genuine experience/update pairs verified unchanged. Final report and hash manifest are now saved in `Results/Portable16_20261019/`. No hardware access on this resumption; the USB results below were observed on 19 October. Physical counts remain 2/16 historical functional, 0 RF-qualified, 0 autonomously selectable; automatic physical adaptation remains unverified.

# Current 16-configuration implementation — 19 October 2026

**PARTIALLY READY.** 16/16 validated against the actual unchanged TX/RX radio headers in native tests; 2/16 historically functionally tested (#1/#25); 0/16 independently RF-qualified; 0 selectable for autonomous physical operation. No new RF commissioning or automatic physical switch was performed. Five genuine Portable V2 learning updates remain intact. The existing learner, firmware and evidence are preserved.

Latest USB-only diagnostic: COM11 = PORTABLE_V2 TX, boot `016a8a1c510b2073`; COM3 = PORTABLE_V2 RX, boot `faa2c5a31e678a6c`. Both disarmed/#1. One bounded 115200 8N1 session per port, at most one STATUS query each, no RF commands/reset/flash/retry; closed normally. STATUS exposes protocol identity, not installed binary SHA-256. Exact data: `Results/Portable16_20261019/usb_identity.json`.

The beginner workflow is [PORTABLE_FIELD_OPERATION.md](PORTABLE_FIELD_OPERATION.md). It supersedes earlier two-action command examples for ordinary operation. The historical commands later in this handbook remain archival evidence.

## Current envelope and dynamic eligibility

| ID | SF | BW kHz | CR | Power dBm | 60-byte airtime ms | Physical evidence |
|---:|---:|---:|---|---:|---:|---|
| 1 | 7 | 125 | 4/5 | 10 | 112.896 | Historical functional |
| 4 | 7 | 125 | 4/7 | 10 | 149.760 | Pending |
| 7 | 7 | 250 | 4/5 | 10 | 56.448 | Pending |
| 10 | 7 | 250 | 4/7 | 10 | 74.880 | Pending |
| 13 | 8 | 125 | 4/5 | 10 | 205.312 | Pending |
| 16 | 8 | 125 | 4/7 | 10 | 270.848 | Pending |
| 19 | 8 | 250 | 4/5 | 10 | 102.656 | Pending |
| 22 | 8 | 250 | 4/7 | 10 | 135.424 | Pending |
| 25 | 9 | 125 | 4/5 | 10 | 369.664 | Historical functional |
| 28 | 9 | 125 | 4/7 | 10 | 484.352 | Pending |
| 31 | 9 | 250 | 4/5 | 10 | 184.832 | Pending |
| 34 | 9 | 250 | 4/7 | 10 | 242.176 | Pending |
| 37 | 10 | 125 | 4/5 | 10 | 698.368 | Pending |
| 40 | 10 | 125 | 4/7 | 10 | 911.360 | Pending |
| 43 | 10 | 250 | 4/5 | 10 | 349.184 | Pending |
| 46 | 10 | 250 | 4/7 | 10 | 455.680 | Pending |

All 72 original IDs remain research actions. Current physical dimensions are SF/BW/CR at fixed 10 dBm, **not power adaptation**. `--allowed auto` defaults to the 16 original IDs and intersects a supplied RF scope. Normal selection additionally intersects functional evidence and current authority; every command still needs live supervisor acceptance. #1 is baseline and #25 rendezvous, not the exclusive selectable pair. Cold start chooses the cheapest available validated more-robust alternative rather than hardcoding #25.

`Application/Final/commissioning.py` adds the bounded, persistent queue to the existing `portable_live.Live` executor. `--commission` is an explicit purpose distinct from normal `--field`; a scope must separately name approved commissioning IDs and reference. Only that purpose may trial an RF-qualified but not yet functionally tested target, with a strong stable link and all independent hardware/timing gates. It never grants RF qualification or statistical support.

Each target records durable intent before its one SET; uses the existing firmware handshake; requires SYNCED, three distinct stable target packets with correct PHY/boot/epoch/transaction, then >=10 accepted receptions in complete windows. Per-target timeout is 420 seconds, start requires >=450 seconds remaining, and normal three-window source dwell applies. Failures stop; partial sessions are INCOMPLETE. A reviewed retry reference is consumed per target attempt. PASS receipts include raw prefix SHA-256 and window IDs, and are bound to equipment reference, installed-firmware reference and hashes of all six firmware source files. The live and synthetic ledgers are incompatible; tampered/missing source evidence removes dynamic eligibility before control. Previously passed valid targets are skipped across sessions. STATUS cannot independently prove the declared installed firmware reference; retain the installation verification evidence.

Scope schema adds `firmware_reference`, `commissioning_ids`, `commissioning_reference`, `commissioning_retry_ids`, `commissioning_retry_reference`. Leave commissioning/retry arrays empty for normal field-only authority. Preserve the firmware/equipment references across unchanged installations so existing receipts remain discoverable. The application requires RF qualification for baseline #1 and control #25 too. No RF qualification file was fabricated by this implementation.

## Sparse-data learning without fabricated reliability

`phy_transfer.py` extends the existing contextual bandit with a bounded PHY-neighbour prior. For at most 480 recent accepted outcomes, use weight `exp(-distance)*exp(-age/3600)`; distance contains SF (0.7 per step), log2 bandwidth ratio, coding-rate difference (0.35 per denominator step), power difference/4, scenario/context penalties, prior RSSI/SNR/PDR/burst differences and optional valid GPS proximity. The original outcome is used only once for its direct action posterior. Cross-action estimate m has total pseudo-strength q <=2, giving proposal mean `(s+1+q*m)/(n+2+q)`. These are weak predictions, not added measured trials. Uncertainty bonus, true successes/attempts, Wilson intervals, recent deterioration, >=50 attempts / 5 windows / 2 sessions and target 0.90 remain unchanged. Features are persisted in the existing additive `hybrid_context` table and cached for post-session dashboard use. Missing GPS does not become a failure. Historic replay keeps its original prediction policy; no replay duplicates enter the live store.

The existing objective/reward and cost equations below remain in force. Switch request-to-verification duration is now displayed from actual recorded timestamps, explicitly as elapsed duration **not RF airtime or joules**; actual RF control energy is still not measured. Exploration requires a strong stable link independently of RL confidence. Rejected/held proposals never create counterfactual target rewards. Lifetime history is preserved even when evidence ages out of current confidence gates.

## Changed source and validation

- New `Application/Final/commissioning.py`, `phy_transfer.py`.
- Updated `portable_live.py`: automatic 16-envelope selection, commissioning, startup/lease/identity/link gates, dynamic qualification and dashboard state.
- Updated `portable.py`, `learning.py`, `hybrid_policy.py`: persistent real feature cache, optional neighbour prior and non-hardcoded robust-rule selection. Accounting and stored genuine outcomes preserved.
- Updated `safety_supervisor.py`: explicit commissioning purpose, independently strong exploration/commissioning checks, purpose/retry/equipment provenance. Normal untested targets remain blocked.
- Updated existing `static/portable_live.html`: original-ID 16-action table, qualification/functional/statistical distinctions, lease/progress and observed switching duration.
- Added `Tests/Unit/test_portable16.py`, `Tests/Firmware/PortableNative/`; replay regression allows additive unavailable-GPS features without changing original outcomes. No firmware or original Arduino sketch modifications.

Final focused Python suite: **78 passed, zero failed**. Tests cover all 16 actions, bounded prediction without confidence inflation, persistence, normal automatic SET for newly commissioned #4, explicit commissioning authority, handshake/windows→PASS, domain separation, partial recovery/no blind retries, write-before-send evidence, disk failure, raw tampering, weak link and lease gating, plus existing Portable/hybrid/STATUS/replay regressions. Initial development failures were corrected; `python.log` is the final result.

Native tests include actual unchanged role-specific radio headers: 16 mapping/register/ToA/send cases per role (32 total), 240 directed switching-state/recovery pairs per role (480 total), corruption rejection, missed instantaneous TX-mode success, TxDone timeout/disarm and airtime/reservation bounds. Arduino/SPI/LoRa are mocked: these tests are not physical RF validation.

The actual batch launcher passed offline demo HTTP/state/CSV/JavaScript/control-token tests, all 16 table rows, all 72 ranks, 22 isolated synthetic updates, zero serial writes, offline commissioning commands and missing-scope fail-closed checks. Saved physical replay still reconstructs 42 records, 30 accepted attempts and three original updates, with recorded manual #25 application and hypothetical RL #1 held by independent safety. No new physical experiment is inferred.

Results/builds/hashes: `Results/Portable16_20261019/`. Preservation baseline: `baseline.json` and `baseline/`. Native reproducible runner: `Tests/Firmware/PortableNative/run.py`. Firmware builds are compilation only; exact installed flash/binary identity is not implied. Final build and integrity results appear in `REPORT.md` and `final_manifest.json` in that result directory.

```bat
.venv\Scripts\python.exe -B -m unittest Tests.Unit.test_portable16 Tests.Unit.test_portable Tests.Unit.test_hybrid Tests.Unit.test_portable_status Tests.Unit.test_replay_safety -q
.venv\Scripts\python.exe -B Tests\Firmware\PortableNative\run.py
```

No additional on-air operation is currently eligible. Next physical step requires the reviewed RF/equipment/firmware evidence described in the field guide, then approved nearby commissioning and automatic end-to-end verification before walking. Preserve held-out evaluation design for later publication; all existing physical data remain exploratory/historical.

---

> **19 October 2026 — exact recorded proposal evaluated offline:** Saved #25→RL-proposed #1 (`RL_EXPLORATION_PROPOSAL`) now passes through the unchanged cold-start rule and independent supervisor in replay. Rule: HOLD #25 (`HEURISTIC_HYSTERESIS`, SNR trend -1.25 dB). Supervisor: HOLD #25; no live authority, RF qualification, connection, lease or new switch allowance. Physical SET not permitted/sent. Historical manual #25 application remains distinct from hypothetical #1. Three new plus existing hybrid tests: 33 passed; full offline launcher passed. Source evidence and five real updates unchanged. Details: `Results/Replay_Safety_20261019/REPORT.md`; replay JSON/console now include `safety_evaluation`. No hardware access.

> **19 October 2026 — RX STATUS display correction:** The two latest read-only sessions each already contained 24 valid RX STATUS lines; only the dashboard confused “no DATA” with “no STATUS”. The page now shows DISARMED/config #1 as RX STATUS only without claiming RF/PHY verification. Seven new regressions plus existing Portable/hybrid tests: 54 passed. Parser, serial worker, learner, Safety Supervisor, firmware, five genuine updates and saved observations are unchanged. No hardware access during repair. Exact reproduction and COM3 read-only verification command: `Results/RX_Status_Fix_20261019/REPORT.md`. Earlier source manifests describe their original checkpoints; this small UI fix has its own hashes in `Results/RX_Status_Fix_20261019/verification.json`.

# Adaptive LoRa — hardware application handbook

**Checkpoint: 19 October 2026. Physical demonstration target: 20 October 2026.**

This is the existing portable ESP32 + SX1278 system. The Python application controls the fixed receiver; the transmitter can operate from a power bank without a laptop. Software integration is complete for a bounded, independently supervised hardware trial. **Automatic RL-controlled physical adaptation has not yet been demonstrated. No configurations currently have independent RF qualification.**

Project root: `C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project`.

## 1. What is implemented and what is proven

| Capability | Implemented | Evidence and remaining work |
|---|---|---|
| Portable TX activation, real DATA, fixed RX telemetry | Yes | Previous real packets and USB role/status checks; repeat battery/field operation under qualified RF conditions |
| #1 SF7 to #25 SF9 coordinated switch | Yes | Previous manually initiated physical switch, wire identity and register evidence; reverse direction/recovery under faults still needs controlled physical testing |
| Persistent real online contextual bandit | Yes | Five Portable V2 updates retained; earlier legacy four-update dataset separately preserved |
| All 72 catalog entries ranked by RL | Yes | Focused tests; rank is advisory, not permission to transmit |
| Independent rules and always-on supervisor | Yes | ACCEPT, REJECT, HOLD, OVERRIDE tests; no model confidence can grant RF authority |
| Automatic proposal → supervisor → SET → verification → learning | Yes, in the existing RX application | End-to-end software/mock checks; **not yet verified as autonomous physical adaptation** |
| Dashboard and one launcher | Yes | HTTP/state/CSV/JavaScript checks; real 30-second read-only RX application check |
| RF qualification | No | #1/#25 are functionally tested only; no ERP measurement, verified antenna/feed bounds or documented arrangement supplied |
| All 72 on-air settings | No | 16 fit current firmware envelope; 56 blocked; even the 16 require physical/RF qualification |
| Indoor/outdoor improvement or globally optimal configuration | Not established | Existing observations are exploratory; no invented accuracy, energy, range or improvement results |

Latest non-transmitting USB evidence identified RX **COM3**, USB serial `0001`, location `1-2.1.2`; TX **COM11**, no USB serial, location `1-1`. Both reported `PORTABLE_V2`, disarmed, config #1. These are observations for this connection, **not permanent COM assignments**. Re-identify after reconnecting.

## 2. Architecture and source map

```text
Portable battery TX: actual DATA + counters + boot/epoch/config + optional GPS
    → SX1278 RF link → fixed RX: RSSI/SNR + RX register readback + serial CRC
    → PortableEngine: parse, validate, censor uncertain intervals, close 10-attempt windows
    → existing persistent Learner: rank all 72 actions
    + independent cold_start: advise from measured recent link conditions
    → independent Safety Supervisor: ACCEPT / REJECT / HOLD / OVERRIDE
    → Live command executor: bounded, authorized SET only
    → existing Portable V2 handshake on BOTH radios
    → SYNCED + 3 distinct target DATA packets + matching PHY/boot/epoch/transaction
    → verified new applied configuration → subsequent real windows → persistent update
```

The learner has no serial handle. The supervisor imports no learner or serial transport. Its evidence is immutable, copied from collector-validated history rather than the learner's mutable records. Both dashboard manual changes and automatic changes pass its gates immediately before a command. Rejected proposals never become applied actions or counterfactual training observations; real measurements at the unchanged configuration may continue to train that configuration.

| File, relative to project root | Responsibility / this checkpoint |
|---|---|
| `Start_Legacy_Live.bat` | Existing launcher, unchanged; put `--rx-only` first to select Portable V2 |
| `Application/Final/portable.py` | Existing parser/accounting extended with past-signal features, immutable safety history and additive `hybrid_context` records |
| `Application/Final/learning.py` | Existing persistence/update/choose retained; new 72-action uncertainty/cost proposal API |
| `Application/Final/hybrid_policy.py` | New measured-feature extraction and separate heuristic cold-start policy |
| `Application/Final/safety_supervisor.py` | New pure safety decisions and checked equipment qualification scope |
| `Application/Final/portable_live.py` | Existing serial worker, independent decision pipeline, guarded automatic/manual execution, expiry handling, demo/replay CLI |
| `Application/Final/hybrid_demo.py` | Isolated synthetic end-to-end demonstration and read-only replay into a separate store |
| `Application/Final/static/portable_live.html` | Existing dashboard extended with proposal, rule, supervisor, actual config, features, qualification and 72-action ranking |
| `Tests/Unit/test_hybrid.py`, `Tests/Unit/test_portable.py` | New hybrid regressions and existing portable/control regressions |
| `Application/Final/store.py` | Existing atomic, hashed, domain-separated persistence; unchanged |
| `Firmware/WirelessConfig_Portable_2/` | Existing working Portable V2 firmware; **unchanged during hybrid integration** |

The final correction permits an independently safe rule override when RL proposes staying at the current configuration. It does not bypass dwell, qualification, stale-data or link-collapse checks.

## 3. Hardware, firmware and electrical connections

Exact sketches:

```text
C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_2\TX\Transmitter_Portable\Transmitter_Portable.ino
C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_2\RX\Receiver_Portable\Receiver_Portable.ino
```

Each sketch directory has its own `PortableRadio.h` and `PortableProtocol.h`. Keep the RX diagnostic header separate from the TX header.

| ESP32 signal | Connection |
|---|---|
| GPIO18 / GPIO19 / GPIO23 | SX1278 SCK / MISO / MOSI |
| GPIO5 / GPIO14 / GPIO26 | SX1278 NSS / RESET / DIO0 |
| 3.3 V and GND | SX1278 supply and common ground; preserve verified wiring |
| TX GPIO16 / GPIO17 | GPS UART2 RX / TX, 9600 baud; connect corresponding GPS TX / RX |
| USB serial | 115200 baud, 8N1, RX-only application needs only receiver USB |
| BOOT/GPIO0 | TX local activation/disarm after normal boot; not EN/reset |

Frequency is 433,920,000 Hz, sync word 0x12, explicit header, CRC enabled, preamble 8, normal IQ. DATA/control use 10 dBm settings. Both radios start disarmed at #1. A normal-boot TX **BOOT hold for at least 3 seconds, then release** starts a 1,800-second lease; repeat to disarm. Holding BOOT during EN/reset enters the bootloader instead. TX USB need not remain attached to the host; use a suitable stable power bank supply. GPS absence is `gps_valid=false`, not fabricated coordinates or a packet loss.

There is no need to flash for this host-only hybrid update. Fresh builds use ESP32 Dev Module, 4 MB, Default SPIFFS, ESP32 core 3.3.11. These compiler options do not themselves verify installed flash layout. Any future installation must identify the board, preserve its working firmware/settings, check actual partition offsets/layout and verify the exact selected binary after separately authorized flashing. No app-only or merged-image compatibility is inferred from these builds.

### Preserved radio corrections

1. RX initialization: `LoRa.begin(433920000)` succeeded and version 0x42 read 0x12, but OP_MODE was 0x81 (standby). Keep `LoRa.receive(); regWrite(0x01, 0x85); delay(2);` before strict readback. The analogous correction exists in TX. RX logs all nine register checks, including expected/mask/actual/PASS/FAIL; no check was removed.
2. Asynchronous transmit completion: `if(!entered||!done)` falsely rejected a completed transmission because the instantaneous mode sample missed TX. Keep `if(!done)` with the existing TxDone timeout, airtime reservation and disarm-on-failure. It fixed TX premature disarm and RX `CFG_FAILED` in the prior physical session.
3. LDRO: the installed LoRa 0.8.0 library was not edited. The existing firmware locally writes the LDRO bit from exact symbol duration >16 ms and checks it. This is a source-level correction, not physical qualification of SF11/12; those configurations remain blocked.
4. Uploaded artifact mismatch: prior operator `verify-flash` found a stale/wrong binary despite an upload reporting a successful write. The latest intended application binary must be identified explicitly; preserve digest checks and role verification.

### Existing switching and recovery protocol

Packed 60-byte frames contain pair/version identifiers, TX/RX boot identities, sequence, attempt counter, epoch, transaction, active/target configuration, flags, GPS and CRC32. CRC detects corruption; it is not cryptographic authentication. The fixed pair ID and boot/transaction checks are intended for this controlled academic pair, not a secure multi-tenant deployment.

RX sends CFG on control profile #25 following DATA. TX READY, RX COMMIT, TX DONE, target DATA, RX CONFIRM and TX ACCEPT establish the target; target KEEP maintains rendezvous. Duplicate proposals/commits are idempotent and do not advance epochs twice. Firmware allows at most two CFG and two CONFIRM attempts and four switches per lease; the host limit can be lower. **No blind host retry or reconnect** follows a failed transaction.

Host verification requires matching transaction, newer epoch, same TX boot, RX peer identity, `SYNCED`, and at least three distinct stable target frames with matching RX registers. A logged request is not proof of application. RX reports local registers; TX flags attest its firmware checks. This is the available wire/register evidence, not an independent RF spectrum measurement.

On a timeout/failure, RX returns to passive baseline #1 and locks control. TX returns to baseline when KEEP/confirmation expires (up to 90 seconds); RX link timeout is 60 seconds. Recovery is bounded, but cannot restore reception outside radio range or with failed power. Stopping RX does **not** necessarily stop TX transmissions: stop the portable TX locally or remove its power when ending a test. TX lease is a separate upper limit.

## 4. Real observations, learning and independent safety

### Accounting and provenance

The Portable V2 receiver-only denominator is inferred from received TX counter anchors. A later consistent frame closes a ten-attempt interval. Leading unobserved time, serial gaps, reboots, epoch/config changes, transition/verification packets and unclosed trailing tails are censored. Duplicates are retained but not double-counted. Bounded malformed lines/chunks retain raw evidence; uncertain intervals do not train. Total RX records, accepted denominator and learner updates are different quantities.

This does not independently observe every TX completion or prove that every inferred missing packet was an over-air loss. No packets/anchor means unknown delivery evidence, not an invented 0% or 100% PDR. A gap may prevent a window from closing. The previous paired legacy experiment has its separate stronger TX/RX alignment evidence; never merge denominators or count a replay as a new trial.

### Persistent contextual bandit

The model remains `constrained-contextual-cost-1`. This is a contextual bandit with persistent action outcomes, not a new Q-learning design. All IDs 1–72 are represented in the Portable engine's action set. State retains scenario + previous closed PDR bin + trailing-burst bin. Recent measured RSSI/SNR, trend, prior PDR/burst, actual configuration and GPS-valid state enrich proposal features and safety decisions; the code does not claim to have learned a calibrated RSSI-to-success model.

For each action/context, retain the newest 30 windows within 3,600 seconds. With successes s and attempts n, posterior mean is `(s+1)/(n+2)` and optimism bonus is `sqrt(2*ln(total_attempts+2)/(n+2))`. The optimism score is **not a probability**. Existing update reward is `observed_PDR - 0.90`; recorded cost is theoretical airtime per delivered payload. Proposed utility subtracts `.05*(packet_airtime_ms + switch_amortization_ms)/1000`, `.02*relative_RF_output_airtime/1000` and a heuristic low-margin penalty. Relative RF output proxy is `airtime_ms * 10^((power_dBm-10)/10)`, **not electrical joules**. Switch cost is an estimated six control-frame airtimes amortized over 30 payloads; actual retries/KEEP energy are not measured by that proxy.

Reliability-backed action selection retains **PDR target 0.90; at least 50 attempts, 5 windows and 2 sessions in context; Wilson 95% lower bound >=0.90; freshness and recent-deterioration checks**. Correlated packets and environment drift limit binomial interpretation; two sessions are an additional guard, not proof of independence. Minimum action dwell is 3 windows; supported cost changes require 10% improvement after switching overhead. Explicit exploration is considered at every sixth dwell window, within the qualified/operator scope. An exploratory trial is not declared statistically reliable.

All 72 ranks appear in the dashboard. The operator scope limits which proposal can be executed; current default is the 16-ID envelope intersected with RF, functional and operator gates (see current section above). A high rank cannot qualify a radio setting. Old observations remain persistent even after they age out of active evidence. Replays cannot multiply evidence IDs or sessions.

### Cold start and Safety Supervisor

Signals use EWMA alpha 0.35 over at most eight stable RX samples. SNR trend compares last three with first three when six samples exist. SNR reference values for SF7..12 are -7.5, -10, -12.5, -15, -17.5, -20 dB. These and the RSSI -110 dBm warning are **tunable engineering heuristics**, not measured sensitivity thresholds.

Rules prefer the cheapest available tested more robust PHY when PDR <0.90, loss burst >=2, SNR margin <3 dB, falling SNR >3 dB or low RSSI; #25 remains a historical demonstration, not a hardcoded rule target. Strong stable PDR >=0.99, margin >=10 dB and no burst can suggest a cheaper PHY. No valid measurements means HOLD.

The supervisor independently checks catalog, firmware envelope, qualified/functionally tested/operator IDs, source configuration and boot match, fresh packet <=36 s, RX status <=12 s, continuous valid PHY evidence, connected/armed state, remaining session >=155 s, startup budget wait >=60 s, inter-switch >=90 s, minimum dwell, switch bound, pending/failed state, control budget and link condition. It recomputes reliability from collector-owned observations. A reduction in SF/redundancy/power or an increase in bandwidth needs a strong stable link; degradation blocks that reduction. PDR <0.5 or margin <-3 causes HOLD and inspection rather than a blind rescue transmission.

ACCEPT authorizes a checked target, REJECT has no applied target, HOLD retains current operation, and OVERRIDE substitutes an independently checked rule target. Overrides pass the same physical/source/timing/target gates. The supervisor remains active with a mature model. The rule can override a stay-put proposal as well as an unsafe alternative. A failed or rejected request never creates fictitious target rewards.

## 5. Launch commands and dashboard

Use Windows **CMD** for these quoted batch commands (PowerShell needs `&` before the quoted path). Existing environment: Python 3.13.5, pyserial 3.5, standard-library HTTP/SQLite; no new heavy dependencies. The launcher selects the project `.venv` automatically. Default dashboard is `http://127.0.0.1:8766/`.

**Offline integrated demo, safe to run now; no serial access:**

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --hybrid-demo
```

This creates an isolated synthetic store. It demonstrates an actual bandit-generated exploratory #25 proposal and a deliberately injected unsafe test proposal, independent decisions, synthetic switch verification and 22 persisted synthetic updates. The unsafe injected proposal is labelled a test fixture, not model output. Add `--exit-after-sample --no-browser` to run and exit without serving the dashboard.

**Replay previously recorded real switching evidence, no hardware/new experiment:**

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --hybrid-replay "C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Runtime\LegacyLive\portable-v2\live\sessions\20261019T132741-b76f75f295"
```

The replay report reconstructs 42 receiver records, 30/30 accepted counter attempts, three original updates and the recorded manual switch. It keeps original experience/session IDs in a separate replay store and never feeds duplicates into the live model.

**Read-only actual receiver application:**

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --seconds 300 --scenario indoor
```

Select the presently verified RX port, then type the requested `READ <port>` confirmation. It opens once at 115200 8N1, sends zero commands, closes after the bound and does not automatically reconnect. USB drivers can still pulse/reset on open/close despite pre-open inactive DTR/RTS. If TX is disarmed there should be STATUS but no RF packets; this is not an application failure. Portable RX emits STATUS every five seconds, so the old legacy `CONFIG_STATUS` query workflow is unnecessary here. Never select the TX port based solely on a historical number.

The UI distinguishes actual config, RL recommendation, rule advice, independent supervisor outcome/reasons, received records, accepted attempts/PDR/Wilson bounds, current and persistent updates, estimated cost and switch verification. It displays 72 catalog actions, 16 firmware-envelope actions, functionally tested #1/#25 and RF-qualified IDs (currently none). HTTP control requires a session token; the service binds localhost. An explicit UI reconnection creates a new **read-only** session; control authority never carries over.

## 6. RF qualification and practical route to the physical demo

User clarification supersedes earlier labels: professor/project approval and successful packet exchange do **not** establish RF compliance. Current authority covers software, replay, compilation and non-transmitting USB diagnostics. **Do not initiate new RF transmissions until the operating conditions are verified.** Firmware flashing, destructive changes or expansion outside qualified scope require separate authorization.

The Indian 2022 short-range-device rules list 433.05–434.79 MHz, 10 mW ERP, duty cycle <=10% and EN 300 220 requirements for the relevant entry. ERP is radiated power referenced to a half-wave dipole. Source: [Department of Telecommunications, G.S.R. 347(E), 9 May 2022](https://www.dot.gov.in/static/uploads/2025/07/84f33f09e137fa81930f44bcd5f2d238.pdf). Equipment conformity and applicable operating conditions still need verification; a software scope file is not a legal exemption or RF measurement.

Smallest practical qualification checklist for both DATA and bidirectional control:

1. Physically recheck attached 433 MHz antennas, unchanged wiring and stable power; record module, antenna and feed/attenuator part numbers.
2. Obtain a measured ERP upper bound or a documented conservative transmitter-output/tolerance + antenna-gain - feed-loss calculation. Include uncertainty. In dB units: `ERP_dBm = conducted_power_dBm + antenna_gain_dBi - 2.15 - feed_loss_dB`. Check both radios because RX transmits control frames.
3. Verify actual frequency/occupied bandwidth, relevant emissions/equipment requirements and cumulative DATA + control + retry airtime. Keep a record tied to the exact firmware/equipment. Alternatively obtain an applicable documented university RF test arrangement with its conditions; a faculty project approval alone is insufficient.
4. Confirm safe shutdown and the portable TX lease/physical disarm method before an approved test. No assumed measured energy or antenna gain.

Firmware's existing conditional example assumes PA tolerance <=2 dB, antenna <=2.15 dBi and total feed attenuation >=3 dB, implying <=9 dBm ERP at a nominal 10 dBm setting. **None of these equipment bounds has been established for this pair.** A suitable documented attenuator/feed and antenna may support that calculation, subject to actual equipment verification. Do not treat a code assertion as a measurement.

Firmware uses a cumulative 5% refill airtime budget, initially empty, capped at 3 seconds credit. DATA opportunities are every 12 seconds but can be deferred to retain handshake reserve. All sendFrame calls charge a conservative reservation, including controls/retries. Stored credit allows bursts; a rolling hour is bounded by 183 seconds under the modeled bucket, not exactly 5% in every arbitrary short interval. Firmware accounting and theoretical ToA are useful controls, not a substitute for RF qualification.

### Qualification record consumed by the application

Only after evidence is reviewed, create a LIVE `RF_SCOPE_1` JSON record with the fields below. This intentionally incomplete example **cannot authorize hardware**:

```json
{
  "version": "RF_SCOPE_1", "domain": "LIVE", "verified": false,
  "frequency_hz": 433920000,
  "erp_upper_dbm": null, "duty_cycle_upper_fraction": null,
  "expires_utc": null, "antenna_check_utc": null,
  "equipment_reference": "", "antenna_feed_reference": "", "qualification_reference": "",
  "qualified_ids": [], "functionally_tested_ids": [1, 25]
}
```

Dates must be UTC Unix seconds. A recent physical antenna check is required within one hour; expiry must cover the complete session. The file records verified conditions and evidence references, never fills missing measurements with assumptions. CLI validation rejects missing/expired/unverified/out-of-envelope records before opening a controlled serial session; SYNTHETIC files cannot authorize real hardware. Expiry stops further ARM/SET. A healthy armed session sends one DISARM on stop; a broken connection is not retried.

### Bounded hardware-in-the-loop sequence, after RF conditions are verified

1. **Identity and passive readiness.** Attach/recheck antennas and power. Close Serial Monitor/Plotter. Use current metadata plus genuine `STATUS,PORTABLE_V2,RX/TX` to identify roles; leave TX disarmed. Only RX USB goes to the application. No BOOT/EN reset or flash is needed for this software update.
2. **Functional baseline and supervised retest.** Run the command below without `--auto --explore`, using the actual RX port, real qualification file/reference and `--max-switches 2`. After explicit activation conditions are met, power the portable TX normally, hold BOOT for >=3 seconds and release. Confirm actual #1 data and closed windows. After at least three accepted dwell windows, click one supervised #25 change once. Require the full verification state and subsequent target learning windows. If link evidence permits the robustness reduction, make a separately intended #25→#1 change after at least three target dwell windows. If held/rejected, inspect the reason; do not force it. Stop on the first failed transaction. A 1,500-second session is a bound, not a promised completion time.
3. **Automatic trial.** In a fresh session, enable `--auto --explore --max-switches 1`. Allow the real learner to propose and supervisor to evaluate. Record pre-action evidence and rejection/HOLD reasons before any accepted switch. An exploratory trial may become due at six accepted dwell windows (~12 minutes at nominal cadence, longer if deferred/lost), so a 120-second run is insufficient. A cold-start override can occur earlier after safe minimum dwell. The controller is allowed to HOLD throughout; do not manufacture a demonstration by disabling a gate.
4. **Verification and learning.** Require `VERIFIED_FROM_RX_WIRE_AND_REGISTERS`, matching target config/epoch/transaction and three distinct packets. Then obtain at least one accepted ten-attempt window at the new actual configuration. Confirm its experience and update persisted. To demonstrate rejected/overridden RL behavior on real data, retain a genuine logged decision and verify there was no SET for its rejected target; do not inject fake physical observations or expand RF scope. A synthetic adversarial rejection remains useful but is not a physical trial result.
5. **Portable corridor/outdoor tests.** Only after the controlled trial passes, run bounded indoor and outdoor sessions under the verified arrangement. RX remains at the laptop; carry battery TX within the monitored route. Retain scenario, path/time notes, actual GPS-valid status, antenna orientation, firmware/source versions and failures. Repeat sessions for context-specific evidence; retain fixed-profile/rule comparisons and separate training from later evaluation. No guaranteed field range or learned optimum is asserted.

Future controlled command template, **not authorized for RF execution now**:

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --rx <verified_RX_COM> --seconds 1500 --scenario indoor --controls-approved --rf-scope "<reviewed actual RF arrangement reference>" --qualification-file "<verified_scope.json>" --allowed 1,25 --max-switches 1 --auto --explore
```

The console requires `READ <port>` and `ARM <port>`. Scope covers one open/read/close, one RX ARM, at most the selected SET bound, firmware's bounded handshakes/KEEP and one healthy-stop DISARM. TX local activation is a separate physical RF action and must be within the approved conditions. There are no flash or bootloader operations. Never enter the placeholder strings as supposed evidence.

**Failure recovery:** stop the host, preserve its session, stop TX using the normal-boot local hold/release gesture or power removal. Do not blindly resend SET or reconnect. Confirm both return to baseline/disarmed; investigate before another approved run. Passive timeout recovery is implemented but loss-of-control physical recovery still needs verification. Do not press BOOT while resetting, swap firmware headers or erase both devices to solve a host problem.

### Enabling the remaining configurations without changing the learner

The catalog and scorer already include 72. For each additional candidate, record actual radio/module/antenna conditions, register readbacks (including LDRO), frame/ToA/duty behavior, RF bounds, stable packet counts, switch-out/switch-back and failure recovery under a separately approved commissioning test. Save that evidence under a new session ID. After it passes, add its ID and supporting reference to the reviewed functional/RF scope and explicit operator allowlist. Scope eligibility does not grant statistical reliability; the model must learn real outcomes.

The other 14 firmware-envelope settings now use the automatic, separately authorized --commission workflow described above. Normal field supervision refuses an unverified target; explicit commissioning authority permits its bounded strong-link trial after RF qualification. Do not mark them functionally tested merely to get past that guard. The remaining 56 need a reviewed firmware envelope change and independently verified RF/PHY conditions (higher power and/or SF11/12), compilation, separately authorized installation and commissioning before scope activation. Current software deliberately cannot enable those by editing JSON alone. This is a staged qualification path, not a new research phase or an assertion that every catalog entry can be operated legally on the present equipment.

## 7. Evidence, reproducibility and dataset dictionary

Genuine portable live store: `Runtime/LegacyLive/portable-v2/live/learner.sqlite3`. It retains five experiences/five updates; no original updates were overwritten. `experiences` and `updates` contain canonical JSON bodies and SHA-256; uniqueness prevents duplicate experience ingestion. `audit` contains proposals/rules/safety/requests/errors, while `portable_packets` retains observations. New `hybrid_context` stores features available before each window with experience ID/source hash; prior rows are not backfilled with invented features. Existing model checkpoints retain their original core format; the additive feature table is not included in that old checkpoint format, so retain raw sessions and database as well.

| Evidence | Content / interpretation |
|---|---|
| `metadata.json` | Domain, scenario, session ID, 72 IDs, parameters, counter-accounting caveat |
| `chunks.jsonl` / `raw.jsonl` | Received bytes, UTC timestamps, SHA-256; malformed data retained |
| `observations.csv` | Timestamp/session, RX/TX boot, packet sequence, epoch, attempt counter, config/SF/BW/CR/power, GPS flag/coordinates/satellites, RSSI dBm, SNR dB, PHY/stable flags, raw 60-byte payload |
| `experiences` | Applied action, prior context, 10 attempts, received count, trailing burst, closure timestamp, completeness/censor flags, source/coverage provenance |
| `updates` | Actual action updated, observed PDR, reward, estimated cost, version/time; never an unobserved rejected target |
| `hybrid_context` | Pre-window measured-feature snapshot, experience ID and digest |
| `audit` | Decision trail including `RL_PROPOSAL`, `RULE_ADVICE`, `SAFETY_DECISION`, `APPLIED_REQUEST`, `SWITCH_VERIFIED`, `LEARNING_UPDATE` |
| `result.json`, `checkpoints/` | Closed-session summary and restorable core model/experiences |

`qualified=true` in an accepted learning experience means valid attributable measurement for learning; **it does not mean RF qualification**. The separate scope and metadata flag distinguish that. Timestamps are host UTC receipt times, not synchronized radio propagation timestamps. Replay keeps original IDs and cannot become another independent session.

Real portable sessions:

| Session ID | RX records | Accepted counter attempts | New updates | Meaning |
|---|---:|---:|---:|---|
| `20261019T125010-7e805bba9f` | 11 | 10/10 | 1 | Previous physical baseline |
| `20261019T130915-a84296b4c0` | 15 | 10/10 | 1 | Previous physical run; switch failed CFG_FAILED |
| `20261019T132741-b76f75f295` | 42 | 30/30 | 3 | Previous successful **manual** #1→#25 switch, epoch 2, transaction 4068869056 |
| `20261019T144116-641dc0dbfa` | 0 | No closed denominator | 0 | This checkpoint's 30-second read-only USB check, RX disarmed #1, zero writes |

The earlier successful-switch screenshot showing 22 records/one update was an intermediate view; the saved final session has 42/three. Historical legacy session `legacy-20261017T112123-914d364188bf` separately contains 60 TX completions, 60 RX records, 40/40 paired closed attempts and four updates. Keep these evidence domains distinct. The original 1,752-row dataset remains exploratory/historical, and seven tiny quarantined runs/provenance remain preserved; no historical files were relabelled as formal evaluation.

Current reproducible check outputs are in `Results/Hybrid_20261019/`. Source preservation is `Documentation/History/Before_Hybrid_20261019T142308/sha256.json`. Original working WirelessConfig fallback is `Firmware/Known_Working_20261016/`; those legacy settings (433.000 MHz and 17 dBm control) are **not the present RF candidate** and must not be blindly reactivated. Full source/build/check hashes are in `Results/Hybrid_20261019/final_manifest.json`.

### Earlier hybrid checkpoint verification (superseded by current results above)

- **70 focused Python tests passed, zero failed**, including strict parser/accounting, action ranking, immutable independent evidence, no counterfactual learning, RF gating, stale status, supervisor rules/override/hysteresis, persistence and synthetic full pipeline. Command from project root: `.venv\Scripts\python.exe -B -m unittest Tests.Unit.test_hybrid Tests.Unit.test_portable FinalTests.test_final.LearningTests FinalTests.test_final.StoreTests -v`.
- Both unchanged firmware sketches compile. RX uses 290,608 bytes program / 22,412 bytes globals; TX 288,852 / 22,716. Build directories: `Results/Hybrid_20261019/Build_RX` and `Build_TX`. Compilation is not flashing or actual partition verification.
- Full launcher offline HTTP/state/CSV/JavaScript/token checks passed: 72 ranks, 22 explicitly synthetic updates, zero serial writes. New correction additionally covered by final regression and end-to-end demo test.
- Saved real-session replay reconstructs 42 records, 30/30 and three updates in a separate store; source raw SHA-256 unchanged. No new physical trial is claimed.
- Current USB identity diagnostic used at most one STATUS query per board; both replied disarmed #1. Separate actual RX application check ran 30 seconds and closed normally, zero writes, zero packets/new updates, five persisted updates. No ARM, SET, reset, flash or new RF transmission was initiated in this checkpoint.

Compiler command pattern (PowerShell, compilation only; substitute RX or TX sketch/build directory):

```powershell
& 'C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe' compile --config-file 'C:\Users\Supratim Das\.arduinoIDE\arduino-cli.yaml' --fqbn 'esp32:esp32:esp32:FlashSize=4M,PartitionScheme=default' --build-path 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Results\Hybrid_20261019\Build_RX' 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_2\RX\Receiver_Portable'
```

Environment: Windows, Python 3.13.5, pyserial 3.5, ESP32 core 3.3.11, LoRa 0.8.0, TinyGPSPlus 1.0.3. No installed Arduino library was silently patched. Preserve all artifacts with their source/version manifest; do not treat rebuilt binary hashes as hashes of what is currently installed unless independently verified.

## 8. Historical debugging commands and recovery reference

The following block is copied from the user-supplied historical master prompt. It documents what the operator reported doing on 19 October; it is **not current authorization**, not a script to rerun, and uses stale cache paths/COM identities. Earlier RF-scope text was only an operator description; the latest clarification explicitly withdraws any inference of independent RF qualification. Current controlled launcher also requires a verified equipment file.

```bat
python -c "import serial,time; s=serial.Serial('COM3',115200,timeout=5); time.sleep(2); s.reset_input_buffer(); s.write(b'STATUS\n'); print(s.read(300).decode(errors='replace')); s.close()"
```

```bat
python -u -c "import serial,time; s=serial.Serial('COM11',115200,timeout=0.5); time.sleep(3); s.reset_input_buffer(); print('NOW hold BOOT for 3 seconds and release',flush=True); t=time.monotonic(); exec('while time.monotonic()-t<45:\n x=s.readline()\n if x:print(x.decode(errors=\"replace\").strip(),flush=True)'); s.write(b'STATUS\n'); time.sleep(1); print('FINAL STATUS:',repr(s.read(300))); s.close()"
```

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --seconds 300 --scenario indoor
# Prompt: Receiver COM port -> COM3
# Prompt: Type READ COM3 to approve -> READ COM3
# Dashboard: http://127.0.0.1:8766/
```

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --rx COM3 --seconds 900 --scenario indoor --controls-approved --rf-scope "433.920MHz config 1 and 25 authorized test" --allowed 1,25 --max-switches 1
# Prompt: READ COM3
# Prompt: ARM COM3
# Operator: hold TX BOOT 3 sec and RELEASE; wait for live packets / readiness
# UI: choose config #25, click "Send one approved change" ONCE
# Await actual SYNCED event + >=3 matching stable target packets + register verification
# Success: VERIFIED_FROM_RX_WIRE_AND_REGISTERS; switch was MANUAL, not RL automatic.
```

```bat
"C:\Users\Supratim Das\AppData\Local\Arduino15\packages\esp32\tools\esptool_py\5.3.1\esptool.exe" --chip esp32 --port COM11 --baud 115200 verify-flash 0x10000 "C:\Users\Supratim Das\AppData\Local\arduino\sketches\D209F4987E2A168E55D6C92BF8FA89E3\Transmitter_Portable.ino.bin"
"C:\Users\Supratim Das\AppData\Local\Arduino15\packages\esp32\tools\esptool_py\5.3.1\esptool.exe" --chip esp32 --port COM11 --baud 115200 write-flash 0x10000 "C:\Users\Supratim Das\AppData\Local\arduino\sketches\D209F4987E2A168E55D6C92BF8FA89E3\Transmitter_Portable.ino.bin"
# Equivalent RX `verify-flash` on COM3 using the currently compiled Receiver_Portable.ino.bin.
```

The historical `0x10000` application offset applied to that operator's chosen build/layout. It is not an instruction to flash the present board without checking partitions. `Hash of data verified` during a write and a separate `verify-flash` against the intended binary answer different questions. Keep raw logs of both. Never use a historical cache hash/path as a current build identity.

Troubleshooting: `INIT_FAILED` requires reading the RX diagnostic checks rather than disabling verification. `TX_FAILED` requires TxDone/timeout and budget investigation, not restoring the faulty instantaneous-mode rule. Wrong-role STATUS means inspect selected sketch/device; do not infer a board fault. Missing packets with valid disarmed STATUS is expected. A rejected switch needs its stated cause resolved, not repeated SET. Corrupt/incompatible store: preserve it and restore a verified checkpoint into a **new path**; do not overwrite canonical evidence. Software rollback can restore selected source files from the verified pre-hybrid backup after preserving current state, but must not be used to bypass today's RF restrictions. Firmware rollback remains separately authorized and board-specific; never erase/overwrite both boards simultaneously.

## 9. Full 72-action catalog and qualification status

ID formula: `1 + 12*(SF-7) + 6*(BW==250) + 3*(CR==7) + power_index`, where power index is 0/1/2 for 10/14/17 dBm. Coding-rate entries are denominators 5 or 7 (4/5 or 4/7). Airtimes below are theoretical for the actual 60-byte Portable frame. Every row is represented in RL. “Envelope” is only the firmware mask, not RF permission. Functional evidence covers #1 and #25; **RF-qualified is No for every row at this checkpoint**.

| ID | SF | BW kHz | CR | Power dBm | 60-byte ToA ms | Envelope | Functional | RF-qualified |
|---:|---:|---:|---|---:|---:|---|---|---|
| 1 | 7 | 125 | 4/5 | 10 | 112.896 | Yes | Tested | No |
| 2 | 7 | 125 | 4/5 | 14 | 112.896 | Blocked | Pending | No |
| 3 | 7 | 125 | 4/5 | 17 | 112.896 | Blocked | Pending | No |
| 4 | 7 | 125 | 4/7 | 10 | 149.760 | Yes | Pending | No |
| 5 | 7 | 125 | 4/7 | 14 | 149.760 | Blocked | Pending | No |
| 6 | 7 | 125 | 4/7 | 17 | 149.760 | Blocked | Pending | No |
| 7 | 7 | 250 | 4/5 | 10 | 56.448 | Yes | Pending | No |
| 8 | 7 | 250 | 4/5 | 14 | 56.448 | Blocked | Pending | No |
| 9 | 7 | 250 | 4/5 | 17 | 56.448 | Blocked | Pending | No |
| 10 | 7 | 250 | 4/7 | 10 | 74.880 | Yes | Pending | No |
| 11 | 7 | 250 | 4/7 | 14 | 74.880 | Blocked | Pending | No |
| 12 | 7 | 250 | 4/7 | 17 | 74.880 | Blocked | Pending | No |
| 13 | 8 | 125 | 4/5 | 10 | 205.312 | Yes | Pending | No |
| 14 | 8 | 125 | 4/5 | 14 | 205.312 | Blocked | Pending | No |
| 15 | 8 | 125 | 4/5 | 17 | 205.312 | Blocked | Pending | No |
| 16 | 8 | 125 | 4/7 | 10 | 270.848 | Yes | Pending | No |
| 17 | 8 | 125 | 4/7 | 14 | 270.848 | Blocked | Pending | No |
| 18 | 8 | 125 | 4/7 | 17 | 270.848 | Blocked | Pending | No |
| 19 | 8 | 250 | 4/5 | 10 | 102.656 | Yes | Pending | No |
| 20 | 8 | 250 | 4/5 | 14 | 102.656 | Blocked | Pending | No |
| 21 | 8 | 250 | 4/5 | 17 | 102.656 | Blocked | Pending | No |
| 22 | 8 | 250 | 4/7 | 10 | 135.424 | Yes | Pending | No |
| 23 | 8 | 250 | 4/7 | 14 | 135.424 | Blocked | Pending | No |
| 24 | 8 | 250 | 4/7 | 17 | 135.424 | Blocked | Pending | No |
| 25 | 9 | 125 | 4/5 | 10 | 369.664 | Yes | Tested | No |
| 26 | 9 | 125 | 4/5 | 14 | 369.664 | Blocked | Pending | No |
| 27 | 9 | 125 | 4/5 | 17 | 369.664 | Blocked | Pending | No |
| 28 | 9 | 125 | 4/7 | 10 | 484.352 | Yes | Pending | No |
| 29 | 9 | 125 | 4/7 | 14 | 484.352 | Blocked | Pending | No |
| 30 | 9 | 125 | 4/7 | 17 | 484.352 | Blocked | Pending | No |
| 31 | 9 | 250 | 4/5 | 10 | 184.832 | Yes | Pending | No |
| 32 | 9 | 250 | 4/5 | 14 | 184.832 | Blocked | Pending | No |
| 33 | 9 | 250 | 4/5 | 17 | 184.832 | Blocked | Pending | No |
| 34 | 9 | 250 | 4/7 | 10 | 242.176 | Yes | Pending | No |
| 35 | 9 | 250 | 4/7 | 14 | 242.176 | Blocked | Pending | No |
| 36 | 9 | 250 | 4/7 | 17 | 242.176 | Blocked | Pending | No |
| 37 | 10 | 125 | 4/5 | 10 | 698.368 | Yes | Pending | No |
| 38 | 10 | 125 | 4/5 | 14 | 698.368 | Blocked | Pending | No |
| 39 | 10 | 125 | 4/5 | 17 | 698.368 | Blocked | Pending | No |
| 40 | 10 | 125 | 4/7 | 10 | 911.360 | Yes | Pending | No |
| 41 | 10 | 125 | 4/7 | 14 | 911.360 | Blocked | Pending | No |
| 42 | 10 | 125 | 4/7 | 17 | 911.360 | Blocked | Pending | No |
| 43 | 10 | 250 | 4/5 | 10 | 349.184 | Yes | Pending | No |
| 44 | 10 | 250 | 4/5 | 14 | 349.184 | Blocked | Pending | No |
| 45 | 10 | 250 | 4/5 | 17 | 349.184 | Blocked | Pending | No |
| 46 | 10 | 250 | 4/7 | 10 | 455.680 | Yes | Pending | No |
| 47 | 10 | 250 | 4/7 | 14 | 455.680 | Blocked | Pending | No |
| 48 | 10 | 250 | 4/7 | 17 | 455.680 | Blocked | Pending | No |
| 49 | 11 | 125 | 4/5 | 10 | 1478.656 | Blocked | Pending | No |
| 50 | 11 | 125 | 4/5 | 14 | 1478.656 | Blocked | Pending | No |
| 51 | 11 | 125 | 4/5 | 17 | 1478.656 | Blocked | Pending | No |
| 52 | 11 | 125 | 4/7 | 10 | 1937.408 | Blocked | Pending | No |
| 53 | 11 | 125 | 4/7 | 14 | 1937.408 | Blocked | Pending | No |
| 54 | 11 | 125 | 4/7 | 17 | 1937.408 | Blocked | Pending | No |
| 55 | 11 | 250 | 4/5 | 10 | 616.448 | Blocked | Pending | No |
| 56 | 11 | 250 | 4/5 | 14 | 616.448 | Blocked | Pending | No |
| 57 | 11 | 250 | 4/5 | 17 | 616.448 | Blocked | Pending | No |
| 58 | 11 | 250 | 4/7 | 10 | 796.672 | Blocked | Pending | No |
| 59 | 11 | 250 | 4/7 | 14 | 796.672 | Blocked | Pending | No |
| 60 | 11 | 250 | 4/7 | 17 | 796.672 | Blocked | Pending | No |
| 61 | 12 | 125 | 4/5 | 10 | 2629.632 | Blocked | Pending | No |
| 62 | 12 | 125 | 4/5 | 14 | 2629.632 | Blocked | Pending | No |
| 63 | 12 | 125 | 4/5 | 17 | 2629.632 | Blocked | Pending | No |
| 64 | 12 | 125 | 4/7 | 10 | 3416.064 | Blocked | Pending | No |
| 65 | 12 | 125 | 4/7 | 14 | 3416.064 | Blocked | Pending | No |
| 66 | 12 | 125 | 4/7 | 17 | 3416.064 | Blocked | Pending | No |
| 67 | 12 | 250 | 4/5 | 10 | 1314.816 | Blocked | Pending | No |
| 68 | 12 | 250 | 4/5 | 14 | 1314.816 | Blocked | Pending | No |
| 69 | 12 | 250 | 4/5 | 17 | 1314.816 | Blocked | Pending | No |
| 70 | 12 | 250 | 4/7 | 10 | 1708.032 | Blocked | Pending | No |
| 71 | 12 | 250 | 4/7 | 14 | 1708.032 | Blocked | Pending | No |
| 72 | 12 | 250 | 4/7 | 17 | 1708.032 | Blocked | Pending | No |

Remaining deliverable: qualify operating conditions, then execute the bounded physical procedure and preserve real automatic acceptance/rejection/override, actual target verification, subsequent learning and indoor/outdoor results. This handbook does not convert software tests or historical manual switching into that missing physical result.
