> **Current checkpoint — 20 October 2026 evening:** Both FULL72 installations and original 4 MiB backups already passed; do not repeat them. All72 remain implemented. Earlier six real FULL72 #1 packets are preserved; zero complete new learning windows, five original-profile updates retained. Latest RX COM8 checks returned repeated `e0` only and stopped with zero writes; TX COM3 was not accessed. New FULL72 launcher, window-progress display, bounded invalid startup stream and 49 passing focused tests are complete. Independent ACCEPT/REJECT/HOLD/OVERRIDE control and target-only learning pass software integration tests. FULL72 commissioning0, RF-qualified0, autonomous-eligible0; automatic physical adaptation not yet verified. Current instructions and every change: `Documentation/PORTABLE_FIELD_OPERATION.md`; concise context: `Documentation/CODEX_HANDOFF_LATEST.md`; evidence: `Results/Portable_Field_20261020/verification.json`. Earlier checkpoints below are historical and their backup/installation-pending claims are superseded.

---

> **20 October 2026, RX connection fixed:** One COM12 diagnostic succeeded on SYNC #4 and restored BASE/RX/disarmed/#1 with passing radio registers. No COM3, flash, RAM helper or RF activity. Fresh full backups and actual partition compatibility remain pending; RX/TX flashes require separate approval. Practical workflow and changes: [BTECH_OPERATION.md](Documentation/BTECH_OPERATION.md).

# 20 October 2026 — 72-configuration candidate completion

Current authority: [Complete changes, firmware hashes and field procedure](Documentation/IMPLEMENTATION_72_CONFIGURATIONS.md).
TX COM3 / RX COM12 actually verified, both PORTABLE_V2/disarmed/#1. Real RX-only dashboard30s passed with zero writes;5 genuine updates unchanged. All72 ranked; original BASE16 unchanged, POWER1 candidate48 unchanged, new FULL72 candidate72 built but unflashed. 110 distinct Python tests,144 native cases/10224 directed pairs, both builds and launcher checks pass. RF-qualified0, autonomous eligible0; real automatic adaptation not yet verified. Fresh backups/map/installation approval and actual RF equipment evidence remain required.

Earlier entries below are historical; current detailed record is `Documentation/IMPLEMENTATION_72_CONFIGURATIONS.md`, concise handoff `Documentation/CODEX_HANDOFF_LATEST.md`, evidence `Results/Portable72_20261020/verification_manifest.json`.

---

> **20 October 2026 completion:** Resumed the interrupted report/integrity step only. Existing TX/RX builds, 78 Python tests, native checks and launcher/replay checks had already passed and were not repeated. Both original Arduino sketches/copies, six Portable V2 firmware sources, all prior live-session files and five genuine experience/update pairs verified unchanged. Final report and hash manifest are now saved in `Results/Portable16_20261019/`. No hardware access on this resumption; the USB results below were observed on 19 October. Physical counts remain 2/16 historical functional, 0 RF-qualified, 0 autonomously selectable; automatic physical adaptation remains unverified.

> **Current checkpoint — 19 October 2026, Portable 16:** Integrated automatic commissioning, dynamic 16-action eligibility, bounded PHY-aware priors, unchanged real-learning confidence gates and existing independent supervisor/physical executor. 78 focused tests and actual-header native checks pass; launcher/demo/replay pass. 16/16 firmware-validated offline, 2/16 historically functional, 0/16 RF-qualified, 0 autonomously selectable. Five genuine updates/manual SF7→SF9 evidence preserved. USB checked TX COM11 / RX COM3, both PORTABLE_V2 disarmed/#1, ports closed. No firmware change, reset, ARM/SET or new RF. **PARTIALLY READY; physical commissioning/automatic adaptation remain blocked by missing RF qualification.** See `Documentation/PORTABLE_FIELD_OPERATION.md`, current handbook, concise handoff and `Results/Portable16_20261019/REPORT.md`. Older checkpoints below are historical, not current totals.

> **19 October 2026 — exact recorded proposal evaluated offline:** Saved #25→RL-proposed #1 (`RL_EXPLORATION_PROPOSAL`) now passes through the unchanged cold-start rule and independent supervisor in replay. Rule: HOLD #25 (`HEURISTIC_HYSTERESIS`, SNR trend -1.25 dB). Supervisor: HOLD #25; no live authority, RF qualification, connection, lease or new switch allowance. Physical SET not permitted/sent. Historical manual #25 application remains distinct from hypothetical #1. Three new plus existing hybrid tests: 33 passed; full offline launcher passed. Source evidence and five real updates unchanged. Details: `Results/Replay_Safety_20261019/REPORT.md`; replay JSON/console now include `safety_evaluation`. No hardware access.

> **19 October 2026 — RX STATUS display correction:** The two latest read-only sessions each already contained 24 valid RX STATUS lines; only the dashboard confused “no DATA” with “no STATUS”. The page now shows DISARMED/config #1 as RX STATUS only without claiming RF/PHY verification. Seven new regressions plus existing Portable/hybrid tests: 54 passed. Parser, serial worker, learner, Safety Supervisor, firmware, five genuine updates and saved observations are unchanged. No hardware access during repair. Exact reproduction and COM3 read-only verification command: `Results/RX_Status_Fix_20261019/REPORT.md`. Earlier source manifests describe their original checkpoints; this small UI fix has its own hashes in `Results/RX_Status_Fix_20261019/verification.json`.

# Current checkpoint — Hybrid portable hardware application integrated (19 October 2026)

The existing RX-only application now integrates all 72 RL action ranks, measured-signal cold-start rules, an independent always-on Safety Supervisor, guarded manual/automatic switching, actual packet verification and persistent learning. Firmware is unchanged; known OP_MODE and TxDone fixes and the physically demonstrated manual SF7→SF9 protocol are preserved. **Automatic physical RL adaptation is implemented but not yet hardware-verified.**

Final checks: **70 focused Python tests passed; both firmware builds passed**. Launcher HTTP/state/CSV/JavaScript checks passed with 22 explicitly synthetic updates and zero serial writes. Separate replay of the saved real manual switch reproduces 42 records, 30/30 accepted counter attempts and three original updates, without changing the source. The canonical Portable V2 database retains five genuine experiences/five updates; the earlier four-update legacy evidence remains separate.

