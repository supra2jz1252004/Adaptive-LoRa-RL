# Current hardware execution record —5 October 2026

PHY model 0.3.0. **Phase 3 partially physically validated: Stage A PASS and the authorized Stage B PASS (30 local TX_DONE, 30 matching receptions). STOP FOR REVIEW.**

Current user authorization covered Stage A and conditionally Stage B in one request, superseding the historical separate-approval language below. Both passed. Read [the current report](../Results/Hardware_Phase3/20261004_validation_01/HARDWARE_VALIDATION_REPORT.md) and [current handoff](../CHATGPT_HANDOFF.md).

| ID | SF/BW kHz | Reg1d | Reg1e | Original Reg26, both boards | Candidate Reg26, both boards |
|---|---|---|---|---|---|
| 1 | 7/125 | 0x72 | 0x74 | 0x04 | 0x04 |
| 37 | 10/125 | 0x72 | 0xa4 | 0x04 | 0x04 |
| 49 | 11/125 | 0x72 | 0xb4 | 0x04 | 0x0c |
| 61 | 12/125 | 0x72 | 0xc4 | 0x0c | 0x0c |
| 67 | 12/250 | 0x82 | 0xc4 | 0x04 | 0x0c |

Both boards agree on all recorded static fields. Reg01=81 and FRF=6c4000; see [Reg01 review](../Results/Hardware_Phase3/20261004_validation_01/Reg01_Review.md). Both uploads and 20 readback cases passed, then all 30 diagnostic packets completed and matched. The hardware sketch 0.1.1 and its identifier-only correction are versioned in the session; old source remains preserved.

The prepared probe initially failed ESP32 compilation because RX/TX enum identifiers collided with core pin constants. A separate PhyProbe 0.1.1 copy renames those identifiers only; old source/results are intact. COM3 flash read failed at 460800 baud, then completed at 115200. COM11 candidate upload failed at 115200, then one bounded 57600 retry passed with image verification. Both full 4 MB production backups are retained. A later approval-service usage-limit interruption executed no command; work resumed after the user said Continue. Bulk-transfer root cause remains unproven; 12 READ replies per board and all subsequent RF batches passed without UART failure or unexpected reboot.

Both boards are currently disarmed idle/config 1 under the candidate diagnostic. Production restoration is documented but not executed. Theoretical RF airtime and estimated electrical energy remain distinct from the measured software command-to-TX_DONE intervals. RF waveform duration, carrier accuracy, current, energy, long-range PDR and final action ranking remain unmeasured. Uniform P payloads contain no wire packet ID; batch/size/order alignment is diagnostic only. Placement, distance and antenna gain were not measured. All 72 catalog configurations remain. Both 24-entry proposals remain provisional. The 1,752-row dataset and seven tiny quarantined runs remain exploratory/historical, with Raw and quarantine provenance unchanged. No RL, autonomous selection, production recovery deployment, large campaign or Phase 4 was started.

---

# Historical offline plan/audit —25 September2026

The following original text describes the pre-hardware state. Its NOT EXECUTED, unknown-toolchain and separate-approval statements apply to that date, not the completed session above. It is retained for provenance and the unchanged offline acceptance script. Do not treat old command templates as instructions to rerun hardware.

# Minimal supervised physical validation — awaiting approval

Version 0.3.0 · **NOT EXECUTED. STOP FOR REVIEW.** This is a proposed procedure, not authorization. No COM port has been opened, ESP32 firmware compiled/flashed or RF transmitted. No production recovery changes are included.

## Approval stages and prerequisites

**Recommended next approval: Stage A only**, permitting identification of exact boards/core/FQBN and ports, an isolated diagnostic build, explicit two-board uploads and USB register readback with **zero RF transmissions**. Review its build/readback results before Stage B. Stage B is the separate conditional 30-packet RF test below; it needs another explicit approval after resolving the LF-bank discrepancy and any Stage A mismatch. Do not treat Phase3 approval or permission to compile as permission to transmit.

Before any connection/action, record: physical TX/RX labels, ESP32 board model/FQBN and installed core version; TX USB port and RX USB port on the same laptop (no assumed COM numbers); SX1278/Ra-02 markings; wiring and antenna model/frequency; supply method. Both nodes stay USB-connected during this small bench diagnostic; the mobile GPS/power-bank logger is not being qualified. Record the existing flashed-firmware identity if available, otherwise UNKNOWN. Preserve the source backups and previous build artifacts before changing a board.

The original production TX sends automatically after boot. To keep Stage A free of RF, first verify the actual board's documented BOOT/EN sequence and hold it in the ROM download boot mode before applying power/USB; its existing application must not run before uploading the idle probe. If that cannot be assured, stop and revise the plan rather than claiming zero RF. Compilation can be completed with boards disconnected. After the probe is installed, normal boot remains idle.

