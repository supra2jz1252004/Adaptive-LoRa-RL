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

# Current checkpoint — Runnable legacy live observer; fresh paired-port approval pending

17 October 2026: `Start_Legacy_Live.bat` now launches the WirelessConfig collector and local dashboard. Both ports are selected at launch, 115200 baud/8N1; one open per selected board, bounded collection (default 120 seconds), no retries/reconnects or commanded resets. Radio control is disabled. No hardware was accessed for this implementation. All earlier hardware approvals remain unusable; never infer current COM roles from older checkpoints. Bootloader and firmware-deployment work is stopped by user direction.

Real paired observations feed the existing persistent contextual-bandit learner only after strict parsing, matching TX completions, receiver status and a later matched RX watermark. Missing CONFIG_STATUS leaves learning withheld; optional `STATUS\n` is a separately authorized seven-byte RX serial write, disabled by default. Sample data has its own evidence domain and store. Existing learning algorithms, candidate set, 72-config catalog, firmware and research datasets remain preserved.

Verification: 51 distinct focused tests passed (28 collector/bridge/application tests and 23 existing learner/store regressions), no remaining test failures. The actual launcher completed its offline sample with 8 updates, 75/80 synthetic receptions across closed windows and one censored TX tail, zero serial opens/writes; exit code 0. HTTP dashboard/state/stop tests and JavaScript syntax check passed. Visual inspection was unavailable because browser automation is disabled. No physical learning or reliability result is claimed.

Latest reproducible sample: `Runtime/LegacyLive/samples/sessions/legacy-20261017T104006-1a290691ab42/` (result, source/version manifest, raw chunks/lines, windows, checkpoint and verified SHA-256 manifest). See the launch instructions at the top of `PROJECT_MANUAL.md`. Next action requires fresh permission for one 120-second read-only paired RX/TX session, after confirming actual COM roles, antennas/wiring and closed Serial Monitors/Plotters. Opening/closing USB serial may still cause an incidental reset despite inactive DTR/RTS; no reset is commanded. No STATUS, SET/CFG, flash or radio-control authority is included.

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

# Working pair and active deployment procedure — 16 October 2026

Deadline: 20 October. RX COM11 and TX COM3 were identified through Windows metadata and physically confirmed by the user. **No port has been opened during this preparation; backup/install/reset/RF permission is pending.** All earlier A2/A3 and COM12 proposals are superseded. This is the active procedure; retain prior failure evidence unchanged.

Exact working sources and settings: [fallback manifest](../Firmware/Known_Working_20261016/manifest.json). All nine copied source/library files match their originals. Snapshot port labels predate the current confirmation; [current USB mapping](../Results/Final/Board_Deployment_20261016/ports.json) takes precedence. The latest Arduino upload board selection, flash size and partition scheme are unknown. These source archives do not replace full flash/NVS backups.

| Item | Working WirelessConfig pair | Final-demo-1.0.1 pair |
|---|---|---|
| SPI / radio wiring | SCK18, MISO19, MOSI23, CS5, reset14, DIO0=26 | Identical; no source-indicated rewiring |
| Radio initialization | SPI.begin, setPins, LoRa.begin; SX127x library | Same sequence/pin mapping; additional register verification |
| USB serial | 115200 baud | 115200 baud |
| Frequency | 433.000 MHz | 433.920 MHz; existing final design retained |
| Data profile | Startup #1: SF7/BW125/CR4/5/10 dBm | #1 and #25: SF7 or SF9/BW125/CR4/5/10 dBm |
| Control profile | SF9/BW125/CR4/5/17 dBm | Initial/recovery #25; authenticated control on current PHY; 10 dBm |
| Sync / CRC / SPI clock | 0x12 / CRC enabled / library 8 MHz SPI | Same; explicit preamble8 and normal IQ |
| RF/serial protocol | Text PKT / DATA; CFG/READY/COMMIT/DONE | 108-byte authenticated LRF1 frames / F1 serial telemetry |
| Startup / GPS | TX sends automatically every2s; GPS UART2 9600 on16/17 | Both passive/disarmed; explicit bounded ARM; GPS not used |
| Recovery | Legacy handshake; RX can apply without hearing DONE | Boot/session/transaction binding; old-PHY commit acknowledgment; register/link validation; finite leases/common #25 recovery |