Fresh USB STATUS identified RX COM3 and TX COM11, both disarmed at #1; re-identify after reconnecting. A 30-second read-only RX application session closed normally with zero writes, zero new packets/updates and five persistent updates. No ARM, SET, reset, flash or new RF transmission was initiated. Both working external sketches and preserved copies retain their hashes.

User clarification: #1/#25 are functionally tested, **not independently RF-qualified**. Sixteen IDs fit the firmware envelope; currently zero have verified RF scope. No new RF until equipment/antenna/feed/power/duty conditions are verified. Flashing, destructive changes and expansion beyond qualified scope require separate permission. Historical checkpoints below do not override this restriction.

Run the existing integrated offline dashboard with `Start_Legacy_Live.bat --rx-only --hybrid-demo`. Exact hardware commands, qualification record, 1500-second supervised/automatic test procedure, recovery and 72-action catalog are in [the handbook](Documentation/ADAPTIVE_LORA_HANDBOOK.md). Concise continuation: [Codex handoff](Documentation/CODEX_HANDOFF_LATEST.md). Final hashes/results: `Results/Hybrid_20261019/final_manifest.json`. No further software development phase is required before equipment qualification and bounded physical validation.

---

# Portable V2 checkpoint — software verified, manual hardware validation next

19 October 2026. At the user's request, coding is stopped. Matching portable TX/RX sketches are in `Firmware/WirelessConfig_Portable_2/`. Existing `Start_Legacy_Live.bat --rx-only` launches a receiver-only dashboard; standalone TX button activation, counter-anchored packet accounting, bounded switching/recovery, all 72 original IDs and persistent contextual-bandit learning are implemented. Original learner confidence requirements are preserved. Physical eligibility is separately restricted; RF qualification is still pending.

Final checks: 67 distinct focused Python tests passed (65-test suite plus two new control checks; 16 affected checks passed after the final correction), pure C++ protocol assertions passed, both ESP32 3.3.11 builds passed (TX 288,796 B; RX 289,436 B). Existing launcher HTTP/UI/CSV/checkpoint verification passed with 10 explicitly synthetic updates and zero serial writes. No additional simulation was run after the user's stop-coding instruction. Source originals match preserved SHA-256; historical physical database still has four experiences/four updates.

No COM access, reset, flash or RF operation was performed. V1 installation is user-reported; V2 portable reception, physical switching, power-bank/button behavior, GPS, RF compliance and field performance remain unverified. Full paths, launch command, limits and results are in `Firmware/WirelessConfig_Portable_2/README.md`. First manual step: TX completely unpowered, only RX connected by USB; obtain current COM port and board/module label. No upload/Serial Monitor/BOOT/EN yet. Request fresh board-specific permission for subsequent hardware actions.

---

# Current checkpoint — WirelessConfig RF candidate prepared; no hardware activation

17 October2026. Option2 is implemented in `Firmware/WirelessConfig_RF_Candidate_1/`. Matching433.920MHz derivatives retain #1/#25, actual10dBm DATA/control, a conditional verified-antenna/attenuation ERP budget,12-second cadence,64-byte payload limit and cumulative per-board airtime accounting. Both boot DISARMED and require a bounded ARM lease. One switch transaction has no automatic retries; RX needs real target data and a matching final acknowledgment. Failure recovery is explicit disarm/manual power removal, not assumed atomic rollback.

Both Arduino builds pass; apps are 293,424B TX and 290,800B RX. 74 focused Python tests and22 actual-sketch native/mock tests pass. Complete launcher sample `legacy-20261017T154535-0ee1a5ec7448` passes with11 synthetic updates and zero serial opens/writes. An end-to-end worker test found and fixed a TX/RX status-prefix collision; no parser guard was weakened.

Original sketches (including external working files), learner, settings, catalog and prior physical evidence are preserved. Original physical database remains4 verified experiences/4 updates. Candidate observations use a separate live database. Existing launcher/dashboard now has opt-in `--candidate-profile`; default original mode remains unchanged. Verified pre-edit integration copies are in the candidate's `Host_Integration_Backup/`. No COM access, reset, flash, RF command or transmission was initiated. Initial automatic review rejected unguarded host replacement; verified backups resolved it before edits.

Candidate RF compliance and actual board/flash compatibility are NOT established. Required next checks: documented antenna/power/feed-loss budget (conditional<=9dBm ERP target), applicable equipment/EN requirements and actual board/partition/backup scope. Then obtain separate RX installation/verification approval, followed by TX, and only later explicit RF activation/switch permission. No previous hardware authorization applies. Exact Arduino IDE instructions, files/hashes, bounded serial scope and recovery are in `Firmware/WirelessConfig_RF_Candidate_1/README.md` and `manifest.json`.

---

# Current checkpoint — Physical learning preserved; supervised adaptation implemented, RF execution blocked

17 October 2026: session `legacy-20261017T112123-914d364188bf` is verified genuine exploratory hardware evidence: 60 TX completions, 60 RX records, 40/40 across four accepted windows, four exact persistent experience/update pairs. Ten attempts before RX status are withheld and ten trailing attempts remain censored. SQLite integrity, record hashes and session hashes pass. A verified new-path archive, including a consistent database snapshot, is at `Results/LegacyLive/verified-hardware-20261017T112123-914d364188bf/`. The source session/database are preserved; the physical database still contains exactly four updates. This is not formal evaluation or verified RF compliance.

The existing launcher/dashboard now supports one separately approved supervised SET between #1 and #25, with exact target authority, transaction-ID/PHY confirmation, a fresh post-switch STATUS and three distinct paired target packets. Source tails and transition verification packets are retained outside steady-state learning. The unchanged contextual-bandit learner's confidence, session, freshness, cost and dwell requirements remain intact; actual accepted dwell is now supplied to its existing API. `--switch-policy learner` permits only its statistically supported selected target after both arms have accepted observations. Default mode remains observe-only.