With power removed, check radio 3.3 V/GND (never 5 V on Ra-02), common ground, SPI18/19/23/CS5, reset14 and DIO0=26. Keep suitable 433 MHz antennas or approved RF loads connected before powering, even for planned readback. Verify regulator voltage/current capability under load and absence of brownout; board specifications and power-bank behavior are not yet verified. Avoid back-powering from simultaneous supplies. Start with several metres of separation to avoid receiver overload, subject to the approved location. Local jurisdiction,433 MHz permission, radiated power/duty constraints and antenna suitability are **unresolved inputs**; confirm them before Stage B. Ten-second spacing is not a claim of regulatory compliance; use an approved shielded/load setup or revise spacing with a reviewed sketch if required.

## Stage A: two builds, two nodes, zero RF

Use the **same** `Firmware/Phase3_Validation/PhyProbe` sketch for TX and RX. First build it against the original archived LoRa0.8.0, then against project-local LoRa0.8.0-ldro.1. Core/FQBN must match the actual board. No global library replacement or automated board/core install is permitted. Arduino CLI is currently unavailable on PATH; these are future templates, not executed commands. An installed Arduino IDE can supply a reviewed equivalent, with explicit library-path evidence.

Example PowerShell command template after filling actual reviewed values (confirm CLI flags against the installed CLI version before execution):

```powershell
$phase3Project = (Get-Location).Path
$phase3Fqbn = '<approved board FQBN>'
$phase3TxPort = '<verified TX COM port>'
$phase3RxPort = '<verified RX COM port>'
$phase3Sketch = Join-Path $phase3Project 'Firmware\Phase3_Validation\PhyProbe'
$phase3OriginalLibrary = Join-Path $phase3Project 'Firmware\Stable_Backup\Installed_Libraries\LoRa'
$phase3CandidateLibrary = Join-Path $phase3Project 'Firmware\Phase3_Validation\LoRa_0.8.0_ldro1'
arduino-cli compile --fqbn $phase3Fqbn --library $phase3OriginalLibrary --build-path "$phase3Project\Results\Hardware_Phase3\<new-session>\original-build" --verbose $phase3Sketch
arduino-cli compile --fqbn $phase3Fqbn --library $phase3CandidateLibrary --build-path "$phase3Project\Results\Hardware_Phase3\<new-session>\candidate-build" --verbose $phase3Sketch
```

Choose a new session directory, substitute its name consistently and retain stdout/stderr, tool/core versions, selected source paths and binary hashes. Confirm the compiler actually selects the intended LoRa.cpp path; any competing library selection is a stop condition. Do not upload after compilation errors or unreviewed warnings affecting correctness. For each approved build, close all monitors and explicitly upload its build directory to each verified port:

```powershell
arduino-cli upload --fqbn $phase3Fqbn --port $phase3TxPort --input-dir '<exact reviewed build directory>'
arduino-cli upload --fqbn $phase3Fqbn --port $phase3RxPort --input-dir '<same reviewed build directory>'
```

This overwrites the boards' application firmware and requires explicit approval. Do not upload an original production sketch during Stage A: it auto-transmits on boot. Open one 115200 baud,8N1 serial monitor per node; opening may reset it. Save complete serial output with host capture time and board mapping to new files. The probe prints BOOT/device/boot/RAM_ONLY and stays IDLE with roleOFF. If BOOT is missing, explicitly approved reset/READ is required; do not guess the boot token.

On **both boards**, for **each library build**, issue `STOP`, then `CFG,1`, `READ`; repeat CFG/READ for 37,49,61,67. Keep roleOFF: do not issue ARM or SEND. CFG temporarily enters receive mode to set explicit header, then returns idle, without RF transmission. Record static readbacks after each command, including Reg01,06–09,0b,0c,1d,1e,20,21,24,26,31,33,37,39,3b,40,42,4d. Reg42 should be 0x12; frequency06/07/08 should be 6c/40/00; sync39=12;20/21=00/08; CRC1e bit2=1; explicit1d bit0=0; PA09=88 at 10dBm; OCP0b=2b; PA_DAC4d=84. Reg26 expected DE/AGC masked0x0c values are below; unrelated/reserved bits are recorded rather than silently discarded.

Original-library Reg26 should have 0x04 for 1/37/49/67 and0x0c for 61 if source behavior matches hardware. Candidate should have 0x04 for 1/37 and0x0c for 49/61/67. Readbacks must agree between both nodes. Confirm the original-source deficit and the candidate change without RF. Capture `POST_BEGIN_DEFAULTS` on each boot: it reads preamble/hopping/IQ fields after library reset/init and before the probe's explicit preamble setter. Expected preamble is00/08 and hopping00; compare IQ/IQ2 with the retained register map. Missing boot capture leaves reset defaults unverified. These observations cover this approved build/reset path, not an unknown historical flashed binary. Inspect normal-IQ/hopping/detection register values against the datasheet and selected library; no unrecorded defaults are assumed physically validated.

