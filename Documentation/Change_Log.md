# 23 October 2026 - DEMO8 efficiency-recovery improvement

Added per-packet independent recovery rule with five strong samples, rolling10/10 counter steps, target-specific projected headroom and cost hysteresis. Integrated supervisor/executor/dashboard without changing normal RL confidence, learning windows, protective logic or physical safeguards. Production changes: demo8_recovery.py(new), portable.py, portable_live.py, safety_supervisor.py, static/portable_live.html. Added recovery regression/replay files; adjusted one old synthetic walk fixture to remain within4switches. Updated operation/handoff documentation.

81 distinct tests pass (80 initial plus corrected fixture rerun; earlier display-rounding assertion corrected). Historical decision reconstruction gives hypothetical SET00:00:48.772749 IST,180.001888s earlier, no invented responses/success. Raw serial absent; STATUS gate reconstructed from original supervisor evidence. All211 protected files unchanged. No hardware activity. See Results/DEMO8_Recovery_20261023 and the first DEMO8_OPERATION.md section for exact thresholds, limitations and commands.

# 22 October 2026 — DEMO8 protective decisions before learning-window dwell

Added sustained per-packet weak-signal/counter-loss assessment; independently supervised stronger verified targets can bypass the three-window dwell and RL exploration/confidence gates. Normal RL selection timing and all hardware/executor guards remain. Added explicit protective/normal/override decision paths, blocking reasons and dashboard timing. Changed `portable.py`, `portable_live.py`, `safety_supervisor.py`, `static/portable_live.html`; added `demo8_protection.py`, `Tests/Unit/test_demo8_protection.py`, and `Tools/Diagnostics/replay_demo8_protection.py`. Updated operating guide/handoff.

31 focused tests passed. Authentic failed-session bytes produce a hypothetical #1 -> #2 authorization at22:24:31 IST,192.015s earlier; replay ends before any switch outcome. No COM access, firmware/catalog/learner edits or historical record writes. Before-copies, replay and preservation audit: `Results/DEMO8_Protective_20261022`. The user's pre-existing live app continued appending its own records; those changes were retained. New protective operation requires a subsequent real test and is not claimed physically verified.

# 22 October 2026 - DEMO8 administrative gates removed; integrated adaptive launcher

Removed DEMO8-only qualification files/validity/qualified-action/equipment/document/expiry dependencies and obsolete CLI options; removed demo8_policy.py with backup. Joined functional commissioning and RL in one confirmed3300s/four-switch session, all8IDs. Existing firmware, learner, reliability/synchronization supervisor and physical/synthetic separation retained.10focused tests pass; integrated mock path1→2(COMMISSIONING)→1(RL),2verified switches,12persisted/reloaded updates. FULL72 compatibility checks pass. No COM access or RF operations; physical DEMO8 adaptation remains unverified. See current DEMO8_OPERATION.md; older policy entries below are superseded.

# 22 October 2026 - DEMO8 controlled startup and operating-document integration

Reused bounded startup recovery before commissioning/field controls. Added pre-ARM matching STATUS/DATA/register verification and deadline; retained CRC, no retries and all supervisor gates. Added existing-document operating acknowledgment without mandatory JSON; no compliance inference from acknowledgment. Updated launcher/dashboard/operating guide/handoff. Four new focused tests and four affected regressions passed; all23 protected hashes unchanged. No COM access, firmware change, physical retest or fabricated operating record. #1→#3 commissioning and subsequent autonomous field operation are software verified only; actual DEMO8 automatic switching remains unverified.

# 21 October 2026 - DEMO8 implementation ready, not installed

Created matching PORTABLE_V2_DEMO8 firmware derivatives: eight independent SF7..10 / 2,6 dBm IDs, 433.920 MHz/BW125/CR4:5, control rendezvous6, baseline1. Original FULL72 firmware and catalog preserved. Existing contextual bandit, PHY transfer, cold-start rule, supervisor, parser, serial executor and commissioning now use explicit profile mappings; separate DEMO8 real/sample stores prevent history mixing. Added experimental operating policy, one Windows launcher, verified-applied/SET-complete dashboard evidence, build script and acceptance/native tests. Detailed source changes and commands: Documentation/DEMO8_OPERATION.md.

49 focused Python tests pass after updating the old three-profile-count assertion; actual native headers pass8 configuration cases and56 directed protocol/recovery pairs per role. Both Arduino builds pass. Production-controller synthetic walk1->3->4->1 verifies three mock switches and13 persisted/reloaded updates. No COM open/reset/flash/RF occurred. Windows metadata and user confirmation establish RX COM8 / TX COM3. Archived backups and saved partition compatibility verified; explicit per-board flash approval and real acceptance testing remain pending. Original five and FULL72 seven genuine updates remain unchanged. Results/DEMO8_20261021/verification.json and backup_install_readiness.json contain reproducibility and rollback references.

---

> **Current checkpoint — 20 October 2026 evening:** Both FULL72 installations and original 4 MiB backups already passed; do not repeat them. All72 remain implemented. Earlier six real FULL72 #1 packets are preserved; zero complete new learning windows, five original-profile updates retained. Latest RX COM8 checks returned repeated `e0` only and stopped with zero writes; TX COM3 was not accessed. New FULL72 launcher, window-progress display, bounded invalid startup stream and 49 passing focused tests are complete. Independent ACCEPT/REJECT/HOLD/OVERRIDE control and target-only learning pass software integration tests. FULL72 commissioning0, RF-qualified0, autonomous-eligible0; automatic physical adaptation not yet verified. Current instructions and every change: `Documentation/PORTABLE_FIELD_OPERATION.md`; concise context: `Documentation/CODEX_HANDOFF_LATEST.md`; evidence: `Results/Portable_Field_20261020/verification.json`. Earlier checkpoints below are historical and their backup/installation-pending claims are superseded.

---

> **20 October 2026, RX connection fixed:** One COM12 diagnostic succeeded on SYNC #4 and restored BASE/RX/disarmed/#1 with passing radio registers. No COM3, flash, RAM helper or RF activity. Fresh full backups and actual partition compatibility remain pending; RX/TX flashes require separate approval. Practical workflow and changes: [BTECH_OPERATION.md](BTECH_OPERATION.md).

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