82 distinct focused tests passed (40 existing live/framing tests, 19 supervised tests, 23 existing learner/store tests), with affected cases rerun after final changes. Final offline launcher simulation: #1 to #25 verified, 11 isolated sample updates (four at #1, seven at #25), 105/110 matched synthetic attempts, four censored transition attempts, seven open-tail attempts, zero serial opens/writes. Evidence: `Runtime/LegacyLive/samples/sessions/legacy-20261017T114437-75fb72338cd0/`. Firmware, learning.py, store.py and original models/data remain unchanged; no COM ports, RF operations, resets, firmware builds or flashes occurred during this work.

User confirms faculty project approval but no separate RF reference or documented shielded facility. That approval is not an RF exemption. Physical switching remains blocked pending a verified RF arrangement/profile plus specific test authorization. The unchanged sketches use 433.000 MHz, 17 dBm controls and a two-second data period. At #25, the captured 28-byte payload's modeled duty cycle is already 11.3152% before control traffic. See `Documentation/India_RF_Review.md` for the smallest candidate remediation and `PROJECT_MANUAL.md` for execution/recovery steps. No old hardware approval can be reused.

---

## Supervised demonstration — existing launcher, no autonomous switching

The software is ready for an authorized legacy-protocol test. Default launching is unchanged and does not allow SET/CFG. The default learner remains `constrained-contextual-cost-1` with candidates (1,25); the 72-entry catalog, provisional action-space documentation and historical datasets remain unchanged. The physical evidence is exploratory `LEGACY_WIRELESSCONFIG_OBSERVATION`; sample runs cannot mix into that store.

Run the completed offline demonstration now, with no serial enumeration/open/write:

```powershell
& 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat' --sample --supervised-target 25 --seconds 300
```

The sample marks all observations and switching as synthetic, demonstrates full target confirmation and resumes the same persistent learner in an isolated sample store. For automated verification add `--no-browser --exit-after-run`.

### Minimum physical steps, after the RF gate is resolved

1. Have the university RF lab confirm an applicable authorization/contained test arrangement for the unchanged hardware, or separately approve a minimal verified RF-compliant sketch derivative as described in India_RF_Review.md. No firmware or antenna/wiring change is authorized now. Physically reconfirm TX/RX ports, close Serial Monitor/Plotter and keep a supervising operator at the receiver power source.
2. Authorize one explicit #1-to-#25 experiment on both selected serial ports. Scope: 115200/8N1, one open each, at most one optional initial RX `STATUS\n`, one `SET,25\n` and one post-switch `STATUS\n`; zero TX serial writes, no host retries/reconnects/resets/flash/automatic rollback. The exact experimental scope must include existing firmware RF handshake behavior and operator power-cut recovery. Closing USB serial can incidentally reset a board; it is not a reliable cancellation method.
3. In the same dashboard, wait for RX status, paired source packets and accepted source windows. At least three accepted consecutive windows are required by the unchanged dwell gate; for a useful comparison, aim for six stable windows per action/session so five fall in the continuing context. Click the one supervised target button and confirm the exact action. The worker rechecks readiness before one write; Stop cancels an unsent request.
4. Require `CONFIG_QUEUED`, matching RX/TX transaction IDs, exact TX applied PHY, `CONFIG_SYNCED`, an explicitly requested post-switch `CONFIG_STATUS`, and three distinct matched target DATA/completion pairs. A PHY status alone is not proof of communication. All transition attempts remain censored. After confirmation, collect steady-state target windows and confirm persistent updates. No learner update is derived from a command or an assumed successful switch.
5. In a separately authorized later run, collect another session at #25 and let the unchanged learner compare it with #1 in the same context. If #1 is its eligible lower-cost recommendation, `--switch-policy learner --supervised-target 1` enables only that operator-approved selection. If either arm lacks support or #25 remains preferable, no switch is forced. Obtain more real observations as needed; never reduce gates or reuse old sessions as fresh evidence.

Conditional command for the **unchanged two-second sketches under an actually applicable laboratory arrangement**, NOT authorized to execute now:

```powershell
.\Start_Legacy_Live.bat --live --rx COM12 --tx COM3 --seconds 360 --scenario indoor --status-once --supervised-target 25 --switch-policy comparison --rf-basis "ACTUAL_REVIEWED_RF_REFERENCE" --recovery-ready
```

Replace the reference with genuine reviewed scope; do not enter a placeholder or faculty project permission as RF clearance. This argument records operator-provided evidence, it does not certify it. The CLI refuses missing RF/recovery scope before discovery. It separately asks for paired serial consent, initial STATUS consent and exact one-target SET/manual-recovery consent; the dashboard requires another intentional button confirmation. COM roles shown above are from the successful run and must be rechecked. Missing initial STATUS is never fabricated.

For a later **separately installed and verified 12-second RF profile**, use `--data-period-seconds 12 --seconds 1800`. This option adjusts host timing only; it sends no setting. It provides a 46-second verification watchdog and requires 778 seconds remaining before SET; default two-second legacy timing uses 20 seconds and 150 seconds remaining. Missing queue acknowledgment fails after three seconds in either case. A slower profile cannot meet the old 120-second observation goal; ten-attempt windows and statistical thresholds stay unchanged.

### Legacy risk and practical recovery

The original receiver leaves `configPending` set after `CONFIG_RETRY_NO_READY`; it may retry on each received DATA packet. There is no CANCEL command. RX can apply a target without DONE, and missing COMMIT can leave TX on its old configuration. **A single host SET does not imply a single RF attempt, and closing the port does not stop firmware retries.** The current software cannot provide a hard RF-attempt limit with these unchanged sketches.

On any retry, warning, unconfirmed apply, mismatched ID/PHY, disconnect, protocol fault, missing confirmation or watchdog expiry: the host sends no further commands, stops/ closes both handles and records `RECOVERY_REQUIRED`. The physically present operator must remove RX power immediately, then TX power, using the actual power sources (USB removal is insufficient if independently powered). Do not press BOOT, send another SET, rely on serial close as cancellation, or attempt blind over-air recovery. Preserve the logs. With separate recovery authorization, restart both original sketches at startup #1, then perform a fresh approved status/read-only check. No recovery action is automatic or currently authorized.

### Evidence and comparison limits

