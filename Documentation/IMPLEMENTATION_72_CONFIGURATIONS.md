> **Current checkpoint — 20 October 2026 evening:** Both FULL72 installations and original 4 MiB backups already passed; do not repeat them. All72 remain implemented. Earlier six real FULL72 #1 packets are preserved; zero complete new learning windows, five original-profile updates retained. Latest RX COM8 checks returned repeated `e0` only and stopped with zero writes; TX COM3 was not accessed. New FULL72 launcher, window-progress display, bounded invalid startup stream and 49 passing focused tests are complete. Independent ACCEPT/REJECT/HOLD/OVERRIDE control and target-only learning pass software integration tests. FULL72 commissioning0, RF-qualified0, autonomous-eligible0; automatic physical adaptation not yet verified. Current instructions and every change: `Documentation/PORTABLE_FIELD_OPERATION.md`; concise context: `Documentation/CODEX_HANDOFF_LATEST.md`; evidence: `Results/Portable_Field_20261020/verification.json`. Earlier checkpoints below are historical and their backup/installation-pending claims are superseded.

---

# Adaptive LoRa: 72-configuration implementation and field handover

**20 October 2026 — implemented and tested offline; expanded firmware NOT installed; RF commissioning NOT authorized by evidence.**

This is an extension of the existing hardware application, persistent contextual bandit and Portable V2 protocol. It is not a new simulation project. The current working boards remain unchanged. Implementation, synthetic tests, historical hardware results and new USB observations are distinguished below.

## 1. What works and what is still pending

