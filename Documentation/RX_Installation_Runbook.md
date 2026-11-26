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

# Proposed Approval A2 — manual-entry backup only

**Not authorized yet. Do not run or press BOOT/EN until the user explicitly chooses to proceed. Approval B remains blocked.**

Likely cause: the prior guard retained esptool's 0.1-second SYNC timeout, sent only one SYNC soon after the 0.05-second automatic-reset hold, and discarded any initial boot text. Thus no response may mean premature SYNC or unsuccessful automatic entry; it does not prove firmware damage or distinguish a UART/USB/power issue. A simulated 250 ms response reproduces the timeout weakness. This is an offline diagnostic, not measured board timing.

Manual entry is preferred for the next approved attempt because it removes dependence on the automatic GPIO0/EN sequence. On a standard ESP32, BOOT pulls GPIO0 low; EN resets the chip. GPIO0 low when EN is released selects the ROM serial bootloader. GPIO2 must not be held high. Keep current wiring; do not modify straps or add components for this attempt. References: https://docs.espressif.com/projects/esptool/en/latest/esp32/advanced-topics/boot-mode-selection.html and https://docs.espressif.com/projects/esptool/en/latest/esp32/troubleshooting.html.

After fresh user approval, on the physically identified receiver only:
1. Keep USB connected and Serial Monitor/Plotter closed; confirm COM12, antenna and unchanged wiring/3.3 V supply. Leave COM3 untouched.
2. Hold BOOT. While holding it, press EN for about one second, then release EN.
3. Keep BOOT held for one more second; release BOOT and wait two seconds. Do not unplug or press EN again.
4. Confirm manual entry is completed and authorize one A2 session. The ROM normally remains waiting; no extra terminal check/open is needed. If buttons are absent or labels uncertain, stop and describe them.

Exact command, run once only after a fresh consumed authorization is prepared:

```powershell
$rxRoot = 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project'
& "$rxRoot\.venv\Scripts\python.exe" -B "$rxRoot\Tools\Hardware\rx_backup_manual.py" --execute --approval "$rxRoot\Results\Hardware_Final\approval-A2.json" --output "$rxRoot\Results\Hardware_Final\RX_A_02"
```

Scope: one COM12 open at 115200 baud, 8N1, no flow control. DTR/RTS are deasserted before open. Wait 2 seconds, send exactly one SYNC request with a 3-second first-response window, consume its bounded response packets, verify ESP32 identity/security, upload only the pinned RAM reader, require 4 MiB flash, read/save all 4,194,304 bytes, compare device MD5, calculate SHA-256, inspect partition compatibility, close. Expected 7–10 minutes; parent kills the worker at 900 seconds maximum. No reconnect, retry, software reset, baud change, flash erase/write, application boot or RF/LoRa commands. A protocol allowlist rejects programming/erase/application-run opcodes. A RAM-start acknowledgement error is propagated rather than suppressed. Stop immediately on any port, sync, identity, security, RAM-helper, transfer, digest, filesystem or deadline error; retain evidence. An incompatible partition map blocks B even when the backup itself is verified.

Risks: manual reset interrupts reception; incorrect entry or driver-induced open/close transitions could start old firmware. No zero-incidental-RF claim is made. Flash bytes and NVS are not intentionally written. The successful operation leaves the RAM reader resident; do not reset/boot it afterwards without separate consent. This uses serial protocol writes and RAM upload to read flash; it is not a passive serial telemetry capture.

The new schema rx-manual-backup-1 requires exactly: approval_id (new alphanumeric ID), stage=backup, port=COM12, baud=115200, expires_utc (fresh), max_seconds=900, operator_approved=true, physical_checks_confirmed=true, manual_boot_confirmed=true, reset_to_bootloader=false, runner_sha256 and base_plan_sha256. Include the schema key. The runner hash is c22ecdacceac7fe41112414b3c70fb8d10a64792b1324dfc3019c59f83753c4a. Base plan hash is d97197d4699601821e2fe5c7e756a7a37d7ea08838d0ca2124399dadea021314. Create this one-time file only after fresh consent AND manual-entry confirmation, consume it before opening, use new output RX_A_02, and never reuse the A1 grant. A2 has no install/restore mode. Its source is separate; the reviewed A1 guard and installed esptool remain unchanged.