Run the existing integrated offline dashboard with `Start_Legacy_Live.bat --rx-only --hybrid-demo`. Exact hardware commands, qualification record, 1500-second supervised/automatic test procedure, recovery and 72-action catalog are in [the handbook](ADAPTIVE_LORA_HANDBOOK.md). Concise continuation: [Codex handoff](CODEX_HANDOFF_LATEST.md). Final hashes/results: `Results/Hybrid_20261019/final_manifest.json`. No further software development phase is required before equipment qualification and bounded physical validation.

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

# Current checkpoint — Targeted legacy TX framing repair (17 October 2026)

The saved session `legacy-20261017T110407-6645838f931d` failed on raw record 1000: **1349 hyphens plus CRLF (1351 bytes)**. It was bytes, nonempty and correctly newline-framed; a 512-byte packet-record check incorrectly rejected separator-only console output. Original capture hashes remain verified. Its 999 headerless completion lines remain unattributed, and packet 159 lacks a completion; replay correctly produces zero TX attempts and zero learning updates. The cause of the repeated startup output is not established by this capture.

The adapter now classifies bounded blank/separator lines separately, retains the strict 512-byte actual-record limit and 2048-byte line/remainder bound, censors only an initial bounded non-record byte fragment, and journals every byte of genuine framing faults without accepting subsequent attempts. Dashboard/result fields expose unattributed startup output. No parser resynchronization invents attempts. Exact saved chunks and altered chunk boundaries are regression fixtures.

**40 focused tests passed**, including 12 framing/capture regressions. The complete launcher passed offline (exit 0; 8 updates from 80 synthetic closed attempts, 75 receptions, one censored tail, zero opens/writes). Evidence: `Runtime/LegacyLive/samples/sessions/legacy-20261017T111146-0c145246b601/`. Dashboard JavaScript syntax passed. Firmware, learner and serial transport hashes remain unchanged; no COM port was opened during this repair. The working sketches, research models and original failed capture were preserved.

Only after fresh permission: `Start_Legacy_Live.bat --live --rx COM12 --tx COM3 --seconds 120 --scenario indoor`. Reconfirm these user-reported roles and closed monitors before use. One open/close per board, 115200 8N1, no writes/retries/commanded resets; incidental USB reset risk remains. STATUS is excluded and needs separate authorization; missing CONFIG_STATUS still withholds learning. No further hardware permission is active.

---

## 2026-10-17 — Runnable paired-serial legacy observer and dashboard

Added `Start_Legacy_Live.bat`, `Application/Final/legacy_serial.py`, `legacy_live.py` and `static/legacy_live.html`; strengthened `legacy_adapter.py` startup alignment, status gating, reset detection, watermark/loss accounting and withheld-window advancement. Added an isolated offline-sample domain in `__init__.py`/`store.py`; the learning algorithm and models are unchanged. Added `Tests/Unit/test_final_legacy_live.py` and corrected monotonically increasing timestamps in the existing chunk fixture. 51 distinct focused tests passed, plus actual offline launcher/HTTP/JavaScript checks. No serial device was opened; no firmware/source fallback, dataset or radio setting was modified. See the top of PROJECT_MANUAL.md for the single launcher and pending 120-second read-only approval scope. Bootloader/deployment work remains stopped.

---

## 2026-10-17 — WirelessConfig online-learning observation bridge

Added a read-only parser/bridge from the preserved WirelessConfig TX/RX serial outputs to the existing constrained learner. Complete paired ten-attempt windows are stored under `LEGACY_WIRELESSCONFIG_OBSERVATION`, separate from final physical qualification and historical datasets. Raw session lines and metadata are written to unique paths. The bridge never opens serial, sends a command, or applies a recommendation. Seven focused unit tests pass, including leading-loss accounting and malformed/duplicate/reset handling. Existing sketches and the 72-configuration catalog are unchanged. The authorized COM3 low-baud diagnostic stopped before port open at USB-identity preflight; no further bootloader troubleshooting is authorized by the user.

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

[Approval A result](../Results/Hardware_Final/RX_A_01/RESULT.md) · [Failure receipt](../Results/Hardware_Final/RX_A_01/failure.json)

---

## Earlier checkpoint and procedure (retained for provenance)

# 14 October 2026 — final software integration

Offline verification completed16October2026: **117/117 current Python regressions passed**, including38 flashing-guard tests; **15 firmware host groups and Python/C++ wire parity passed**. The unchanged historical suite ran906 tests:903passed and3expected archived-recorder failures. Total1,023unique Python tests,1,020passed,zero unexpected failures in final passing runs. Both final-demo-1.0.1 targets compiled. No hardware was accessed. See Results/Final/RX_Installation_Review/acceptance.json and Results/Final/tests-1792142981096817300.json.


Software implementation and offline validation complete; PHYSICAL QUALIFICATION PENDING. Original project goal remains incomplete. No COM enumeration/open/write, reset, flash, RF trial or physical adaptation was performed during this implementation.

Location: India, Andhra Pradesh, VIT-AP University, Amaravati (user supplied). RX COM12 and TX COM3 are user-reported; current mappings have not been independently verified. Every hardware step needs a fresh specific approval. Previous receiver approvals are consumed.

Version final-demo-1.0.0; separately initialized model constrained-contextual-cost-1. The 72-entry catalog is preserved; only candidates #1 and #25 are implemented by the new experimental firmware, and neither is yet deployment-qualified. The old 24-action mask and 18+6 proposal remain provisional.

Offline verification: unchanged historical suite **906 tests, 903 passed, 3 expected archived-recorder failures**; final suite **79 tests, 79 passed**; actual shared firmware C++ state machine **10 host assertion groups**, plus Python/C++ wire parity. No unexpected failures in the final passing runs. Earlier failed development runs are retained. [Historical receipt](Results/Reports/phase8c_tests_workspace_20261014T161907296774Z.json); [final receipt](Results/Final/tests-1791995019921605900.json).

The three historical failures are invalid signal acceptance, TX reset before first accepted reception, and trailing-loss finalization in the archived original recorder. Its source/tests are unchanged. Corrected new paths and preserved leading-loss semantics have passing regressions.

Both ESP32 targets compile offline using Arduino CLI1.5.1, ESP32 core3.3.11, FQBN esp32:esp32:esp32 and the existing pinned project LoRa0.8.0-ldro.1 candidate. TX program306672B/RAM26636B; RX program325284B/RAM26700B. The retained library has two binary-constant deprecation warnings; no new firmware compile errors. Installed Arduino libraries are unchanged.