**Compatibility conclusion:** wiring and radio-interface compatibility are supported by source comparison. The candidate is NOT interoperable with one old WirelessConfig node. Both final images must be installed before final-protocol testing. Both images target `esp32:esp32:esp32`, core3.3.11, a 4 MiB flash map and the pinned project LDRO-corrected LoRa library. Actual ESP32 variant, flash size, partition map, PHY registers and RF behavior remain unverified. Do not assume the successful Arduino uploads used the same target/core/map. Reject a chip/size/map mismatch before installation. LDRO register checks still require the later authorized bench test.

The existing self-learning implementation and switching/recovery code are unchanged. It learns on the laptop from authenticated, complete ten-attempt physical windows, persists real experiences in SQLite and makes confidence/cost-based decisions among qualified #1/#25 actions. It does not train from a recommendation, an unconfirmed switch or synthetic data. The 72-entry catalog and provisional larger action-space designs remain preserved.

## Installation order

1. Fresh RX-only backup authorization and manual BOOT/EN entry; verify full flash, device digest, MAC, current map and rollback capability. No firmware installation is included.
2. After a compatible RX backup, request a separate RX segmented-install approval, then a separate passive boot/telemetry verification. Leave TX unchanged. A mixed old/new pair is expected not to communicate.
3. Prepare fresh TX-only backup approval, then separate TX installation and passive verification. Each stage operates one board and closes its port before the next; never erase/write both boards together.
4. After both passive checks and applicable India/AP, antenna ERP and campus RF checks, separately authorize the existing bounded indoor bench: real packets, register/LDRO validation, coordinated change to #25 and back to #1, verified recovery and packet accounting. Reuse `Application.Final.bench`; no new research phase.
5. Only after bench qualification and separate permission, run the existing persistent cost-aware online learner with real complete observation windows. Preserve physical/synthetic evidence separation. Collect approved indoor sessions, then approved outdoor sessions with scenario labels. Confidence gates require sufficient observations and multiple sessions; do not promise convergence in one short run.

## Next permission: RX backup only

Expected board: COM11, CP210x VID 10C4/PID EA60, USB location 1-1, no USB serial; historical MAC 78:1c:3c:b7:9e:90 must be verified before RAM-helper upload. A mismatch stops; do not silently adopt another device. COM3 is excluded.