Offline tests: 57/57 passed, including actual pinned SYNC parsing with simulated delayed responses, no reset/reopen, first-error closure, security scope, single-use authorization, hard deadline and prohibited opcodes. No hardware was accessed. Test logs: Results/Final/Manual_Backup_Tests. Physical success remains unverified.

---

## Earlier A1 failure and installation review (historical; do not rerun)

# Current hardware checkpoint — Approval A failed, 16 October 2026

Approval A was explicitly granted and consumed for one receiver COM12 session at 115200 baud, 8N1, with a 900-second limit. The first reset/SYNC attempt failed with **FatalError: No serial data received.** The guard closed COM12 and both processes exited (parent code 1); no retry, reconnect or additional reset followed. COM3 was untouched. No flash erase/program, LoRa switching or intentional RF command occurred. The receiver's actual boot mode after the failed synchronization is unknown.

No chip/MAC identity, full-flash backup, SHA-256, device digest or current partition compatibility was obtained. **Approval B is blocked.** The consumed Approval A cannot be reused. Fresh explicit authorization and a reviewed procedure are required before any further hardware action. Do not request installation consent until a new backup succeeds and the current partition map is verified.

Current candidate remains final-demo-1.0.1 (RX tag 0x86500617, TX tag 0x5ca2ff63), uninstalled and physically unqualified. The reviewed tool, plan, images, prior backups and raw data are unchanged. No code changed; offline tests were not rerun for this evidence/documentation update. Earlier statements below about pending Approval A or no hardware access refer to the preceding software-only checkpoint.

[Approval A result](../Results/Hardware_Final/RX_A_01/RESULT.md) · [Failure receipt](../Results/Hardware_Final/RX_A_01/failure.json)

---

## Earlier checkpoint and procedure (retained for provenance)

# RX backup and segmented installation — 16 October 2026

**HARDWARE AUTHORIZATION PENDING. COM12 and COM3 have not been opened.** This supersedes the earlier full-4-MiB installation/no-retry proposal. Prior firmware and documents are preserved. Approval A and Approval B are separate, single-use grants. B is requested only after A succeeds and its actual board identity/backup are reviewed.

Candidate: **final-demo-1.0.1**, RX tag `0x86500617`, TX tag `0x5ca2ff63`. Exact sources, images, SDK identity and offline build results: [manifest](../Firmware/Final_Demo_1_0_1/manifest.json). Neither build is flashed or physically qualified.

## Commands and authorization

PowerShell variable, used by each command below:

```powershell
$rxRoot = 'C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project'
```

**Approval A — RX full-flash backup and verification only:**

```powershell
& "$rxRoot\.venv\Scripts\python.exe" -B "$rxRoot\Tools\Hardware\rx_flash_guard.py" backup --execute --approval "$rxRoot\Results\Hardware_Final\approval-A.json" --output "$rxRoot\Results\Hardware_Final\RX_A_01"
```

One COM12 open at1152008N1; one automatic reset sequence into the bootloader; one synchronization request. Upload only the standard RAM flash-reading helper. Confirm ESP32/unprotected4MiB flash; read all4,194,304bytes; fsync/save the new full_flash.bin; compare its MD5 against a device-computed whole-flash digest and record its SHA-256; inspect partition compatibility and rollback support; close. No flash erase/program, application boot, RF command or COM3 access. Expected7–10minutes, hard deadline900seconds. Even if the partition layout is incompatible, a verified backup can be retained, while B is blocked.

**Approval B — installation and verification, only after a successful A:**

```powershell
& "$rxRoot\.venv\Scripts\python.exe" -B "$rxRoot\Tools\Hardware\rx_flash_guard.py" install --execute --approval "$rxRoot\Results\Hardware_Final\approval-B.json" --backup "$rxRoot\Results\Hardware_Final\RX_A_01\receipt.json" --output "$rxRoot\Results\Hardware_Final\RX_B_01"
```

One new COM12 open at1152008N1, one synchronization request, no intentional reset (receiver must still be in the serial bootloader/stub). Check its MAC and flash size against A, recheck the complete current flash digest against the verified backup, and reject any mismatch. Require an exact current partition-table match. Write only the three segments below; read the entire4MiB back and compare byte-for-byte to the predicted result, including untouched NVS, partition table, app1, filesystem, coredump and padding. Close without booting the application. Expected8–12minutes, hard deadline1200seconds. No automatic A-to-B transition.