| Item | Actual state |
|---|---|
| Current TX | COM3, `PORTABLE_V2`, disarmed, configuration #1, boot `065b379470c81a93` |
| Current RX | COM12, `PORTABLE_V2`, disarmed, configuration #1, boot `513ca695f27fc90e` |
| Current binary identity | STATUS identifies protocol/profile, role and boot; it does not report a firmware SHA-256 |
| Original catalog | All 72 original IDs retained: SF7–12 × BW125/250 × CR4/5,4/7 × 10/14/17 dBm |
| Installed firmware capability | 16 configurations, fixed 10 dBm; 2 historically functional (#1/#25) |
| Existing power candidate | 48 configurations, unflashed; retained unchanged |
| New full candidate | 72 software-supported configurations, both sketches compile; **0 physical validations on this profile** |
| RF qualification / autonomous physical eligibility | **0 / 0** on current evidence |
| Historical genuine Portable learning | **5 experiences and 5 updates preserved**; original manual #1→#25 evidence retained |
| New USB dashboard test | Actual RX STATUS displayed, 30-second read session, zero serial writes, zero new learning updates |
| Automatic real-hardware adaptation | **Not yet verified**. No new RF transmissions, ARM, SET, firmware writes or intentional resets were executed |

Port assignments are not permanent. Re-identify after reconnection; never infer a role from the number or USB serial alone.

## 2. Architecture and the independent decision check

Portable TX on a power bank → real DATA and GPS, when available → fixed RX register readback and RSSI/SNR → USB at 115200 8N1 → `PortableEngine` counter-anchored windows → persistent contextual bandit → independent Safety Supervisor → approved RX SET → existing two-radio handshake → SYNCED plus three distinct target packets/register agreement → further real windows and updates.

The existing learner ranks every catalog entry. It retains contextual delivery statistics, bounded neighbouring-PHY priors, uncertainty-aware proposals and airtime/RF-output cost proxies. A predicted margin, optimism score or neighbour prior is not measured target reliability. The statistical gate remains at least 50 attempts, 5 windows, 2 sessions, Wilson lower bound >=0.90, with a one-hour freshness horizon. No confidence thresholds were relaxed.

The cold-start rule can recommend a physically allowed more-robust PHY or power on deteriorating links, and a cheaper option under stable strong measurements. It does not issue commands itself. The supervisor remains active permanently, even after extensive training:

- **ACCEPT:** target satisfies independent current physical, RF, source, timing, functional and relevant evidence checks.
- **REJECT:** proposal violates a target restriction; no corresponding SET or imaginary target reward.
- **HOLD:** scope, identity, fresh measurements, dwell, lease or safe link conditions are insufficient; remain at the observed configuration.
- **OVERRIDE:** a separately evaluated rule target passes the same applicable physical gates; the rejected RL target is never called applied.

Before each SET, the executor rechecks the decision under its lock and records the intent. It separates recommended, requested, and wire-verified configurations. A stopped session and a pending commissioning transaction cannot be replaced by competing UI/automatic requests.

**Security boundary:** this is an independent operational safety check, not cryptographic radio authentication. P2 CRC, pair IDs, boot IDs, counters and transactions detect corruption/mismatches; they do not defeat a malicious RF forger. The localhost dashboard uses its existing session token. Qualification records must come from a trusted reviewed process; a JSON flag is not a certificate or measurement.

## 3. Exact changes in this completion

| File/group | Change and reason |
|---|---|
| `Application/Final/profiles.py` | Added distinct `PORTABLE_V2_FULL72`, separate source folder and pair ID `0x56495434`. BASE remains 16, POWER1 remains 48. |
| `Firmware/WirelessConfig_Portable_72_Candidate/TX/Transmitter_Portable/Transmitter_Portable.ino` | Separate TX derivative; original pins/GPS/handshake retained. Local activation uses a bounded 3600-second lease. Failed startup apply disarms. |
| `Firmware/WirelessConfig_Portable_72_Candidate/RX/Receiver_Portable/Receiver_Portable.ino` | Separate RX derivative; same commands and handshake. Cadence-aware stale-packet, SET, pending, confirm and link deadlines. ARM refuses failed radio initialization. |
| Candidate `PortableProtocol.h` in both folders | All 72 original IDs; distinct pair identity; 5-second capped airtime credit with unchanged 5% refill and empty start; derived packet/recovery timing for slow SF11/SF12. |
| Candidate `PortableRadio.h` in both folders | Distinct FULL72 STATUS identity and shared reservation calculation. Preserves pins, frequency, register validation and existing diagnostics. |
| `Application/Final/timing.py` | Central host cadence, freshness, verification, commissioning and lease bounds matched against actual candidate C++ calculations. |
| `Application/Final/portable.py` | Profile-specific 72 capability display and switch verification timeout. Raw parsing, CRC, counter accounting, censoring and real-action updates preserved. |
| `Application/Final/portable_live.py` | FULL72 CLI integration, profile-aware leases/timeouts, expected quiet periods, baseline bootstrap, live dashboard capability/lease fields. Actual RX-only collector/launcher remains the same application. |
| `Application/Final/commissioning.py` | Profile-aware collection timeout; no blind retry. Added observation-only baseline receipt for a new installation, so it cannot borrow old firmware's baseline PASS. |
| `Application/Final/hybrid_policy.py` | Fixed power-only cold-start choices: equal-airtime higher power is a possible robustness increase; cost includes the existing relative RF-power proxy. |
| `Application/Final/safety_supervisor.py` | Candidate-specific ERP references and elapsed-time gates; independently recomputed cost hysteresis now recognizes power-only savings. Evidence requirements unchanged. Fixed-10-dBm hysteresis is algebraically unchanged. |
| `Application/Final/static/portable_live.html` | Reports actual profile lease instead of a hardcoded 30 minutes; dynamic 16/48/72 capability display retained. |
| `Tests/Unit/test_full72.py` | 17 focused regressions for full catalog, parser/readback, RF rejection, no fabricated outcomes, baseline commissioning, slow-target switching and persistence, power-only safety and dashboard. |
| `Tests/Firmware/PortableNative/run_full72.py` | Reproducible native checks against actual candidate headers, including all IDs, directed state-machine pairs, airtime feasibility, LDRO and host/C++ timeout parity. |

Earlier 20 October work now included in this documented delivery: the distinct unflashed POWER1 profile, separate candidate stores, per-power ERP gates; commissioning ownership of the switch queue; transaction-bound PASS; non-reusable retry references; stop-before-SET; bounded missing-RX-STATUS handling; truthful error and synthetic-time labels. Original 16-configuration firmware and working sketches were not edited.

Exact before copies, changed-source patch, all six new source hashes, binary hashes, logs and evidence integrity results: `Results/Portable72_20261020/`. `source_changes.patch` records changes to pre-existing text files; new source files are listed and hashed in the manifest. Earlier changes have their preserved `Results/Adaptive_20261020/baseline/` copies.

## 4. Why SF11/SF12 needed timing changes

At SF12/BW125/CR4/7, a theoretical 60-byte frame takes 3416.064 ms. Reservation plus two control frames needs 4615.932 ms, exceeding the old 3000-ms credit cap: merely allowing the ID would cause permanent deferral. FULL72 raises only its cap to 5000 ms, keeps the same 5% refill, charges transmissions before sending, and starts with zero credit. No radio timing or compliance measurements are claimed.

The scheduler still checks 12-second opportunities. The host and candidate derive conservative bounds from DATA reservation plus two fixed-profile control reservations. The longest expected gap bound is 96 seconds. RX packet freshness, link timeout, TX recovery and verification/collection timeouts follow the selected/source PHY rather than assuming 12-second packets. Maximum TX recovery bound is 396 seconds; no host hopping/retry was added.

Normal configuration #1/#25 behavior and the original firmware are unchanged. The FULL72 local lease is at most one hour; a practical controlled session is 3300 seconds and still needs scope expiry and a recent antenna check covering the entire session. Software budget bounds do not independently certify radiated duty or emissions.

Slow settings cannot produce fast training. At a 5% reservation rate, the slowest configurations may not accumulate the unchanged 50-attempt/5-window evidence requirement within the one-hour freshness horizon. They remain undertrained; functional commissioning, a justified heuristic fallback and explicitly bounded exploration must not be called evidence-backed RL convergence. Do not widen confidence/freshness rules simply to make a demonstration pass.

## 5. Commissioning a new installation without invented evidence

FULL72 uses a separate persistent database/commissioning identity. It retains the old five updates at their original location but does not relabel them as measurements of new candidate firmware. New FULL72 updates persist across later FULL72 sessions.

1. Only after reviewed RF scope and verified matching installation, start a bounded commissioning session near the receiver.
2. Startup #1 initially has no inherited functional PASS. With explicit #1 commissioning authority, actual matching status, stable PHY packets and a complete accepted window of >=10 receptions establish an **observed baseline** receipt. This sends no SET and claims no switch.
3. For other targets, record STARTED before the one SET, then use the existing CFG/READY/COMMIT/DONE/CONFIRM/ACCEPT/KEEP protocol. Require SYNCED, three distinct target DATA packets and correct registers/boots/epoch/transaction, followed by >=10 accepted target receptions in complete windows.
4. Record PASS, FAIL or INCOMPLETE with raw hashes and observation provenance. Only PASS grants functional eligibility; it never grants RF approval or statistical confidence.
5. Continue across bounded sessions, skipping valid passed targets. Review any failure before a fresh explicit retry reference. Do not repeatedly run the same failed request.

There are at most four requested switches per firmware lease. Long-PHY targets can need most of a session. All 72 will not be commissioned in one short demonstration. Normal `--field` selects from the qualified and functionally validated subset, while continuing to rank the full 72.

## 6. Exact files, build and installation boundary

TX sketch:
`C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_72_Candidate\TX\Transmitter_Portable\Transmitter_Portable.ino`

RX sketch:
`C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_72_Candidate\RX\Receiver_Portable\Receiver_Portable.ino`

Each sketch must remain with its matching `PortableProtocol.h` and `PortableRadio.h`. Do not mix BASE, POWER1 or FULL72 header files. Matching FULL72 peers use pair `0x56495434`; they deliberately reject old pairs. The original known-working pair remains in `Firmware/WirelessConfig_Portable_2/`.

Arduino compilation used ESP32 core 3.3.11, LoRa 0.8.0 and TinyGPSPlus 1.0.3; FQBN `esp32:esp32:esp32:FlashSize=4M,PartitionScheme=default`. TX compiled to 289068 program bytes / 22716 global bytes; RX to 290880 / 22412. These build selections **do not establish the connected boards' existing partition layout**.

In Arduino IDE, open the exact candidate sketch and keep the sibling headers. For the reproduced build select ESP32 Dev Module, 4 MB flash, default partition scheme and the libraries above; compare against the actual board and flash backup before uploading. Compile is safe offline. **Do not click Upload yet.** No upload, erase or merged-image command has been executed or authorized by this report.

The built TX/RX partition binaries match, and both application images fit the compiled app partition:

| Partition | Compiled offset | Bytes |
|---|---:|---:|
| nvs | 0x9000 | 20480 |
| otadata | 0xe000 | 8192 |
| app0 | 0x10000 | 1310720 |
| app1 | 0x150000 | 1310720 |
| spiffs | 0x290000 | 1441792 |
| coredump | 0x3f0000 | 65536 |

Actual installed partitions/NVS remain unverified in this turn. Before installation, obtain fresh per-board backup/verification authority, preserve the complete flash/settings and verify the real map. Then obtain installation authority separately and install/verify RX first, TX second, preserving one unchanged board at a time. Do not reuse obsolete backup approvals. Use verified images and verify-flash readback under that specific authorization; never infer installed hashes from STATUS.

| Application binary | File bytes | SHA-256 |
|---|---:|---|
| Results\Portable72_20261020\Build_TX\Transmitter_Portable.ino.bin | 289216 | `e69a13bc07f020c6a753d9cc189441d61ef5566e0cd8939e4dce60251442d8bb` |
| Results\Portable72_20261020\Build_RX\Receiver_Portable.ino.bin | 291024 | `fdf7381080b7b5c13b6ad2b5ef2e8ae6d45c31eb5c21a2096332928ef1b4bae1` |

Bootloader, partition, boot-app and merged-image hashes are recorded in `verification_manifest.json`. Their existence is not permission to overwrite NVS or the complete flash.

## 7. Hardware and field operation

Preserved connections: SX1278 SPI SCK18/MISO19/MOSI23, NSS5, RESET14, DIO0 GPIO26, common ground and the existing 3.3 V arrangements. TX GPS UART RX16/TX17 at 9600; USB 115200 8N1. Do not rewire from this document if the actual known-working arrangement differs: compare first. The historical RX `regWrite(0x01,0x85)` and TX-completion `if(!done)` fixes and local exact LDRO correction remain intact; installed Arduino libraries were not modified.

The existing one launcher is `Start_Legacy_Live.bat`. From Command Prompt:

```bat
cd /d "C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project"
Start_Legacy_Live.bat --rx-only --rx COM12 --seconds 120 --scenario usb-status-only
```

This command matches the currently installed BASE receiver, prompts `READ COM12`, and sends no serial commands. Dashboard: `http://127.0.0.1:8766/`. TX need not be plugged into the laptop. While TX is disarmed, STATUS with zero DATA/updates is correct.

Safe offline inspection of the new candidate:

```bat
Start_Legacy_Live.bat --rx-only --firmware-profile PORTABLE_V2_FULL72 --commission-plan
```

It lists all 72 and currently blocks all physical actions. It opens no COM port.

**After matching candidate installation AND reviewed RF qualification**, the controlled command shapes are:

```bat
Start_Legacy_Live.bat --rx-only --firmware-profile PORTABLE_V2_FULL72 --rx COM12 --seconds 3300 --scenario indoor-laboratory --commission --qualification-file "C:\path\to\reviewed_scope.json" --rf-scope "ACTUAL REVIEWED TEST REFERENCE" --max-switches 2
Start_Legacy_Live.bat --rx-only --firmware-profile PORTABLE_V2_FULL72 --rx COM12 --seconds 3300 --scenario corridor --field --qualification-file "C:\path\to\reviewed_scope.json" --rf-scope "ACTUAL REVIEWED FIELD REFERENCE" --max-switches 2
```

Placeholders are not authorization. Confirm the actual RX port, close Serial Monitor/Plotter, check antennas/power, and keep the laptop awake. Read the READ/ARM prompts. Start nearby for commissioning; walk only after required recovery and selection tests pass.

Power-bank TX: normal boot starts disarmed. After authorized RF setup, release BOOT, hold it for >=3 seconds and release to activate the bounded local lease. **Never hold BOOT through EN/reset for this operation.** RX remains on the laptop; no permanent TX USB connection is required. Standalone activation and persistent online learning are implemented, but FULL72 power-bank behavior still needs real hardware validation.

STOP/Ctrl+C disarms a healthy controlled RX and closes USB. It does not instantly stop a remote TX. Disarm TX locally with the normal BOOT hold/release, or remove its power. On failed switching, disconnect, reboot or sleep, preserve logs; no blind retry or automatic reconnection. A timeout is not proof of successful physical recovery.

## 8. RF gate: what is missing, specifically

No applicable equipment/antenna/feed report or reviewed RF scope was found. Faculty approval and old successful packets are not qualification. The existing project gate uses 433.920 MHz, ERP <=10 dBm and duty <=10%; the candidate's 5% charged-airtime implementation is only one part of the evidence.

The official 2022 DoT rule lists 433.05–434.79 MHz with a 10 mW ERP, <=10% duty option and EN 300 220 conditions. Source: [DoT G.S.R.347(E)](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf), still listed in the [DoT rules index](https://eservices.dot.gov.in/act-and-rules?page=0), checked 20 October 2026. Applicable equipment/type-approval and operating conditions also require review.

Smallest practical next step: obtain actual module/antenna part numbers or purchase links, maximum antenna gain, and applicable output/conformity documentation from the supplier. Use documented conservative ERP bounds for each enabled setting; a documented passive feed may conservatively be assigned zero loss. No lab or professional engineer is required for software, USB diagnostics, backups or disarmed installation. Supplier evidence may support RF operation; if insufficient, identify the exact missing bound or equipment requirement. A lab is an optional way to resolve evidence gaps, not a blanket project prerequisite. See [practical B.Tech operation](BTECH_OPERATION.md).

The 14/17-dBm register settings are not automatically within a 10-mW ERP limit. Verified attenuation/antenna conditions or another applicable authorized arrangement may be required. Restrict live selection to whatever is actually covered; all other entries remain in the optimizer but blocked.

Only real reviewed evidence may populate `RF_SCOPE_1`: matching `firmware_profile`, installation/equipment/antenna/qualification references, finite bounds, expiry, recent antenna check, qualified and operator IDs, baseline/control coverage, commissioning IDs/reference, and per-power `power_erp_upper_dbm`. Include #1 and control #25. No usable scope file or invented qualification was generated.

## 9. Tests and evidence

- **110 distinct Python tests passed:** 93 existing relevant tests, plus 17 FULL72 regressions. After the final power-cost change, the affected 47-test set passed; after the small lease-label change, 8 UI/status tests passed.
- One initial test invocation referenced the new test file before it had been created due to a script working-directory error. That import error is preserved in `python.log`; the corrected FULL72 tests passed. No unresolved product-test failure.
- **144 actual-header radio cases** (72 per role) and **10224 directed protocol/recovery state-machine pairs** (5112 per role) passed with mocks. Host airtime/register/timing values match candidate C++. This is offline validation, not hardware timing or RF certification.
- Both candidate Arduino builds passed. No flashing.
- Actual batch launcher `--commission-plan` returned 72 blocked entries without hardware access.
- Actual installed-RX dashboard session completed for 30 seconds: profile BASE, disarmed #1, zero serial writes, 5 persistent updates, zero new updates. HTTP state, HTML, CSV and page refresh checked.
- Each board's identity query opened once, sent one STATUS, closed in about 1.2 seconds. No retries, intentional reset, ARM or SET.
- Existing firmware and historical session-file hashes and the exact genuine five experience/update pairs were verified unchanged. The database file itself changed through normal audit/checkpoint writes from the new read-only session; all five original experience/update bodies and SHA-256 values match the saved baseline, and SQLite integrity is OK. Tests use temporary SYNTHETIC stores; they never train the physical database.

Logs, snapshots, compiled artifacts and integrity results are under `Results/Portable72_20261020/`. The original 1752-row exploratory dataset and quarantined runs were not touched or reclassified. Continue saving raw serial bytes, identity, requested/verified actions, censored intervals, accepted windows, decisions and equipment references. Reserve separate held-out trials before claiming comparative performance or publication-grade evaluation.

## 10. Remaining real validation, in order

1. Fresh backup/map verification and authorized RX-then-TX candidate installation, with independent readback and passive STATUS checks.
2. Reviewed RF/equipment scope; no new transmission before this exists.
3. Nearby baseline reception, one controlled switch and deliberate link-loss/recovery observation.
4. Progressive actual functional commissioning of the covered IDs.
5. Real RL proposal → independent decision → physical application → packet/register verification → persistent update. Demonstrate a rejected/overridden target without sending its SET or assigning imagined outcomes.
6. Bounded power-bank corridor/outdoor walks in the approved area; validate GPS missing/fix handling, laptop sleep/disconnection, lease expiry and local TX stop. Collect real data; report incomplete trials honestly.

The software and candidate builds are ready for these approval checkpoints. The installed pair has not become a physically verified 72-configuration autonomous system merely because the offline tests passed.

## Appendix: original IDs and candidate theoretical cadence

The interval is a conservative software scheduling bound, not an observed packet latency. Power changes do not change LoRa airtime but do change the separate relative RF-output cost proxy and qualification requirements.

| ID | SF | BW kHz | CR | dBm setting | 60-byte airtime ms | Gap bound s |
|---:|---:|---:|---|---:|---:|---:|
| 1 | 7 | 125 | 4/5 | 10 | 112.896 | 24 |
| 2 | 7 | 125 | 4/5 | 14 | 112.896 | 24 |
| 3 | 7 | 125 | 4/5 | 17 | 112.896 | 24 |
| 4 | 7 | 125 | 4/7 | 10 | 149.760 | 24 |
| 5 | 7 | 125 | 4/7 | 14 | 149.760 | 24 |
| 6 | 7 | 125 | 4/7 | 17 | 149.760 | 24 |
| 7 | 7 | 250 | 4/5 | 10 | 56.448 | 24 |
| 8 | 7 | 250 | 4/5 | 14 | 56.448 | 24 |
| 9 | 7 | 250 | 4/5 | 17 | 56.448 | 24 |
| 10 | 7 | 250 | 4/7 | 10 | 74.880 | 24 |
| 11 | 7 | 250 | 4/7 | 14 | 74.880 | 24 |
| 12 | 7 | 250 | 4/7 | 17 | 74.880 | 24 |
| 13 | 8 | 125 | 4/5 | 10 | 205.312 | 24 |
| 14 | 8 | 125 | 4/5 | 14 | 205.312 | 24 |
| 15 | 8 | 125 | 4/5 | 17 | 205.312 | 24 |
| 16 | 8 | 125 | 4/7 | 10 | 270.848 | 24 |
| 17 | 8 | 125 | 4/7 | 14 | 270.848 | 24 |
| 18 | 8 | 125 | 4/7 | 17 | 270.848 | 24 |
| 19 | 8 | 250 | 4/5 | 10 | 102.656 | 24 |
| 20 | 8 | 250 | 4/5 | 14 | 102.656 | 24 |
| 21 | 8 | 250 | 4/5 | 17 | 102.656 | 24 |
| 22 | 8 | 250 | 4/7 | 10 | 135.424 | 24 |
| 23 | 8 | 250 | 4/7 | 14 | 135.424 | 24 |
| 24 | 8 | 250 | 4/7 | 17 | 135.424 | 24 |
| 25 | 9 | 125 | 4/5 | 10 | 369.664 | 36 |
| 26 | 9 | 125 | 4/5 | 14 | 369.664 | 36 |
| 27 | 9 | 125 | 4/5 | 17 | 369.664 | 36 |
| 28 | 9 | 125 | 4/7 | 10 | 484.352 | 36 |
| 29 | 9 | 125 | 4/7 | 14 | 484.352 | 36 |
| 30 | 9 | 125 | 4/7 | 17 | 484.352 | 36 |
| 31 | 9 | 250 | 4/5 | 10 | 184.832 | 24 |
| 32 | 9 | 250 | 4/5 | 14 | 184.832 | 24 |
| 33 | 9 | 250 | 4/5 | 17 | 184.832 | 24 |
| 34 | 9 | 250 | 4/7 | 10 | 242.176 | 24 |
| 35 | 9 | 250 | 4/7 | 14 | 242.176 | 24 |
| 36 | 9 | 250 | 4/7 | 17 | 242.176 | 24 |
| 37 | 10 | 125 | 4/5 | 10 | 698.368 | 36 |
| 38 | 10 | 125 | 4/5 | 14 | 698.368 | 36 |
| 39 | 10 | 125 | 4/5 | 17 | 698.368 | 36 |
| 40 | 10 | 125 | 4/7 | 10 | 911.360 | 48 |
| 41 | 10 | 125 | 4/7 | 14 | 911.360 | 48 |
| 42 | 10 | 125 | 4/7 | 17 | 911.360 | 48 |
| 43 | 10 | 250 | 4/5 | 10 | 349.184 | 36 |
| 44 | 10 | 250 | 4/5 | 14 | 349.184 | 36 |
| 45 | 10 | 250 | 4/5 | 17 | 349.184 | 36 |
| 46 | 10 | 250 | 4/7 | 10 | 455.680 | 36 |
| 47 | 10 | 250 | 4/7 | 14 | 455.680 | 36 |
| 48 | 10 | 250 | 4/7 | 17 | 455.680 | 36 |
| 49 | 11 | 125 | 4/5 | 10 | 1478.656 | 60 |
| 50 | 11 | 125 | 4/5 | 14 | 1478.656 | 60 |
| 51 | 11 | 125 | 4/5 | 17 | 1478.656 | 60 |
| 52 | 11 | 125 | 4/7 | 10 | 1937.408 | 60 |
| 53 | 11 | 125 | 4/7 | 14 | 1937.408 | 60 |
| 54 | 11 | 125 | 4/7 | 17 | 1937.408 | 60 |
| 55 | 11 | 250 | 4/5 | 10 | 616.448 | 36 |
| 56 | 11 | 250 | 4/5 | 14 | 616.448 | 36 |
| 57 | 11 | 250 | 4/5 | 17 | 616.448 | 36 |
| 58 | 11 | 250 | 4/7 | 10 | 796.672 | 36 |
| 59 | 11 | 250 | 4/7 | 14 | 796.672 | 36 |
| 60 | 11 | 250 | 4/7 | 17 | 796.672 | 36 |
| 61 | 12 | 125 | 4/5 | 10 | 2629.632 | 84 |
| 62 | 12 | 125 | 4/5 | 14 | 2629.632 | 84 |
| 63 | 12 | 125 | 4/5 | 17 | 2629.632 | 84 |
| 64 | 12 | 125 | 4/7 | 10 | 3416.064 | 96 |
| 65 | 12 | 125 | 4/7 | 14 | 3416.064 | 96 |
| 66 | 12 | 125 | 4/7 | 17 | 3416.064 | 96 |
| 67 | 12 | 250 | 4/5 | 10 | 1314.816 | 48 |
| 68 | 12 | 250 | 4/5 | 14 | 1314.816 | 48 |
| 69 | 12 | 250 | 4/5 | 17 | 1314.816 | 48 |
| 70 | 12 | 250 | 4/7 | 10 | 1708.032 | 60 |
| 71 | 12 | 250 | 4/7 | 14 | 1708.032 | 60 |
| 72 | 12 | 250 | 4/7 | 17 | 1708.032 | 60 |