Deterministic synthetic demonstration: 12 scenarios, 280 valid synthetic experiences/updates, zero physical experiences. Raw input, SQLite history, checkpoint and scenario output are in Results/Final/Synthetic_Demo_01. These establish exercised software behaviour, not measured physical improvement or algorithm superiority.

Added separately versioned final controller/firmware/demo; restored current operational manual guidance; prepared explicit hardware gates. No old result/test/source was rewritten.

---

# Change log — 14 October 2026

Phase 8C offline investigation/accounting PASS. Build `96a077d9bcae0307571071aa`. Corrected the prior derived “standalone 125” interpretation using preserved full raw lines; neither capture contains a literal standalone 125. Physical cause and current firmware identity remain unresolved. Added proposed TX/RX/coverage contracts, synthetic-only accounting, 26 fixtures, 66 checks, console faculty demo and reproducible publication. Full 906-test suite: 903 passes plus three expected original-recorder failures; unchanged helper checks 12/12.

Archived eight living originals before edits. Verified all 2,163 protected prior files; no prior source/test/model/firmware/capture/catalog changes. Updated only those eight living files and added Phase 8C outputs. Receiver COM12 is now user-reported, unverified; historical COM11 provenance is unchanged. Zero hardware access, new RF, firmware/library changes, Phase 8C learning or autonomous control. STOP FOR REVIEW.

## Historical entries — permissions consumed; 125 wording corrected above

# Change log — 13 October 2026
 — live receiver test completed

**LIVE SHADOW USING PARSER 8B.1 — VERIFIED FOR ONE BOUNDED RECEIVER TEST.**  
**COM11 CLOSED. FRESH HARDWARE APPROVAL REQUIRED. STOP FOR REVIEW.**

Update: 13 October 2026, 17:57 UTC. Under fresh explicit authorization, a separate one-shot live runner opened receiver COM11 once at 115200 8N1, read for a host-measured 30.0006234 seconds, and closed once. COM3 was not accessed. No serial writes, commands, retries, reconnects, firmware/configuration changes, intentional RF initiation or autonomous control occurred. The local result server has stopped. The original offline demo and persistent hardware-disabled configuration remain unchanged.

The corrected parser recovered **15 genuine DATA receptions, IDs 1950–1964**, and all 15 reached the SHADOW browser while the receiver was connected. Mean RSSI **-46.733333 dBm** (range -48 to -46), mean SNR **9.90 dB** (range 9.25–10.25). Payload reports SF7/125 kHz/CR4/5/10 dBm and GPS NO FIX, zero satellites. Verified PDR, TX attempts, losses and independent receiver PHY/power remain UNKNOWN. Fixed #27 stayed a reference; rule/Q/DCTS remained unsupported and frozen.

New capture: **424,161 bytes**; 13,315 ignored lines and 13,464 unsupported lines, including 13,197 standalone `125` lines. Repeated diagnostic fragments remain unexplained and are not RF receptions, losses, duplicates or confirmed resets. Raw evidence is preserved separately from the unchanged earlier 9,742-byte capture. Production LDRO/PHY qualification remains unresolved.

Twelve focused software checks passed with zero failures, followed by successful mock browser preflight and independent offline capture verification. Existing application/firmware sources were unchanged; the earlier 840-test result remains historical and was not rerun. No standing hardware permission or reusable live launcher was granted. No phase advancement is authorized.

Report, exact command, all 15 readings, serial audit, live/final screenshots, browser render receipts and hash manifests: [live validation evidence](../Results/Phase8B_Live_Validation/20261013_parser8B1_once/OBSERVATION_REPORT.md).

The four previous living documents were archived byte-for-byte in `Documentation/History/Phase8B_Legacy_Before_Live_20261013/`. The prior offline compatibility stage is reproduced below as historical context; its "not yet revalidated" status is superseded by this bounded test.

---

## Previous offline compatibility stage — historical snapshot



Phase 8B legacy compatibility software validated. Added strict 12-field legacy DATA parsing while preserving diagnostic RX; CR/LF/CRLF bounded framing; verified disk capture transport; original host-receipt provenance; distinct recorded source/dashboard/console launcher; immutable corrected exports; 55 new tests and a full 840-test guarded regression. Recovered exactly 15 DATA records (1283–1297), mean RSSI -49.466667 and SNR 9.833333. Fixed recorded-view rounding to two decimals after browser review. Original capture/rejection logs and Stage A/Phase 0–8A evidence are preserved. Twelve living originals archived before modification. No hardware was accessed in this continuation. New-parser live SHADOW remains unvalidated; stop for review and new explicit permission.



Authoritative Desktop validation also passed the same 840-test suite (837 passes, 55 new, 782 prior, three expected archived failures), and the actual recorded demo console/export launcher exited successfully. See `Results/Reports/phase8b_legacy_desktop_verification.json`.



## Earlier record — retained as history



# Change log



## 10 October 2026 — Phase 8B Stage A / receiver0.8b.0



**Phase 8B Stage A PASS — software-only receiver integration. 10 October 2026.**



Build `d22f013f204cb7b9fa2b96f8`; software0.8b.0, receiver event/configuration schema8B.0. **Stage B NOT AUTHORIZED. The whole of Phase8B is not complete.** Default hardware_enabled=false; no serial device is initialized at import, construction, source selection or startup. The original Phase8A engine, assets, frozen policy adapters, tests and publication `23b056dae8a7a24548aafa17` remain unchanged.



Added ReceiverTransport, MockSerialTransport, gated ReadOnlySerialTransport, strict incremental parser, ReceiverEventAdapter, LiveShadowSession, a third LIVE_RECEIVER mode and a receiver panel on the existing localhost dashboard. Selecting the mode alone stays DISCONNECTED / WAITING FOR HARDWARE APPROVAL. The explicit mock launcher/button runs only synthetic serial bytes and displays **MOCK SERIAL TEST — NOT PHYSICAL MEASUREMENT**. The Stage A UI/CLI contains no hardware connect/configure/flash control.



Supported source profile is the saved Phase3 diagnostic0.1.1: BOOT, STATE, RX, REG, POST_BEGIN_DEFAULTS, STOPPED and ERROR. Current physical firmware is unverified. RX has receiver boot/configuration/uptime/payload/RSSI/SNR, but no packet ID, TX boot or reliable attempt denominator. **VERIFIED PDR: UNKNOWN**; losses, loss bursts, TX attempts, energy and switching cost remain null. Silence/disconnects never create RF losses. Config IDs/tuples remain receiver-local; remote TX power is unknown.