Each approval JSON is created only after explicit human consent with fresh COM12/antenna/3.3V/wiring/SerialMonitor confirmations. The runner requires schema rx-flash-approval-1, a unique approval_id, stage, COM12,115200, expires_utc, max_seconds, operator_approved=true, physical_checks_confirmed=true, reset_to_bootloader (A=true;B=false), exact plan_sha256 and (for B) SHA-256 of A's receipt. No valid approval file is supplied. Each grant is consumed before opening. Missing, expired, modified, reused or cross-stage authority is rejected. Output directories must be new and within Results/Hardware_Final.

Both stages stop on the first port/connection/sync/reset/transfer error, wrong chip/size, enabled secure boot/encryption, identity mismatch, digest failure, output failure or deadline. B additionally stops before writing on a changed backup/current flash or incompatible layout, and after a write/readback mismatch without reflash or rollback. Evidence and partial results remain saved. The worker process is killed at the approved deadline if necessary; OS process termination closes its handles. No extra hardware cleanup command follows failure.

Risks: DTR/RTS/open/close may reset this board despite the requested mode; failed bootloader entry can start old firmware and therefore cannot guarantee zero incidental RF. A disrupts running reception but does not erase flash. B erases the listed sectors and changes the bootloader, OTA selection and app0; power loss can leave an unbootable application requiring restoration. Keep USB power stable. No intentional RF, LoRa runtime commands, autonomous switching or TX USB operation is included. Successful flash verification is not a first-boot/RF qualification.

## Verified segment and partition layout

| Segment | Offset | File bytes | Sectors erased/written | SHA-256 |
|---|---|---:|---|---|
| `RX.ino.bootloader.bin` | `0x001000` | 24,992 | `0x001000–0x007FFF` | `427f96e10c620c4f062dab15da54fc45494d897e8397ae6f3aecc98c42d7e379` |
| `boot_app0.bin` | `0x00E000` | 8,192 | `0x00E000–0x00FFFF` | `f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0` |
| `RX.ino.bin` | `0x010000` | 325,488 | `0x010000–0x05FFFF` | `6e97fa27955d48d1bd12ac4ab931c831fa9ca74d1f929f9c29a01749f2317896` |

Total erased span:364,544bytes, under9% of4MiB. The new app325,488bytes fits the1,310,720-byte app0 partition. Its header and bootloader identify ESP32 (chip0), DIO,4MiB/80MHz flash. esptool's compatibility/security checks remain enabled; force is never used. Existing partition bytes must match the candidate exactly. The3072-byte table at0x8000 is inspected but **not written**. Partition SHA-256: `148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1`.

| Partition | Offset | Size |
|---|---|---|
| nvs | `0x009000` | `0x5000` |
| otadata | `0x00E000` | `0x2000` |
| app0 | `0x010000` | `0x140000` |
| app1 | `0x150000` | `0x140000` |
| spiffs | `0x290000` | `0x160000` |
| coredump | `0x3F0000` | `0x10000` |

NVS is0x9000–0xDFFF and is outside all erase ranges. OTA selection data at0xE000–0xFFFF deliberately changes: supplied boot_app0.bin has a valid sequence1/CRC entry selecting ota_0/app0 with this two-slot map. This is why unverified app-only flashing was not adopted. The archived Phase3 COM11 backup matches this layout, but it is historical evidence only; A must establish the current receiver's actual layout. See [layout audit](../Results/Final/RX_Installation_Review/layout_audit.json).

NVS preservation is verified **through installation/readback**, not promised across a future first boot. Arduino ESP32 core3.3.11 initArduino() may erase NVS on ESP_ERR_NVS_NO_FREE_PAGES or ESP_ERR_NVS_NEW_VERSION_FOUND before setup(); normal new firmware writes only its final-rx namespace. The original complete backup preserves all old settings and partition bytes. Any first boot needs separate approval with that risk explained. No installed Arduino library/core was patched.

## Explicit attempts and failure limits

The installed esptool executable is neither used nor modified. A separate unmodified, pinned esptool5.3.1 source/dependency tree is under Tools/Hardware/vendor. Every file is hashed in vendor_manifest.json; requirements-flash.lock.txt records17 exact versions. Only the runner's process adapts the library: WRITE_FLASH_ATTEMPTS=1, WRITE_BLOCK_ATTEMPTS=1, one _connect_attempt with one SYNC send, and one ClassicReset.reset() call. It bypasses ResetStrategy.__call__ (which retries) and overrides USB metadata enumeration. OneOpen rejects any second open and all ports except COM12. No CLI auto-detection, retrying write wrapper, differential reflash or force option is used. Stock protocol parsing may consume bounded response packets (including8 SYNC replies) without resending the request; the supervisor supplies the absolute stage deadline.