The successful physical session's four stored contexts are one `indoor|START` and three `indoor|P3B0`. Its aggregate 40/40 descriptive Wilson lower bound is approximately 0.9124, but the continuing-context 30/30 lower bound is only 0.8865, and it has just one session. It therefore does not establish the learner's 0.90 reliability requirement. Requirements remain at least 50 attempts, five windows and two sessions per context/action, lower confidence bound >=0.90, recent 30-window/3600-second horizon, three-window dwell and 10% improvement hysteresis. Cold-start evidence is not silently combined with continuing-context evidence. Both action and scenario matter; outdoor observations need their own context and sessions.

The switch record is `switch.json` plus the normal raw journals, audit rows and SHA-256 manifest. The handshake's modeled airtime (about 1524.736 ms across both radios at worst-case ID length for this pair) is recorded separately from steady-state data cost; it excludes extra firmware retries and is not measured RF time or joules. Actual steady-state learning retains its existing 108-byte delivery-airtime proxy. Source tails, switch verification packets and terminal tails are visible and excluded from accepted PDR. Older radio-source hashes/data are preserved rather than relabelled as a future RF variant.

Files: added `Application/Final/legacy_switch.py` and `Tests/Unit/test_final_legacy_switch.py`; extended the existing adapter, serial transport, live app and HTML dashboard. One launcher remains. No new dependencies. Known-working sketches, RF settings, learning.py, store.py and existing physical experience records were not modified. Browser automation is unavailable in this environment; HTTP route tests and JavaScript syntax checks pass. No physical switch has been claimed or performed.

---

# Current checkpoint — Targeted legacy TX framing repair (17 October 2026)

The saved session `legacy-20261017T110407-6645838f931d` failed on raw record 1000: **1349 hyphens plus CRLF (1351 bytes)**. It was bytes, nonempty and correctly newline-framed; a 512-byte packet-record check incorrectly rejected separator-only console output. Original capture hashes remain verified. Its 999 headerless completion lines remain unattributed, and packet 159 lacks a completion; replay correctly produces zero TX attempts and zero learning updates. The cause of the repeated startup output is not established by this capture.

The adapter now classifies bounded blank/separator lines separately, retains the strict 512-byte actual-record limit and 2048-byte line/remainder bound, censors only an initial bounded non-record byte fragment, and journals every byte of genuine framing faults without accepting subsequent attempts. Dashboard/result fields expose unattributed startup output. No parser resynchronization invents attempts. Exact saved chunks and altered chunk boundaries are regression fixtures.

**40 focused tests passed**, including 12 framing/capture regressions. The complete launcher passed offline (exit 0; 8 updates from 80 synthetic closed attempts, 75 receptions, one censored tail, zero opens/writes). Evidence: `Runtime/LegacyLive/samples/sessions/legacy-20261017T111146-0c145246b601/`. Dashboard JavaScript syntax passed. Firmware, learner and serial transport hashes remain unchanged; no COM port was opened during this repair. The working sketches, research models and original failed capture were preserved.

Only after fresh permission: `Start_Legacy_Live.bat --live --rx COM12 --tx COM3 --seconds 120 --scenario indoor`. Reconfirm these user-reported roles and closed monitors before use. One open/close per board, 115200 8N1, no writes/retries/commanded resets; incidental USB reset risk remains. STATUS is excluded and needs separate authorization; missing CONFIG_STATUS still withholds learning. No further hardware permission is active.

---

# Current checkpoint — Runnable legacy live observer; fresh paired-port approval pending

17 October 2026: `Start_Legacy_Live.bat` now launches the WirelessConfig collector and local dashboard. Both ports are selected at launch, 115200 baud/8N1; one open per selected board, bounded collection (default 120 seconds), no retries/reconnects or commanded resets. Radio control is disabled. No hardware was accessed for this implementation. All earlier hardware approvals remain unusable; never infer current COM roles from older checkpoints. Bootloader and firmware-deployment work is stopped by user direction.

Real paired observations feed the existing persistent contextual-bandit learner only after strict parsing, matching TX completions, receiver status and a later matched RX watermark. Missing CONFIG_STATUS leaves learning withheld; optional `STATUS\n` is a separately authorized seven-byte RX serial write, disabled by default. Sample data has its own evidence domain and store. Existing learning algorithms, candidate set, 72-config catalog, firmware and research datasets remain preserved.

Verification: 51 distinct focused tests passed (28 collector/bridge/application tests and 23 existing learner/store regressions), no remaining test failures. The actual launcher completed its offline sample with 8 updates, 75/80 synthetic receptions across closed windows and one censored TX tail, zero serial opens/writes; exit code 0. HTTP dashboard/state/stop tests and JavaScript syntax check passed. Visual inspection was unavailable because browser automation is disabled. No physical learning or reliability result is claimed.

Latest reproducible sample: `Runtime/LegacyLive/samples/sessions/legacy-20261017T104006-1a290691ab42/` (result, source/version manifest, raw chunks/lines, windows, checkpoint and verified SHA-256 manifest). See the launch instructions at the top of `PROJECT_MANUAL.md`. Next action requires fresh permission for one 120-second read-only paired RX/TX session, after confirming actual COM roles, antennas/wiring and closed Serial Monitors/Plotters. Opening/closing USB serial may still cause an incidental reset despite inactive DTR/RTS; no reset is commanded. No STATUS, SET/CFG, flash or radio-control authority is included.

---

## Launch the legacy live application

PowerShell:

```powershell
& 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat'
```

Choose **1** for live collection or **2** for offline sample (default). Live mode lists current Windows port metadata, asks for physically verified RX and TX roles and an exact consent phrase, then opens the dashboard in the default browser. Metadata is checked again before opening. No historical port is a default. Close Arduino Serial Monitor/Plotter on both selected ports. Keep both antennas attached and wiring/power unchanged. No manual BOOT/EN operation is part of this application.

Offline verification, no device discovery or serial access:

```powershell
.Start_Legacy_Live.bat --sample --no-browser --exit-after-run
```

Proposed initial live test, **only after fresh paired-port authorization**, with interactive selection and consent:

```powershell
.Start_Legacy_Live.bat --live --seconds 120 --scenario indoor
```