The deterministic fixture contains22 transport records over96 logical seconds: four accepted RX notifications, one duplicate, six rejected/incomplete/unsupported records, a long silence, disconnect, simulated reconnect and receiver reboot. Exact accepted means are-90.25dBm RSSI and0.375dB SNR, synthetic only. Fixed #27 remains a static reference. Rule, frozen Q and frozen DCTS display **INSUFFICIENT EVIDENCE** because no valid PDR/burst context exists. No recommendation changes a source observation, model, radio or applied configuration.



**Tests:785 executed,782 passed, three unchanged expected archived-recorder failures;69/69 new Phase8B tests pass and all713 prior passes remain healthy.** No unexpected failures, errors, skips or unexpected successes. The expected failures remain invalid signal acceptance, reset before the first accepted RX and trailing-loss finalization in the archived original; the new foundation corrections and leading-loss regressions still pass. Prior isolated learner unit tests remain unchanged; no benchmark training/reselection was run.



All **2,029 protected prior files** and **nine archived living originals** match baseline hashes. Prior raw data, firmware/recorder/backups, Stable_Backup, results/models/reports/tests and the72-entry catalog are unchanged. The1,752 rows remain exploratory/historical and all seven tiny quarantined runs retain provenance. The18-core+6-contrast design and learned24-action mask remain provisional. Production LDRO correction/full PHY qualification, durable TX accounting, recovery, electrical cost and independent field evidence remain unresolved.



Existing isolated CPython3.13.5, pip25.1.1 and pySerial3.5 retained; no dependencies installed/upgraded. **Zero hardware enumeration/open/reset, zero serial writes, zero firmware operations, zero RF commands and zero autonomous switching during Stage A.** The passing tests use fake/in-memory serial objects only. Guarded application execution performs no Q/posterior/visit update, discount decay or Thompson sampling.



Desktop delivery and the actual mock-demo/console/test launchers have also been verified. See `Results/Reports/phase8b_desktop_verification.json`.



Run `Run_Phase8B_Receiver_Mock_Demo.bat` (also Start_Project.bat), then open `http://127.0.0.1:8768/`. Console fallback: `Run_Phase8B_Receiver_Mock_Demo.bat --console --export`. Keep both boards disconnected. Export before reset/source changes. The existing Phase8A launchers remain available unchanged.



**Next:** obtain new explicit receiver-only hardware permission and the actual current COM port. COM11 is only the last documented port. Proposed test: receiver USB/antenna confirmed,115200/8N1, one read-only open, no commands,30seconds plus at most one .25s outstanding read, then close. Windows/USB DTR/RTS behavior may reset the board despite inactive presets. Last documented firmware was diagnostic0.1.1 OFF/disarmed/idle and may emit no RX. Stage B runtime wiring/genuine labels must be reviewed after approval; there is no live launcher in this release. Transmitter activity and firmware work need separate permission.



**PHASE 8B STAGE A COMPLETE — WAITING FOR HARDWARE APPROVAL.**



**DO NOT CONNECT, ENUMERATE, OPEN, RESET, FLASH OR OPERATE AN ESP32 WITHOUT A NEW EXPLICIT USER AUTHORIZATION.**



**STOP.**



## Preserved earlier entries — historical



# Change log



## 9 October 2026 — Phase 8A / SHADOW 0.8a.0



**Phase 8A PASS — offline SHADOW dashboard. 9 October 2026.**



Build `23b056dae8a7a24548aafa17`; dashboard 0.8a.0; configuration/event schema 8A.0. Python standard-library HTTP serves one local browser interface on `127.0.0.1` with no external assets or new dependencies. **NO RADIO CONTROL.** Keep both boards disconnected.



The default mock uses seed 8100 and 150 explicit synthetic attempts: STRONG → MODERATE → WEAK → OUTAGE → RECOVERY, 30 attempts each. Playback at 1× takes approximately three minutes. It records 92 receptions, 58 losses and 15 ten-attempt windows. Observed configuration stays #1 independently of all recommendations. Every mock observation/metric is labelled **MOCK / SYNTHETIC — NOT PHYSICAL MEASUREMENT**.



Historical replay preserves 1,752 exploratory rows, 872 receptions, 880 inferred losses, 89 unknown intervals and 89 discontinuities in original encounter order. All seven quarantined runs/20 rows remain present; 1,732 admitted rows form 194 windows (160 complete, 34 partial). **VERIFIED PDR: UNKNOWN**; an explicitly labelled legacy estimate is descriptive only. Rule/Q/DCTS fail closed on this censored history; fixed #27 is a reference.



Fixed #27, observational rule hysteresis, frozen primary Q and frozen primary DCTS recommendations are implemented. No proposal advances observed settings or manufactures post-switch evidence. DCTS displays its zero-feasible-arm fallback warning; Q values are simulator estimates. No physically validated algorithm winner exists. The 72-entry catalog remains intact and the 18+6 proposal/24 learned actions remain provisional.



716 tests executed: **713 passed**, including **84 new Phase 8A tests** and all **629 prior passes**; **three unchanged expected archived-recorder failures**. Zero unexpected failures, errors, skips or unexpected successes.



The immutable publication reproduced identical bytes. Independent audit verified all 1,902 represented attempts, 209 windows and 836 recommendations across the two separate evidence modes. All **1,948 protected prior files** and **nine archived living files** match baseline hashes. Raw data, firmware, original recorder, prior tests/results/models and Stable_Backup remain unchanged.



Existing CPython 3.13.5 / pip 25.1.1 / pySerial 3.5 environments retained; **no added dependencies**. No COM/serial discovery, opening, writing, RF, flashing, firmware compilation/change, model retraining, Q/posterior updates, discount decay or autonomous switching occurred in the application. Prior isolated regression fixtures still perform their original synthetic learner tests; no benchmark retraining was run.



Desktop delivery verified with the actual demo/console/test launchers in its retained isolated environment. See Results/Reports/phase8a_desktop_verification.json.



Launch `Run_Phase8A_Shadow_Demo.bat`, then open `http://127.0.0.1:8768/`. Console: `Run_Phase8A_Shadow_Console.bat`. Full report: [PHASE_8A_REPORT.md](../PHASE_8A_REPORT.md). Guide: [Phase8A_Demo_Guide.md](Phase8A_Demo_Guide.md). Exact changes: [Phase8A_File_Changes.json](Phase8A_File_Changes.json).