**Stage A stop:** save logs/hashes and send `STOP` on both; close ports. Reg01 is expected from this source to be 0x81 when idle, with LF-bank bit3 cleared. Its relevance at 433 MHz must be reviewed against the board/datasheet/errata before RF. A mismatch, brownout, wrong board/library, unknown supply/antenna or unresolved PHY concern blocks Stage B; do not silently patch another register or proceed. Budget approximately 20–30 minutes including verified builds/uploads and manual readbacks; actual setup may take longer.

## Stage B: conditional small RF/timing check

Only after a separate explicit approval and resolved Stage A concerns, use the **candidate library on both nodes**, matched settings set locally overUSB, no wireless switching. All five configurations use433 MHz, CR4/5,10 dBm, explicit header, CRC on, preamble8, sync0x12 and required DE:

| ID | SF | BW kHz | Reason | 32 B ToA ms | 64 B ToA ms | Candidate Reg26 |
|---|---|---|---|---|---|---|
| 1 | 7 | 125 | Ordinary baseline | 71.936 | 118.016 | 0x04 |
| 37 | 10 | 125 | Below LDRO threshold | 452.608 | 698.368 | 0x04 |
| 49 | 11 | 125 | 16.384 ms boundary | 987.136 | 1560.576 | 0x0c |
| 61 | 12 | 125 | Already-enabled LDRO control | 1810.432 | 2793.472 | 0x0c |
| 67 | 12 | 250 | 16.384 ms boundary at BW250 | 905.216 | 1396.736 | 0x0c |

For each ID in exactly 1,37,49,61,67:

1. Send `STOP` to both. On RX send `ROLE,RX`, `CFG,<ID>`, `READ`; on TX send `ROLE,TX`, `CFG,<ID>`, `READ`. Compare tuple, revision, static bits and boot labels before sending.
2. On TX send `ARM,<TX boot_id printed in its current BOOT/STATE>`, then `SEND,32,3,10000`. Only three packets, each exactly 32 ASCII P bytes, nominal 10-second start spacing. Wait for BATCH_FINISHED. Keep RX continuously observing. Re-arm and issue `SEND,64,3,10000` for three 64-byte P packets.
3. Record every TX_COMMAND and TX_DONE/TX_TIMEOUT/ABORTED, payload length, configuration/revision, command/end boot times, resets and host capture gaps. Record RX count, exact payload hex (all 50), bytes, boot/time, RSSI/SNR and readbacks. These payloads have no individual wire ID, so manual batch alignment is only diagnostic, not a deployment-ready TX/RX ledger. Ambient/unmatched packets are retained separately.
4. Require three local TX_DONE records per batch and valid matching-size reception for this close-range sanity test. If any reception is missing/corrupt, stop and investigate; do not silently replace it or claim long-rangePDR. After each batch send `READ` on both. Send `STOP` after the second batch before changing configuration.

Total proposed DATA transmissions: **30**, six/configuration. No ACK/control RF or automated configuration sweep. A SEND batch should finish within 35 seconds; TX's software watchdog is10 seconds per packet. Stop immediately for a timeout, unexpected reset, mismatched registers/configuration, port/log interruption, unexpected RF, overheating or unstable supply. Manual STOP disarms and idles; if unresponsive, remove power safely and preserve logs. Do not retry indefinitely. Allow5–10 minutes for spaced packets plus manual configuration/log checks, approximately 15–20 minutes for Stage B overall.

Compute `tx_done_us - tx_command_us` separately from theoretical ToA and compare qualitatively for gross anomalies. It includes SPI/PLL/ramp and polling/USB scheduling; it is not direct over-the-air airtime. The two node clocks are independent and cannot be subtracted for transit time. A gross >max(50 ms,10%) difference is a diagnostic review trigger, not a calibrated acceptance tolerance. Direct airtime measurement needs a suitable calibrated RF-envelope/spectrum capture method; DIO0 completion alone lacks the RF start edge. Current/battery energy requires independent supply/current instrumentation, not this test.

## Recovery, rollback and resulting evidence

At every stop/end send `STOP`, `CFG,1`, `READ`, `STOP` locally to both; record matching baseline. Rebooting the probe also returns it to idle/#1. Never rely on the DATA-triggered legacy handshake for recovery. Leave boards in the agreed idle diagnostic state unless the user separately approves restoring original application binaries/library to **both** nodes; restoring production TX auto-enables its periodic RF and therefore needs RF permission too. Keep previous/candidate build artifacts and hashes so rollback is explicit.

These checks can validate candidate register selection and short-range operation, not all 72 reliability, mobile durability, recovery safety, measured energy or direct RF airtime. Preserve all logs under a new Results/Hardware_Phase3 session with metadata and a manifest, then review discrepancies. Phase3 becomes only **partially physically validated** after limited register/software-timing checks; name precisely which PHY/configurations were tested. No Phase4 or large campaign follows automatically.