Both selected ports use 115200 baud/8N1. The collector presets DTR/RTS inactive and never toggles them, but USB drivers can still pulse reset on open/close; existing sketches can restart. It performs one open per board, stops/ closes both on the first serial or protocol fault, and never retries or reconnects. It observes existing sketch traffic and sends zero serial bytes by default. The dashboard stop button closes both handles; collection closes automatically at the duration bound and the dashboard remains for review until Ctrl+C. `--exit-after-run` also exits the dashboard automatically. Do not run concurrent copies against the same ports/store.

If RX startup CONFIG_STATUS was missed, its current settings stay unknown; DATA alone is not substituted as status. Signals and counts display, but affected windows cannot train. Optional `--status-once` requires a separate explicit consent phrase for exactly `STATUS\n` (7 bytes) on RX. This query reads settings without changing them, but is a serial write and is outside read-only approval. It is sent at most once, only after receiver DATA has been recognized and no configuration event has been seen; it never retries. Only windows starting after an observed valid status can train. No SET/CFG/NEXT or generic command endpoint exists.

The dashboard shows RSSI/SNR, TX completion and RX counts, withheld/open intervals, matched-window delivery with a descriptive Wilson interval, reported TX/RX configuration, advisory recommendation, theoretical payload airtime and the unchanged 108-byte learner cost proxy. These are software-observed legacy records, not authenticated PHY qualification. Serial loss/correlation limit reliability inference, tails are censored, LDRO remains unresolved for affected configurations, and no measured energy/latency/accuracy claim is added. One static configuration cannot establish performance of unobserved candidates; control and exploration remain disabled.

Python 3.13.5 and pyserial 3.5 use the existing `.venv`; all dashboard dependencies are standard library, with no additional installation. Live history persists in `Runtime/LegacyLive/live/learner.sqlite3`, under `LEGACY_WIRELESSCONFIG_OBSERVATION`; each session has unique journals, UTC anchored to monotonic host receipt times, parameters/USB metadata/source hashes, a result and checkpoint. Offline sample stores are separately labelled `OFFLINE_SAMPLE_LEGACY_WIRELESSCONFIG` and cannot mix with live or qualified-physical databases. Original RL/bandit histories and datasets are not imported or relabelled.

Focused checks: `python -B -m unittest Tests.Unit.test_final_legacy_adapter Tests.Unit.test_final_legacy_live` (28 distinct tests, with the final five application cases rerun after the last application change); `python -B -m unittest FinalTests.test_final.LearningTests FinalTests.test_final.StoreTests` (23 passed). The initial restricted-runner test attempt failed on temporary SQLite access; the approved software-only rerun passed. Browser automation was unavailable; HTTP/JavaScript verification succeeded. Firmware backup hashes remain TX `46b0a945e3d3209ca20c80c5be0e73f2f9d00557d8ec4e3a4d62ec6c41266ab9`, RX `1f5942edf2b69e4ea98f5dcec8059ee83964509ec93e12a50f97fe73d5561a30`; unchanged `learning.py` SHA-256 is `c6109632267cd8adcb6c2f4338d4e66eff57889109527192d35e0f5219a7b38a`.

---

# Current checkpoint — WirelessConfig observations bridged to the existing learner; hardware untouched

17 October 2026: the approved RX COM3 low-baud diagnostic stopped at the USB-identity preflight before opening a port. No manual BOOT/EN action, serial capture, SYNC, ROM read, flash/RAM operation, transmitter access, or RF command occurred. The one-use approval is spent and must not be reused. Earlier 115200-baud SYNC failure remains unresolved; per user direction, bootloader troubleshooting stops here.

Offline integration added `Application/Final/legacy_adapter.py`. It consumes bounded TX/RX serial lines or chunks without opening ports, parses the archived TX packet markers and strict RX DATA using parser 8B.1, reconciles IDs/configuration, requires a later RX watermark, and feeds complete ten-attempt observations to the existing `Learner` in the separate `LEGACY_WIRELESSCONFIG_OBSERVATION` store. Sessions create unique `raw.jsonl` and `metadata.json` files. Recommendations are advisory only (`switch_eligible=false`, `applied=false`). Legacy software-reported settings are not authenticated identity or register readback and do not qualify the final physical controller. No historical dataset was loaded or relabelled.

The 72-entry configuration catalog and both known-working sketch backups remain unchanged. Existing learner candidates remain `(1, 25)`; the provisional action-space question is still open. Firmware hashes remain TX `46b0a945e3d3209ca20c80c5be0e73f2f9d00557d8ec4e3a4d62ec6c41266ab9` and RX `1f5942edf2b69e4ea98f5dcec8059ee83964509ec93e12a50f97fe73d5561a30`.

Focused verification: `.venv\Scripts\python.exe -B -m unittest Tests.Unit.test_final_legacy_adapter` — 7 tests passed. They cover complete windows, leading loss, duplicate RX IDs, TX reset/gap handling, invalid signal rejection, watermark sealing, blank lines and fragmented serial chunks. No physical test or deployment qualification was performed. Any future serial or RF operation requires fresh, board-specific authorization. See `Results/Hardware_Final/RX_COM3_lowbaud_sync_preflight_20261017/RESULT.md` for the stopped diagnostic.

---

# Current checkpoint — RX diagnostic stopped at USB identity guard; offline integration next

17 October 2026: the approved low-baud RX COM3 operation stopped before serial open because Windows USB metadata no longer matched the reviewed RX identity. No capture or manual BOOT/EN action occurred; no SYNC, ROM read, flash/RAM operation, or transmitter serial open occurred. This is not a SYNC failure. Per user direction, bootloader troubleshooting stops here and work shifts to offline integration of the existing online learner with the preserved WirelessConfig sketches. See `Results/Hardware_Final/RX_COM3_lowbaud_sync_preflight_20261017/RESULT.md`. Do not reuse the unconsumed one-time approval file. No hardware permission is active.

---

# Current checkpoint — RX COM3 ROM boot confirmed; host SYNC unanswered