Single next step: After separate review and explicit Phase 8B/hardware authorization, build a receiver-only SHADOW adapter against the event contract, with boot/session and denominator uncertainty preserved and no radio commands or model updates. Do not connect or flash hardware during this review.



**STOP FOR REVIEW. PHASE 8B NOT STARTED.**



## Preserved earlier entries — historical





## 8 October 2026 — Phase 7 / comparison 0.7.0



**Phase 7 PASS — offline reliability-first comparison. 8 October 2026.**



**SIMULATED — NOT PHYSICAL MEASUREMENT.** **NO PHYSICAL RELIABILITY GUARANTEE. NO AUTONOMOUS DEPLOYMENT APPROVAL.**



Immutable build `b1e7bc2990b31fde6a970d0e`. All eight frozen primary controllers match the verified source results. #66 leads observed PDR (69.653%) and target-window fraction (56.481%); UCB is cheapest (64.463 ms) but weak on delivery. #27 matches/slightly exceeds Q/DCTS aggregate PDR at 246.784 ms and zero switches. Rule remains the explainable adaptive reference; Q and DCTS remain research comparators.



Q switches 382/420 times (31.833/session), versus rule 60/420 (5/session); 43.041% of Q entries remain unvisited. DCTS has 9/12 contexts and 198/288 cells ever updated but only 50 retained effective observations, zero feasible cells, 417 highest-mean fallbacks and three negligible-evidence choices. Sensitivities remain separate from official primaries.



**NO RELIABILITY-QUALIFIED WINNER. NO PHYSICALLY VALIDATED ALGORITHM WINNER.** TEST was already examined in earlier phases; recommendations are exploratory and require independent future evidence. Offline demo ready; real receiver adapter not implemented/qualified; autonomous switching not approved.



632 tests executed: **629 passed**, including **74 new Phase 7 tests** and all **555 prior passes**; **three unchanged expected archived-recorder failures**. Zero unexpected failures, errors, skips or unexpected successes.



Read-only analysis and all five figures reproduced identical bytes. Separate arithmetic audit checked 34,560 saved attempted outcomes, 3,456 windows, 96 controller-sessions, all 168 paired summaries and 48 Pareto rows. All 1,868 protected prior files and nine archived living files remain unchanged. The 1,752 historical rows, seven quarantined runs, raw/firmware/recorder backups, prior results/tests and all 72 catalog entries are preserved. The physical 18+6 proposal and 24 benchmark actions remain provisional.



No project dependencies changed: isolated CPython3.13.5, pip25.1.1, pySerial3.5. Figures use existing bundled Python3.12.14/ReportLab4.4.9, separately recorded. No serial/COM, RF, reset, flash, firmware restoration, benchmark retraining, simulator changes, live SHADOW/LEARN or autonomous control occurred. Existing isolated regression fixtures perform unit updates/episodes only. Boards remain instructed disconnected and were not probed.



Desktop verification passed using its existing isolated environment: the actual Run_Tests.bat and Run_Phase7_Comparison_Demo.bat launchers succeeded. See [verification receipt](../Results/Reports/phase7_desktop_verification.json).



Faculty command: `Run_Phase7_Comparison_Demo.bat`. Tests: `Run_Tests.bat`. Full results: [PHASE_7_REPORT.md](../PHASE_7_REPORT.md). Exact files: [Phase7_File_Changes.json](Phase7_File_Changes.json). Reproduction: [Phase7_Comparison_Protocol.md](Phase7_Comparison_Protocol.md).



Single recommended next phase: After separate approval, develop a recommendation-only SHADOW adapter and mock-data demonstration. Any real receiver connection requires separate explicit hardware authorization. Display fixed #27, rule, frozen Q and DCTS recommendations with rationale/support warnings; send no configuration commands and perform no model updates.



**STOP FOR REVIEW. Phase 8 has not started.**





## Preserved earlier entries — historical





## 8 October 2026 — Phase 6B / bandits 0.6b.0



Added independent DCTS primary and DCUCB secondary with12 contexts,24 provisional actions, Beta(1,1), one fractional observation/window, global discount .98 and deterministic frozen evaluation. Seed7102/epoch40 was selected on VALIDATION. Thirty runs produced360 released checkpoints. Lambda1/.95 and separately trained5/20 sensitivities are retained. All selections froze before TEST; the report explicitly records the departure from the requested primary-TEST-first sensitivity order.



Primary **DCTS_V1**, seed **7102**, epoch **40**, lambda **.98**, window **10**, selected using VALIDATION only. Build `42822a2041c95a6bd4af725c`; model `3d558b4c16318a64d97e4276`; selection `45fb131886418df66e1bc5f7`.



TEST: **2772/4320 received (64.167% PDR); 209/432 target windows (48.380%); 223 below-target and 81 zero-RX windows; 450.350 ms/attempt; normalized cost .198463; mean reward −1.557002; cumulative reward −672.625069; 207 switches (17.25/session).** Post-outage recovery: 12/12, mean 6.833 windows. Degradation recovery: 4/28, mean 3 windows among recovered events, 24 censored.



Coverage: 9/12 contexts and 198/288 cells ever updated. Global forgetting retains total effective evidence 50 from 16,800 lifetime updates. Mean cell evidence .173611, median .000051109, range 0–5.053012. **No primary cell passes the posterior-mean ≥.90 and evidence ≥3 gate.** Frozen TEST therefore uses the prescribed posterior-mean or negligible-evidence fallback.



DCTS matches Q’s aggregate PDR with 31.4% less airtime and 45.8% fewer switches, but meets six fewer target windows. Fixed #27 achieves slightly better delivery and target-window performance at lower airtime and zero switching. Rule, #63 and #66 achieve better reliability but use more airtime. DCTS improves reliability versus #1 at higher cost. These are mixed trade-offs; higher scalar reward does not establish a reliability-first winner.



558 tests executed: 555 passed and three unchanged expected archived-recorder failures. All 120 new Phase 6B tests passed; all 435 earlier passes remain healthy. The final suite has zero unexpected failures, errors, skips or hardware-access attempts.