The plan binds the runner, vendor manifest, config and firmware hashes. Fault tests call the **actual pinned esptool write-flash loop**, inject a serial disconnect, and verify exactly one image/block attempt with no connect/open call. Separate tests cover reset/sync failure, port rejection, backup/after-image corruption, changed MAC/flash, partition mismatch, deadlines and approval reuse. Previews omit --execute and make no hardware access.

## Recovery

On failure: stop and preserve every log/image; do not reset, retry, reconnect or automatically restore. B never destroys the backup file. A records whole-flash SHA-256 and device-matching MD5; B binds the hash of A's receipt. A failure before a verified backup blocks installation.

With a **fresh separate restore approval**, and only while still in the bootloader:

```powershell
& "$rxRoot\.venv\Scripts\python.exe" -B "$rxRoot\Tools\Hardware\rx_flash_guard.py" restore --execute --approval "$rxRoot\Results\Hardware_Final\approval-restore.json" --backup "$rxRoot\Results\Hardware_Final\RX_A_01\receipt.json" --output "$rxRoot\Results\Hardware_Final\RX_restore_01"
```

Restore verifies the backup SHA-256, same board MAC/unprotected4MiB flash, writes the saved complete4MiB image (restoring bootloader, partitions, settings and application), then reads all4MiB back for exact equality and checks the device digest. Max1200seconds, no retry/reconnect/reset/app boot. If a new reset is required, stop and prepare a separately scoped operation. A completed restore does not authorize booting the old firmware, which may transmit. Full-flash restore is explicitly more destructive than segmented installation and is never implied by A or B.

## Architecture and RF review

The laptop retains the separately versioned constrained contextual cost learner, strict authenticated F1 evidence gate, qualified-configuration/approval gates and persistent SQLite experience/checkpoint history. Only valid attributable outcomes from actually applied configurations can update physical learning. Synthetic experiences stay separate. TargetPDR0.90, confidence/minimum-session evidence, measured-outcome provenance, cost proxy, dwell/hysteresis and bounded exploration remain covered by regression tests. No new physical experiences or demonstrated physical improvement are claimed.

Both radios boot PASSIVE RX/DISARMED. Version1.0.1 adds an explicit armed latch to the actual transmit path; startup, STOP and expired sessions cannot gain RF permission because of signed millis rollover. RX RF requires an explicit bounded ARM command through the authorized host path; remote TX requires a matching authenticated fresh SESSION_START. The USB interface assumes a trusted local operator: someone bypassing the host and deliberately issuing ARM is outside this approval model. This is not a claim of tamper-proof firmware or a physically verified RF inhibit.

Both radios implement authenticated session/boot/transaction identities; propose/ACK/commit; commit acknowledgement transmitted on the old PHY before switching; register readback; APPLIED/LINK_VERIFY/LINK_OK;15-second verification timeout; at most180-second trial leases and1800-second RF session expiry; common config25 recovery and passive restart. Lost commit/ack/link responses and register failures recover through bounded local timers, without TX USB dependence. Host STOP is local; a disconnected remote TX may continue its already-approved bounded lease until expiry. Bench tests must establish actual RF timing, register/LDRO behaviour and loss/recovery before any deployment qualification.

Official references: [esptool configuration](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/configuration-file.html), [ESP-IDF OTA selection](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/ota.html). Installed source inspection additionally covers Arduino core esp32-hal-misc.c initArduino(), platform.txt flash offsets, and the exact vendored esptool loader.py/cmds.py/reset.py. Sources and actual test receipts take precedence over prior shorthand descriptions.

## Executed offline verification

Offline verification completed16October2026: **117/117 current Python regressions passed**, including38 flashing-guard tests; **15 firmware host groups and Python/C++ wire parity passed**. The unchanged historical suite ran906 tests:903passed and3expected archived-recorder failures. Total1,023unique Python tests,1,020passed,zero unexpected failures in final passing runs. Both final-demo-1.0.1 targets compiled. No hardware was accessed. See Results/Final/RX_Installation_Review/acceptance.json and Results/Final/tests-1792142981096817300.json.