Before proceeding, the user confirms RX antenna attached, wiring/3.3 V unchanged, Monitor/Plotter closed and explicitly approves this fresh backup procedure. Then on RX only: hold BOOT, press EN for about one second, release EN while holding BOOT, keep BOOT held another second, release BOOT and wait two seconds. Keep USB connected. Confirm completion before software opens COM11. If buttons are absent/unclear, stop. GPIO0 low at reset selects ROM download mode; see [Espressif boot-mode instructions](https://docs.espressif.com/projects/esptool/en/latest/esp32/advanced-topics/boot-mode-selection.html).

Exact command (once, only after consent and manual-entry confirmation; approval file is not supplied):

```powershell
$rxRoot = 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project'
& "$rxRoot\.venv\Scripts\python.exe" -B "$rxRoot\Tools\Hardware\board_flash_guard.py" backup --role RX --port COM11 --execute --approval "$rxRoot\Results\Hardware_Final\approval-RX-backup-01.json" --output "$rxRoot\Results\Hardware_Final\RX_backup_current_01"
```

Scope: one open at 115200 baud, 8N1, no flow control; DTR=False/RTS=False set before open, no software reset. Wait two seconds, send one SYNC with a three-second first-response deadline, verify classic ESP32/security/MAC, load the pinned RAM-only reading helper, require 4 MiB flash, save all 4,194,304 bytes, verify filesystem readback and device MD5, calculate SHA-256 and inspect partitions. Close without application boot. Expected approximately 7–10 minutes; hard limit 900 seconds including setup. Serial protocol writes and RAM upload are necessary to read flash: this is not passive telemetry capture. Flash programming and erasure are blocked.

Stop at the first connection, identity, security, RAM-helper, transfer, storage, digest or deadline error. No automatic retry/reconnect/reset/rollback. An incompatible partition map blocks installation even if the complete backup verifies. The helper remains resident after success. Manual reset interrupts reception; DTR/RTS are deasserted in software, but driver-induced transitions cannot be ruled out and failed entry could resume the old firmware. No intentional RF/configuration operation is part of this approval.

Generate one `board-flash-approval-1` authority file only after consent and manual-entry confirmation. Bind it to the role/port/USB identity/expected MAC above, stage backup, baud 115200, max_seconds 900, fresh unique ID and expiry, operator_approved/physical_checks_confirmed/manual_boot_confirmed true, software_reset false, backup_receipt_sha256 null, and these hashes:

- Runner: `7e50251a6d542e67f08fb1f8fa7933ccc9a61284ce05d1f50367589bc14dd6ec`
- Firmware manifest: `301105803dfdedb0eb6e81f82796f84f026a3129ac7bab078a7b9bdc00ffd384`

Consume the grant once before opening; the parent and worker independently check USB metadata. Save to the new output above; preserve RX_A_01 and earlier evidence. Review receipt.json/full_flash.bin/operation.log and report identity, SHA-256, digest result and actual layout. **Stop for separate Approval B.**

## Separately approved installation and recovery

Installation requires a successful same-role/port/MAC backup, valid compressed rollback path, exact compatible current partition table and unchanged device digest. Candidate map: NVS 0x9000–0xDFFF; OTA data 0xE000–0xFFFF; app0 0x10000–0x14FFFF; app1 0x150000–0x28FFFF; SPIFFS 0x290000–0x3EFFFF; coredump 0x3F0000–0x3FFFFF. Table at 0x8000 is preserved. Incompatibility stops; no assumption of app-only compatibility.

| Role/segment | Offset | Image bytes | SHA-256 |
|---|---|---:|---|
| Both bootloader | 0x1000 | 24992 | `427f96e10c620c4f062dab15da54fc45494d897e8397ae6f3aecc98c42d7e379` |
| Both boot_app0 | 0xE000 | 8192 | `f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0` |
| RX app | 0x10000 | 325488 | `6e97fa27955d48d1bd12ac4ab931c831fa9ca74d1f929f9c29a01749f2317896` |
| TX app | 0x10000 | 306896 | `d2fee5a57aa277de6d4cd4a459b557de330bb7f640a1fb22df38d7bc2721fd36` |

Candidate partition-table SHA-256: `148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1`. Writing these three segments necessarily erases their sectors: bootloader ends before 0x8000, OTA data ends at 0x10000, RX app erase ends at 0x60000 and TX at 0x5B000. Full 4 MiB readback must equal the expected image, including unchanged NVS/table/other bytes. Future first boot of the Arduino core may modify or format NVS on storage/version errors; the complete backup is the recovery source.

Proposed RX installation command, **not authorized**, only after backup review and a new receipt-bound grant:

```powershell
& "$rxRoot\.venv\Scripts\python.exe" -B "$rxRoot\Tools\Hardware\board_flash_guard.py" install --role RX --port COM11 --execute --approval "$rxRoot\Results\Hardware_Final\approval-RX-install-01.json" --backup "$rxRoot\Results\Hardware_Final\RX_backup_current_01\receipt.json" --output "$rxRoot\Results\Hardware_Final\RX_install_current_01"
```

One open/SYNC, no software reset/reconnect, maximum 1200 seconds; no automatic application boot. Install/restore grants require manual_boot_confirmed=false and bind the exact backup receipt SHA-256. Any physical reset needed after a lost stub connection requires fresh explicit permission; no hidden fallback. After failure, preserve all evidence and stop. Recovery, separately authorized, uses `restore --role RX --port COM11` with the same verified backup receipt and a new restore grant/output, writes that board's complete 4 MiB backup, compares full readback/device digest and closes without boot. Restore can overwrite all settings and is never automatic. TX uses its own verified backup and separate TX/COM3 grant, never the RX image/receipt.

## Offline evidence

Fresh Desktop TX/RX compile exit codes are zero, with only existing LoRa binary-constant deprecation warnings. Build artifacts/logs are under `Results/Final/Board_Deployment_20261016/Builds`; [offline receipt](../Results/Final/Board_Deployment_20261016/offline-ready.json) records exact hashes and comparison to the retained candidate. Rebuilt apps differ only in compile timestamp, ELF SHA and image checksum/digest bytes; bootloaders and partition tables match exactly. The pinned install images were not replaced. [72 focused guard tests](../Results/Final/Board_Deployment_20261016/guard-tests.json) passed; [earlier 136 integration tests, 15 firmware host groups and wire parity](../Results/Final/tests-1792150456251369900.json) passed. No hardware APIs were attempted in those tests. Actual flash layout, passive startup, physical communication, coordinated switching and online learning remain to be verified under separate permissions.