Independent129600-attempt audit passed; full training/publication repeated identically. The checkpoint JSON tuple/list issue was fixed before final training and TEST; failed pre-release evidence remains preserved. No dependencies were added. All1402 protected prior files are unchanged and nine living files archived. No hardware action or historical counterfactual learning. Exact files/parity: Phase6B_File_Changes.json and Phase6B_Delivery_Record.json.



Desktop verification passed: `Results/Reports/phase6b_tests_desktop_20261008T075611037784Z.json`. The actual test launcher, both Phase6B demo launchers and the frozen Phase6 Q demo completed successfully. Source/model hashes match the workspace. See Results/Reports/phase6b_desktop_verification.json and Documentation/Phase6B_Delivery_Record.json.



After separate approval, perform an offline reliability-first comparison and preliminary algorithm selection using the frozen Phase 5, Phase 6 and Phase 6B evidence. Weigh target-window reliability, recovery, airtime, switching and the primary bandit’s lack of feasible arms. This does not authorize hardware deployment.



**STOP FOR REVIEW. Phase 7 has not started.**







## 5–7 October 2026 — Phase 6 / learning 0.6.0



PASS; STOP FOR REVIEW. Added pure offline tabular Q with the existing exact PDR bins [0,.5),[.5,.9),[.9,1),{1}, trailing burst 0/1–2/>=3, provisional 24 mask, 288 states/6912 entries. First #1 bootstrap observation is counted but not learned. Alpha .1/gamma .5 primary, .0/.9 ablations, epsilon .20→.03 TRAIN only; frozen evaluation epsilon 0.100 epochs, five learner seeds and separate5/20 retraining produce25 runs/250 immutable checkpoints. Validation-only primary selection 6103/epoch 80; TEST gates require the complete frozen selection receipt.



Primary TEST Q PDR64.167%, target49.77%, airtime 656.716ms, mean reward −1.6263,31.83 switches/session. Better than fixed #1 delivery; no aggregate advantage over fixed #27, which matches target rate at much lower airtime and zero switches. Mixed trade-off against rule; no forced winner or test-driven tuning. Coverage 198/288 states and 3937/6912 pairs. All seed/ablation results retained. SIMULATED/NOT PHYSICAL MEASUREMENT, no physical reliability or convergence claim.



438 tests: 435 passes + 3 unchanged expected archived failures;93 new pass. Cache equivalence, chronology, split/model integrity and independent108,000-attempt audit pass. Entire training/checkpoint/publication repeated for identical output. Immutable build b893b9679aa9eba3a6e79438; primary model 369939d72126e22db5615161; selection 362f6fa061a6043b66d2377a. Added no dependencies.1,064 prior protected files unchanged, nine living files archived. No hardware/serial/firmware action, contextual bandit, deep RL or live mode. Historical data stays descriptive with unsupported counterfactual/null reward. Current manual packet examples also restore their original no-space wire spelling.



Exact created/modified paths and delivery parity: Phase6_File_Changes.json and Phase6_Delivery_Record.json. Next only after review: separately approved offline contextual-bandit comparator. STOP FOR REVIEW.







Desktop release verified on 6 October local time: all 438 tests ran, 435 passed plus three expected archived failures; all 93 new tests passed with zero serial attempts. Both saved-evidence demo launchers passed. Environment/source/build and all 250 model hashes match. See phase6_desktop_verification.json and final inventory/delivery receipt. STOP FOR REVIEW.



## 5 October 2026 — Phase 5 / baselines 0.5.0



PASS; STOP FOR REVIEW before Phase 6. Added fixed #1/#27/#63, all 72 TRAIN-only best-fixed selection (#66 frozen), deterministic hysteresis on provisional ladder [1, 27, 63], paired common random tapes around unmodified Phase 4 simulator, comprehensive metrics/session uncertainty and console demo. No thresholds tuned; no physical model changed to make rule win. 30 sessions split 12/6/12, primary 10 plus 5/20 sensitivity, 360 attempts/session; 450 paired controller-session evaluations.



Primary TEST rule PDR 65.625% versus fixed #1 56.81%, #27 64.19%, #63 68.33%, selected #66 69.65%. Rule reduces theoretical airtime 44.87% relative to #63 but loses reliability; #27 slightly exceeds target-window rate at lower cost. No final algorithm winner. All outputs labelled SIMULATED/NOT PHYSICAL MEASUREMENT. Historical rewards remain null/counterfactuals unsupported; optional shadow not added.



345 tests: 342 pass + 3 unchanged expected archived failures; 86 new pass. An initial Windows path-normalization issue was fixed in the new loader and an explicit unapplied-terminal-demo annotation was added. Prior code/tests/Raw/Phase2/3/4/physical evidence/research unchanged. 974 protected prior files preserved; nine living guides/launchers archived under History/Phase4. No dependency added. No serial/hardware access, firmware compilation/upload, RF, restoration or RL/bandit training.



Final immutable build f0435d7a6d09ccdf32268391; retained initial build 0dafb2f1b6390b60c13ec610 has the same numerical benchmark. Phase5_Build_Index.json records final demo/source revision. Full file inventory and delivery parity: Phase5_File_Changes.json and Phase5_Delivery_Record.json. Recommended next step after review: Phase 6 offline tabular Q-learning against the frozen paired baselines.





Desktop release verification: 345 tests = 342 passes + 3 expected archived failures; all 86 new tests pass, zero serial attempts. Faculty launcher passed. Full immutable publication reproduced exactly and the independent trace audit passed. See phase5_desktop_verification.json and phase5_release_acceptance.json in Results/Reports. Final delivery inventory/parity records accompany the release. STOP FOR REVIEW.



## 5 October 2026 — Phase 4 / environment0.4.0



**PASS. STOP FOR REVIEW before Phase5.** Implemented hash-verified observed replay, strict unsupported counterfactuals, past-only state4.0, all72 action interface/provisional subsets, reused Phase3 modeled cost, conservative reward4.0, separately labelled seeded scenario simulation, two offline console demos and immutable publication. No hardware or policy/RL/bandit training.



Replayed44 historical evidence streams;37 non-pilot runs provide361/194/104 windows for5/10/20. Each size preserves1,732 admitted attempts; seven pilots/20rows and89 unknown markers retain provenance. All historical windows censored, hence null reward. No data relabelled formal evaluation. All72 configurations preserved;24sets provisional.



259tests:256pass+3expected archived failures;76new pass; zero unexpected failures/errors/skips. Serial open/enumeration guards recorded zero attempts. Isolated Python3.13.5/pip25.1.1/pySerial3.5 unchanged; no dependency added. Host-only existing PHY oracle/stub tests retained. An initial new unittest fixture name collision was fixed; originals/tests untouched.