17 October 2026: the separately authorized RX-only COM3 diagnostic captured the classic ESP32 ROM `DOWNLOAD_BOOT` banner after the user-confirmed manual BOOT/EN action. One SYNC frame was sent at 115200; no reply arrived within 3 seconds. The port closed after 48.646 seconds. No ROM identity read, RAM helper, flash read/write, RF command, TX COM11 access or retry occurred. User confirms no external wires on RX0/TX0. Evidence: `Results/Hardware_Final/RX_COM3_boot_diagnostic_02/REPORT.md` and raw `serial.jsonl`.

The likely fault is on the host-to-chip serial path (USB-UART TX to ESP RX0/GPIO3, including cable, bridge/driver or board input); the capture proves the reverse telemetry path and ROM download mode, but does not prove the request reached the chip. A focused 9600-baud one-SYNC follow-up runner is prepared at `Tools/Hardware/rx_sync_lowbaud_diagnostic.py`; it has not been authorized or run. Any further COM3 access requires fresh explicit approval. TX remains COM11 and untouched. No physical deployment, backup or installation is qualified yet.

---

# Current checkpoint — RX COM3 telemetry confirmed; ROM mode still pending

16 October2026: authorized COM3 diagnostic closed after45.636seconds, capturing23 legacy receiver DATA records (IDs3115–3137, RSSI -48 to -47dBm, SNR9.25–10.75dB). No ROM/startup banner appeared, so no SYNC or identity read was sent. Zero serial writes; TX COM11 untouched. Manual BOOT/EN completion confirmation is pending at this checkpoint. These are legacy bring-up observations, not adaptive-learning/evaluation results.

Approval consumed; no backup/install/flash/RAM-helper operation occurred. Next: obtain manual-action confirmation before proposing another separately authorized device operation. Verified physical mapping RX COM3/TX COM11 remains unchanged. Results/Hardware_Final/RX_COM3_boot_diagnostic_01/RESULT.md and analysis.json preserve the observations. No code changes or test reruns for this reporting step.

---

## Previous checkpoints — historical scope/status

# Current checkpoint — physically verified RX COM3 / TX COM11

16 October2026: authorized receiver-only USB isolation verified that COM3 disappears when the receiver is unplugged and returns with USB serial0001/location1-2.1.2; COM11 remained unchanged (GPS-equipped transmitter, location1-1, no USB serial). This supersedes all earlier role labels. COM12 is disconnected. No serial port was opened during this identification. The prior COM11 transmitter-style capture is now consistent with the verified physical TX role, not receiver firmware evidence.

Updated Configuration/board_identity.json and existing guards to bind verified role/port/USB identities and reject obsolete approvals;29/29 focused tests passed, zero hardware API attempts. Original firmware, learning, failed-capture evidence and consumed grants are unchanged; previous guard sources are archived with the verification evidence. Actual receiver ROM/flash/partition checks remain pending. **Next requires fresh RX COM3 diagnostic approval only; no backup, install, RF activity or COM11 access is authorized.** Exact command and physical steps: Results/Final/USB_Identification_20261016_01/RESULT.md. Do not execute older commands below.

---

## Earlier checkpoints — superseded roles and commands, retained for provenance

# Current checkpoint — latest user mapping RX COM11 / TX COM3; no new hardware approval

16 October2026: user explicitly reconfirmed RX without GPS=COM11 and TX with GPS=COM3, superseding the interim opposite mapping. Windows metadata shows both ports present; COM12 is disconnected. **The saved COM11 transmitter-style telemetry remains unexplained.** Physical role labels are user-confirmed, not proof of loaded firmware. No port was opened during this reconciliation.

Unpublished swapped-role edits were canceled and workspace guards restored byte-for-byte to the unchanged Desktop guards. Current planning record: Configuration/board_identity.json. No new guard/firmware release or new hardware approval exists. Previous grants remain consumed. Next proposed step is a separately approved receiver-only USB disconnect/reconnect identification check using metadata only, before any new bootloader attempt. Details: Results/Final/Port_Mapping_Correction_20261016/RESULT.md. No tests rerun for this restoration/reporting-only step; abandoned-variant test results must not be reported as a new release.

---

## Previous checkpoints — superseded mapping/status, retained for provenance

# Current checkpoint — COM11 diagnostic shows TX-style output; hardware stopped

16 October2026: the authorized COM11 diagnostic closed after45.63seconds with zero serial writes, no SYNC and no ROM identity read. No boot banner was captured. Saved input contains `Sending Packet:` and `Packet sent successfully.`, matching the preserved TX sketch and conflicting with the claimed RX role. The user confirms the manual BOOT/EN action, but its reset effect on COM11 was not observed. The automatic mode classifier returned unknown; manual evidence shows TX-style application output. **Do not assume COM11 is verified RX or silently swap roles. COM3 was not opened.**

Approval is consumed. No backup/installation/reset/retry/RF command followed. Next: visual cable/board identification with the user, then fresh permission for any additional device operation. Backup, current partition compatibility and installation remain blocked. Evidence and exact next step: `Results/Hardware_Final/RX_boot_diagnostic_01/RESULT.md` and `analysis.json`. Original raw evidence, firmware and tools remain unchanged.

---

## Previous checkpoints — historical, not current hardware authorization

# Current checkpoint — offline RX SYNC diagnosis; independent permission pending

16 October 2026: inspected the saved COM11 backup failure and pinned serial/esptool implementation without accessing hardware. The working RX prints hyphen-led telemetry headings; feeding one into the actual SLIP parser reproduces0x2D offline. Application text is the leading explanation, not a confirmed cause. The guard purges startup bytes and does not record/check a boot banner or input quiet period; a late/reset boot message or corruption remains possible.

Prepared one bounded `Tools/Hardware/rx_boot_diagnostic.py` probe, with eight focused offline checks passing. Proposed scope: COM11/1152008N1, one open, raw45second capture with one user-operated BOOT/EN reset after capture starts, then at most one SYNC and one ROM identity-register read only if a download banner and quiet input are confirmed; hard60second cap. No flash access, RAM upload, automatic reset/retry/reconnect or COM3 open. **No diagnostic approval exists; no hardware action is authorized.** Backup and installation remain blocked pending new specific permissions and a later verified backup.