Immutable build 908ddd4dc0c315fa6734c059 has19files/21,065,872bytes and reproduced identically.914 prior protected files verified unchanged; nine living guides/launchers archived before edit. Exact inventory/parity: Phase4_File_Changes.json and Phase4_Delivery_Record.json. Older reports/Raw/Phase2/Phase3/hardware backups/research are unchanged.



Prior limited physical LDRO correction and30/30diagnostic observations remain accepted, with theoretical RF airtime, estimated energy, unsafe recovery and incomplete durable production accounting. Simulator is heuristic/uncalibrated; historical counterfactuals unsupported. Recommended next step after review: Phase5 offline fixed/rule baseline protocol.





## 2026-09-24 — 0.2.0 / Phase 2 Data Pipeline



**Authorization:** Phase 1 approved; Phase 2 only. **STOP FOR REVIEW. Phase 3 has not started.**



**Implemented:** versioned schemas and column dictionary, immutable historical/session ingestion, safe boundaries, recovery snapshots and line maps, inherited quarantine/run quality, 5/10/20-attempt windows with partials, grouped split metadata, source lineage and reproducible versioned publication. New recorder sessions retain requested configuration, leading anchor and explicit stop boundary. Existing sources remain unchanged. Phase2_File_Changes.json lists every changed path/hash.



**Results:** all 1,752 historical rows / 44 runs / 872 receptions / 880 inferred misses retained. Seven pilots / 20 rows remain quarantined. Mixed-floor labels are segmented; questionable GPS is retained and flagged. Clean contains 1,752 historical plus 10 simulator attempts, separated by domain. Unknown markers represent 89 historical and seven simulator intervals without known packet cardinality. Historical complete windows are 335/160/69 and partials 26/34/35; each size conserves 1,732 non-pilot attempts. The existing Phase 1 summary lacks proof for one trailing miss, so Phase 2 leaves that tail unknown.



**Verification:** 131 tests: 128 passed, three expected failures in the unchanged archived recorder, zero unexpected failures/errors and zero skips. All 54 new Phase 2 tests pass. No dependencies added. Fault tests use temporary copies. Integrity/delivery receipts record source hashes, independent reconciliation and both project copies.



**Preserved/deferred:** Raw, Stable_Backup, original firmware/recorder/library assets, earlier audit/quarantine/results/session bytes, all 72 configurations, the provisional 18+6 design and unresolved LDRO. No COM access, compilation/flashing, autonomous RF, RL/bandit, dashboard or Phase 3 work. True legacy TX/boot identity, complete denominators and real-TX ledger admission remain later work. Required manuals are synchronized; prior versions are under History/Phase1.



## 2026-09-13 — 0.1.0 / Phase 1 Safe Project Foundation



**Authorization:** Phase 0 reviewed and approved; Phase 1 only. STOP FOR REVIEW before Phase 2. User decisions are recorded in Phase1_Review_Decisions.md.



**Created/modified:** implemented Application foundation modules, Configuration/settings.json, isolated .venv setup, pinned/offline pySerial wheel and source hash, mock launcher, current report/test launcher, 62 new tests, diagnostics/validation and environment records. Updated manual, handoff, status, architecture, testing guide, README and this log. Preserved prior documentation under History/Phase0. Phase1_File_Changes.json is the exact file inventory.



**Behavior:** strict finite signal validation; raw rejected evidence; conservative session/boot/run epochs; legacy leading equation with freshness/config guards; pre-first-reception reset retained even if ID was seen earlier; trailing finalization with explicit simulator evidence and unknown-tail censoring otherwise. Receive-only real boundary and deterministic fault mocks; exclusive per-session JSON journals and structured logs, visible storage errors and cleanup.



**Verification:** 77 tests, 74 pass, three expected legacy failures, no unexpected failures/errors/skips; all 62 new tests pass. All 872 historical received rows parse. Mock end-to-end run saved with SIMULATED provenance. Source/raw/library/catalog/quarantine hashes and dependency wheel verified; separate workspace/Desktop environments recorded. Initial Unicode malformed-input fixture and Windows output-encoding issues were corrected before the passing final run. No physical I/O or firmware tests.



**Preserved:** every original firmware/recorder/raw/library backup and historical derived/quarantine/reference asset; all 72 tuples and provisional action proposal; historical dataset evidence status. No archived-recorder changes, installed Arduino patches, flashing, radio commands, learners or Phase 2 pipeline.



**Remaining:** true legacy boot/attempt identity and physical trailing counts cannot be reconstructed from current wire data; some delayed duplicates/restarts remain ambiguous. Crash-tail recovery and physical serial tests remain later work. Firmware DATA-dependent recovery, post-switch verification and LDRO rounding remain unresolved. No final action selection or formal evaluation results.



**Next:** STOP FOR REVIEW. After separate approval, Phase 2 may implement provenance-preserving ingestion and cleaned/window outputs with explicit censored intervals and source/epoch metadata. No automatic transition is authorized.



## 2026-09-12 to 2026-09-13 — 0.0.1-phase0



**Scope:** user-requested Phase 0 only: inspect, understand, document, verify, research and plan; stop for review. No production source rewrite, raw-data edits, hardware flashing or autonomous control.



**Files added:** exact supplied/related source backups, current-candidate firmware copies, immutable raw CSV, original request, source/library inventories, dataset/run/window/configuration audit tables and quarantine references; offline audit scripts and recorder characterization tests; research originals, manifests, access-gap and compatibility records; PHASE_0_REPORT, PROJECT_MANUAL, CHATGPT_HANDOFF, PROJECT_STATUS, README and detailed Documentation; audit-only Windows helpers and reserved project directories.



**Why:** establish a reproducible evidence base and identify safety/data problems before refactoring or enabling learning. Preserve the working manual system and separate measured, inferred, estimated, simulated and external evidence.



**Findings:** raw counts exactly match the prompt; seven tiny runs/20 rows recommended for quarantine; five runs contain 38 initial lost rows but historical logger provenance is absent. Existing wireless control cannot recover without DATA, applies target without verified new-PHY operation and has index/state ambiguities. Existing recorder lacks trailing/all-loss finalization and strict signal validation, with a pre-first-reception reboot problem. Installed LoRa 0.8.0 integer LDRO arithmetic misses the 16.384 ms boundary for SF11/BW125 and SF12/BW250. Nominal 2 s cadence does not cover long high-SF transmissions.



**Tests performed:** 15 isolated recorder tests:12 passed,3 expected failures documenting those recorder defects. Matrix mapping 72 roundtrips. Source hash/header/count checks. Catalog72unique/18 core/24candidate and 2 ToA regression vectors; Semtech equation page visually inspected. Acquired Mendeley/Zenodo source sizes/checksums and GitHub pinned blobs verified; PDF structures/CSV shapes/ZIP CRC validated. Incomplete initial Zenodo transfers were replaced with matching copies. No device/compile/HIL claims.



**Research:** five requested datasets acquired in bounded forms; no raw IQ/full LoED archive. Four requested full-text papers acquired; two full texts unavailable despite verified metadata. Official current Semtech delivery did not yield PDFs; older manufacturer-authored Rev. 4 copy is a labeled fallback, current revision/AN1200.22 still pending.



**Result:** Phase 0 review package prepared, originals unchanged. Final package integrity and Desktop delivery checks are in Results/Reports/phase0_validation.json and Documentation/Delivery_Record.json.



**Known issues:** all safety/measurement issues remain open until later implemented and tested. No learned model, live modes, replay demo, measured electrical energy or formal held-out comparison exists. Final algorithm/action pruning remain evidence-dependent.



**Next action:** user reviews Phase 0; approved Phase 1 should implement only isolated environment, configuration/logging, strict parser, real/mock transport, session metadata and baseline regression tests. Update manual, handoff, status and this log together at every major later phase.





## 25 September2026 — Phase3 offline PHY/cost, model0.3.0



Phases0–2 approved. Added exact theoretical airtime and explicit radio-current cost models, payload/control/timing/default audit, compiled pinned Semtech reference checks, confirmed12-tuple source LDRO defect and isolated0.8.0-ldro.1 candidate. Added idle manually armed diagnostic source, conservative proposed mobile TX evidence interface, two provisional24-entry action comparisons and exact separately gated physical checklist. No COM/ESP32 build/flash/RF/global library edit, RL or Phase4. Existing recorder/pipeline stays0.2.0.



183 tests:180 pass,3 expected unchanged legacy failures,0 unexpected failures/errors/skips;52 new tests pass. Vendor oracle48,960 cases and72 settings per original/candidate library are internal assertions, not extra test counts. Retained Raw/quarantine/Phase2 outputs, original sources/backups and earlier reports. Archived previous current docs under History/Phase2. Current manual/handoff/status/README/guides/launchers synchronized. Source-addressed artifacts, input/artifact hashes, file-change inventory and delivery receipt support reproduction. STOP FOR REVIEW BEFORE HARDWARE; physical validation, current calibration, durable TX logging and recovery remain pending. Do not finalize action space or start Phase4.





## 4–5 October 2026 — authorized Phase 3 hardware validation



**Phase 3 partially physically validated: Stage A PASS and the authorized Stage B PASS (30 local TX_DONE, 30 matching receptions). STOP FOR REVIEW.** Both original/candidate ESP32 builds and uploads verified using CLI 1.5.1/core 3.3.11/FQBN esp32:esp32:esp32. COM3 TX and COM11 RX. Stage A 20/20 cases passed; boundary LDRO correction reproduced on both boards; Reg01 reviewed without an extra PHY patch. Stage B 30/30 TX_DONE and matching RX; both left disarmed idle/config 1. No production restore.



The prepared probe initially failed ESP32 compilation because RX/TX enum identifiers collided with core pin constants. A separate PhyProbe 0.1.1 copy renames those identifiers only; old source/results are intact. COM3 flash read failed at 460800 baud, then completed at 115200. COM11 candidate upload failed at 115200, then one bounded 57600 retry passed with image verification. Both full 4 MB production backups are retained. A later approval-service usage-limit interruption executed no command; work resumed after the user said Continue. Bulk-transfer root cause remains unproven; 12 READ replies per board and all subsequent RF batches passed without UART failure or unexpected reboot.



183 regression tests executed: 180 passed, 3 expected unchanged archived-recorder failures; 0 unexpected failures, errors or skips. The separate capture checks passed 12/12. Preserved all prior model/publication/raw/backup/global-library bytes, with eight pre-edit guides archived. Added versioned session evidence and exact file/change/delivery inventories. All 72 catalog configurations remain. Both 24-entry proposals remain provisional. The 1,752-row dataset and seven tiny quarantined runs remain exploratory/historical, with Raw and quarantine provenance unchanged. No RL, autonomous selection, production recovery deployment, large campaign or Phase 4 was started. Theoretical RF airtime and estimated electrical energy remain distinct from the measured software command-to-TX_DONE intervals. RF waveform duration, carrier accuracy, current, energy, long-range PDR and final action ranking remain unmeasured. Uniform P payloads contain no wire packet ID; batch/size/order alignment is diagnostic only. Placement, distance and antenna gain were not measured.



Next: Review the completed Phase 3 hardware evidence before authorizing any next phase.





Delivery verification (5 October 2026): the guarded full suite also passed in the Desktop project: 259 tests, 256 passed, three expected archived failures; 76 new tests passed, no unexpected failures/errors/skips and zero serial-access attempts. Both Desktop batch demo launchers completed successfully. The workspace release audit passed 28/28 checks. See Results/Reports/phase4_release_acceptance.json and the two phase4_tests workspace/Desktop reports.


Desktop delivery verified on 15 October 2026: build `0d5cddfddc11ba30cda535e3`; 79/79 final Python tests, 10 firmware host checks and Python/C++ wire parity passed from the authoritative directory. The Desktop console launcher produced 280 synthetic updates across 12 scenarios, with zero serial opens. See [Desktop verification](../Results/Final/desktop_verification.json). No new physical evidence or hardware authorization was obtained.


Current update —16October2026: candidate final-demo-1.0.1 and the separate RX backup/segmented-install guard supersede the old full-flash installation proposal. No hardware has been accessed. Approval A/B remain pending. See Documentation/RX_Installation_Runbook.md, Tools/Hardware/rx_install_plan.json and Results/Final/RX_Installation_Review for exact commands, hashes and tests. NVS/partition bytes are preserved during installation; first boot has a separate Arduino NVS-formatting risk. Existing originals, models, raw data and earlier firmware builds remain preserved.