Active analysis, exact proposed command and operator steps: `Results/Final/RX_SYNC_Investigation_20261016/REPORT.md`. Previous failure evidence, guards, firmware and research work are unchanged. No full test suite was rerun.

---

## Previous checkpoint — retained as history

# Current checkpoint — RX COM11 backup failed; hardware stopped

16 October 2026: the newly authorized backup opened RX COM11 once at 115200 8N1 after user-confirmed manual boot entry. Its single SYNC failed with `FatalError: Invalid head of packet (0x2D): Possible serial noise or corruption.` COM11 was closed and the process exited 1; no retry/reconnect/software reset followed. Failure occurred before device identification, RAM-helper upload or any flash read. COM3 was untouched. No erase/install or intentional RF/configuration command occurred.

**No verified backup exists for this attempt. Backup SHA-256 and actual current partition compatibility are unavailable. Approval B is blocked.** Grant RXBackup20261016015ae14a6e524cefa57b9aa0c1b65c63 is consumed and must not be reused. Fresh explicit permission is required for any further hardware activity. Actual RX boot mode is unknown; do not infer a cause from the invalid byte alone. Firmware/learning code is unchanged. No software tests were rerun for this evidence-only update.

See `Results/Hardware_Final/RX_backup_current_01/RESULT.md`, `outcome.json`, `failure.json` and `operation.log`. The offline-ready candidate and known-working fallback remain preserved; current confirmed roles remain RX COM11/TX COM3.

---

## Earlier checkpoint — historical authorization/status

# Current deployment checkpoint — 16 October 2026

Deadline: 20 October 2026. **Offline-ready; physical deployment and learning validation remain pending.** Windows USB metadata and the user's physical confirmation identify **RX COM11** (location 1-1, no USB serial) and **TX COM3** (serial 0001, location 1-2.1.2). No serial port was opened during this deployment preparation. Earlier A2/A3 proposals and historical COM12 instructions are obsolete; no new hardware grant exists.

Exact known-working sketches and installed library snapshots are preserved in `Firmware/Known_Working_20261016`; all nine copied files match their originals. The snapshot's earlier port labels are historical: use `Results/Final/Board_Deployment_20261016/ports.json` for the current mapping. Arduino upload board/flash/partition options remain unknown. Pins match final-demo-1.0.1; legacy 433.000 MHz text and final 433.920 MHz authenticated packets cannot form a mixed-version link.

Implemented `Tools/Hardware/board_flash_guard.py` and 15 focused tests to replace the deployment restriction to RX/COM12. Fresh, single-use approval binds one role, current USB identity/port, expected ESP32 MAC, stage, tool/image hashes and deadline. One open/SYNC, no automatic reset/retry/reconnect; full backup and digest checks precede separately approved segmented installation. The existing manual reader, original guard, installed esptool, firmware, persistent online learner, accounting, recovery, historical evidence and catalog remain unchanged.

Validation: **72/72 focused deployment tests passed**, zero errors/failures or hardware API attempts; earlier current integration run passed 136/136 Python tests, 15 firmware host groups and wire parity. Both final TX/RX targets freshly compiled from the Desktop project with ESP32 core 3.3.11. Build logs and guard evidence: `Results/Final/Board_Deployment_20261016`. Rebuilds are verification artifacts; the hash-pinned installation candidate is unchanged. No physical performance claim is made.

**Next: fresh RX COM11 backup-only consent plus physical checks and manual BOOT/EN completion, then one 115200-8N1 session capped at 900 seconds.** Save and verify all 4 MiB and inspect the actual partition map. No erase/install/app boot or COM3 access is included. Approval B remains blocked until a successful compatible backup. Complete RX backup → separately approved RX installation → separately approved passive verification, then repeat for TX. Subsequent communication/switching/learning tests require separate RF permission and regulatory/antenna/campus checks. Current active commands, hashes, recovery and physical instructions are in `Documentation/Working_Pair_Deployment.md`.

---

## Historical records below — superseded instructions, not current authorization

# Approval A2 prepared — awaiting fresh authorization, 16 October 2026

Software-only troubleshooting found the failed automatic-reset attempt used a 50 ms GPIO0 hold after EN release and a separate 100 ms SYNC timeout; the configured 3-second general timeout did not apply to SYNC. Premature synchronization/failed automatic boot entry is plausible, not a confirmed hardware diagnosis. No ports were accessed during this investigation.

A separate backup-only runner, Tools/Hardware/rx_backup_manual.py, is ready for manual BOOT/EN entry, one COM12 open at 115200 8N1, 2-second settling, one SYNC request with a 3-second response window, and a 900-second hard limit. It loads only the pinned RAM reader, saves/verifies all 4 MiB, and closes without software reset, retry, reconnect, erase, installation or application boot. Fresh A2 approval plus manual-entry confirmation are required; no A2 grant exists. Preserve RX_A_01 and its consumed grant unchanged. Approval B stays blocked until a new verified compatible backup succeeds, and will need a newly reviewed command bound to that new receipt.

Targeted offline validation: 57/57 tests passed (19 manual-backup tests plus 38 existing guard tests). Initial runs encountered sandbox temporary-directory permissions; reruns used the workspace temporary directory. Original guard, plan, installed libraries and firmware images are unchanged. See Documentation/RX_Installation_Runbook.md for the proposed procedure and Results/Final/Manual_Backup_Tests/tests.json for test evidence.

---

# Current hardware checkpoint — Approval A failed, 16 October 2026

Approval A was explicitly granted and consumed for one receiver COM12 session at 115200 baud, 8N1, with a 900-second limit. The first reset/SYNC attempt failed with **FatalError: No serial data received.** The guard closed COM12 and both processes exited (parent code 1); no retry, reconnect or additional reset followed. COM3 was untouched. No flash erase/program, LoRa switching or intentional RF command occurred. The receiver's actual boot mode after the failed synchronization is unknown.

No chip/MAC identity, full-flash backup, SHA-256, device digest or current partition compatibility was obtained. **Approval B is blocked.** The consumed Approval A cannot be reused. Fresh explicit authorization and a reviewed procedure are required before any further hardware action. Do not request installation consent until a new backup succeeds and the current partition map is verified.

Current candidate remains final-demo-1.0.1 (RX tag 0x86500617, TX tag 0x5ca2ff63), uninstalled and physically unqualified. The reviewed tool, plan, images, prior backups and raw data are unchanged. No code changed; offline tests were not rerun for this evidence/documentation update. Earlier statements below about pending Approval A or no hardware access refer to the preceding software-only checkpoint.

[Approval A result](Results/Hardware_Final/RX_A_01/RESULT.md) · [Failure receipt](Results/Hardware_Final/RX_A_01/failure.json)

---

## Earlier checkpoint and procedure (retained for provenance)

# Project manual — final software integration

Offline verification completed16October2026: **117/117 current Python regressions passed**, including38 flashing-guard tests; **15 firmware host groups and Python/C++ wire parity passed**. The unchanged historical suite ran906 tests:903passed and3expected archived-recorder failures. Total1,023unique Python tests,1,020passed,zero unexpected failures in final passing runs. Both final-demo-1.0.1 targets compiled. No hardware was accessed. See Results/Final/RX_Installation_Review/acceptance.json and Results/Final/tests-1792142981096817300.json.


Software implementation and offline validation complete; PHYSICAL QUALIFICATION PENDING. Original project goal remains incomplete. No COM enumeration/open/write, reset, flash, RF trial or physical adaptation was performed during this implementation.

Location: India, Andhra Pradesh, VIT-AP University, Amaravati (user supplied). RX COM12 and TX COM3 are user-reported; current mappings have not been independently verified. Every hardware step needs a fresh specific approval. Previous receiver approvals are consumed.

Version final-demo-1.0.0; separately initialized model constrained-contextual-cost-1. The 72-entry catalog is preserved; only candidates #1 and #25 are implemented by the new experimental firmware, and neither is yet deployment-qualified. The old 24-action mask and 18+6 proposal remain provisional.

Start here: FINAL_DEMO_GUIDE.md; FINAL_PROJECT_STATUS.md; FINAL_RESULTS_SUMMARY.md. Start_Final_Project.bat starts a local server only; Run_Final_Demo_Offline.bat exercises the new learner with isolated synthetic evidence; Run_All_Tests.bat runs software regressions. Close with Ctrl+C. Hardware workflows need the exact reviewed plan in Documentation/Final_Hardware_Approval_Plan.md.

Restored setup essentials: SX1278 VCC→3V3,GND→GND,SCK→18,MISO→19,MOSI→23,NSS→5,RST→14,DIO0→26. Never use5V for the radio. Confirm module supply/antenna arrangements physically before any operation. Optional legacy GPS wiring is in Documentation/Hardware_Setup.md; the new final firmware does not need GPS. Actual current COM mappings are unverified.

Environment: existing isolated CPython3.13.5,pip25.1.1,pySerial3.5; no new dependencies. Use .venv/Scripts/python.exe, not a global interpreter. Arduino CLI1.5.1/core3.3.11 and explicit project LoRa candidate library compile the new pair; installed libraries and old firmware remain unchanged. Final sources/images/manifests: Firmware/Final_Demo. Deployment pairing material stays local; rotate/rebuild both nodes before public redistribution.

Storage: original Data/Raw and all prior results/backups remain immutable. Runtime/Final has separate physical/synthetic learning stores, raw journals, immutable checkpoints and consumed approvals. Results/Final contains versioned test/synthetic receipts. No legacy historical data is automatically used as a physical reward. The full72catalog and provisional action mask are preserved.

Modes: default OBSERVE ONLY; SUPERVISED requires explicit trial approval; ARMED AUTOMATIC requires separate auto scope, bounded arming and qualified actions. Exploration is a further scope. Closing/restarting never restores arming. Stop closes RX; remote activity remains bounded by its firmware lease, not a presumed delivered final command.

Troubleshooting: if the browser cannot bind8770, stop the prior server or use --port8771. If .venv is unavailable, preserve it and consult the original foundation instructions rather than upgrading blindly. Bad serial/build/coverage identity stops the physical path; preserve raw evidence and do not retry hardware. A corrupt store needs verified checkpoint restore to a NEW path.

Manual audit: the shorter Phase8C manual was compared with the archived70-section manual. This version restores runnable launch/setup/dependency/storage/mode/recovery guidance and links technical definitions without reviving old authorizations. Full original material remains byte-exact in [the archived manual](Documentation/History/Phase8B_Live_Before_Phase8C/PROJECT_MANUAL.md). Its old port/status/433.000MHz commands and stop/approval wording are historical, not current procedures. The archive's erroneous literal125 claim is corrected by PHASE_8C_SERIAL_ANOMALY_REPORT.md.

Further references: Documentation/Dataset_Manual.md (field meanings and quarantine); Documentation/Firmware_Protocol.md (legacy grammar only); Documentation/Phase1_Foundation.md; Documentation/Phase2_Data_Pipeline.md; PHASE_3_REPORT.md through PHASE_8C_REPORT.md; SELF_LEARNING_EXPLANATION.md; CONFIGURATION_COST_MODEL.md; HARDWARE_RECOVERY_GUIDE.md; INDOOR_TEST_GUIDE.md; OUTDOOR_TEST_GUIDE.md; FACULTY_PRESENTATION.md.


Desktop delivery verified on 15 October 2026: build `0d5cddfddc11ba30cda535e3`; 79/79 final Python tests, 10 firmware host checks and Python/C++ wire parity passed from the authoritative directory. The Desktop console launcher produced 280 synthetic updates across 12 scenarios, with zero serial opens. See [Desktop verification](Results/Final/desktop_verification.json). No new physical evidence or hardware authorization was obtained.


Current update —16October2026: candidate final-demo-1.0.1 and the separate RX backup/segmented-install guard supersede the old full-flash installation proposal. No hardware has been accessed. Approval A/B remain pending. See Documentation/RX_Installation_Runbook.md, Tools/Hardware/rx_install_plan.json and Results/Final/RX_Installation_Review for exact commands, hashes and tests. NVS/partition bytes are preserved during installation; first boot has a separate Arduino NVS-formatting risk. Existing originals, models, raw data and earlier firmware builds remain preserved.
