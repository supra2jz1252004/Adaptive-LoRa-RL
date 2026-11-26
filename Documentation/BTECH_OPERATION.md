> **Current checkpoint — 20 October 2026 evening:** Both FULL72 installations and original 4 MiB backups already passed; do not repeat them. All72 remain implemented. Earlier six real FULL72 #1 packets are preserved; zero complete new learning windows, five original-profile updates retained. Latest RX COM8 checks returned repeated `e0` only and stopped with zero writes; TX COM3 was not accessed. New FULL72 launcher, window-progress display, bounded invalid startup stream and 49 passing focused tests are complete. Independent ACCEPT/REJECT/HOLD/OVERRIDE control and target-only learning pass software integration tests. FULL72 commissioning0, RF-qualified0, autonomous-eligible0; automatic physical adaptation not yet verified. Current instructions and every change: `Documentation/PORTABLE_FIELD_OPERATION.md`; concise context: `Documentation/CODEX_HANDOFF_LATEST.md`; evidence: `Results/Portable_Field_20261020/verification.json`. Earlier checkpoints below are historical and their backup/installation-pending claims are superseded.

---

# Practical B.Tech operation — 20 October 2026

## What is fixed now

RX COM12 entered the ROM bootloader and answered the **fourth** SYNC request at 115200 baud. ROM identity was `0x00f01d83` (ESP32). It then returned to its existing firmware, passed LoRa initialization and all printed register checks, and reported `PORTABLE_V2,RX,0,1`. One serial session lasted 26.07 seconds and closed. COM3 was not opened. No RAM helper, flash operation or RF command was used.

The previous one-SYNC guard stopped too early for this board. The correction uses Espressif's bounded handshake: at most five SYNC requests within one connection/reset; stop after success. Only no-response errors allow the next SYNC; corruption or disconnection stops immediately. This is not permission to reconnect, repeat failed flash transfers or retry radio switches. The exact underlying timing/USB cause is not proven. Installed esptool/vendor files were not modified.

Evidence: [actual diagnostic and normal boot](../Results/Portable72_20261020/RX_Diagnostic_20261020T084726Z/result.json), [serial trace](../Results/Portable72_20261020/RX_Diagnostic_20261020T084726Z/operation.log).

## Simple operating rules

| Work | What is needed |
|---|---|
| Edit, compile, software tests, dataset inspection | Existing PC/tools. No RF paperwork, engineer or lab. Run affected tests only. |
| Disarmed USB STATUS or RX-only dashboard | Correct port, closed Serial Monitor, one explicit launch. No RF qualification. |
| Complete flash backup | One backup-only approval may cover both boards sequentially. Preserve the files and digest receipts. No lab. |
| Firmware installation | Verified backups, actual partition compatibility, then separate RX and TX flash approvals. No RF qualification while disarmed. |
| RF packets, commissioning or automatic switching | Applicable equipment/antenna/power/duty evidence and explicit operating scope. Safety Supervisor always active. |

No external professional is inherently required to run the project or review complete supplier evidence. Do not create an approval file for every ordinary action. A recorded approval reference and unique operation folder are sufficient for the prepared backup workflow. Keep raw scientific observations, learner updates, firmware backups and actual hardware error logs; do not duplicate the entire serial flash stream alongside the same backup. Existing records stay unchanged.

## Dashboard now

From Command Prompt in the project directory:

```bat
Start_Legacy_Live.bat --rx-only --rx COM12 --seconds 120 --scenario usb-status-only --serial-approved
```

This explicit read-only launch skips the redundant `READ COM12` prompt using the existing option. It sends no serial commands, ARM or SET. Leave the current profile at its default `PORTABLE_V2`; use `--firmware-profile PORTABLE_V2_FULL72` only after installation. Closing/opening serial may affect reset lines. A disarmed receiver correctly shows status without generating new packet measurements or learning.

## Next: backups, then installation

**Not executed under the diagnostic-only authorization.** Request one fresh approval covering RX backup first and TX backup second, with fresh STATUS identification, one connection/bootloader reset per backup, up to five SYNC requests, RAM-only reader, complete detected flash capacity, device digest plus file SHA-256, and normal boot after successful backup. Maximum 900 seconds per board. Stop if RX fails; never start TX after a failed RX backup.

Prepared commands, run from project root **after that approval**:

```powershell
.\.venv\Scripts\python.exe -B Tools\Hardware\portable_preflight.py --ports COM12 COM3 --execute
# Use the NEW evidence folder printed above, not an old failed folder.
.\.venv\Scripts\python.exe -B Tools\Hardware\portable_backup.py RX --folder "<NEW_FOLDER>" --execute --approval-reference "<FRESH_BACKUP_APPROVAL_REFERENCE>"
# Run only after RX backup reports success:
.\.venv\Scripts\python.exe -B Tools\Hardware\portable_backup.py TX --folder "<NEW_FOLDER>" --execute --approval-reference "<SAME_FRESH_BACKUP_APPROVAL_REFERENCE>"
```

These backup tools contain no flash installation or erase implementation. On an error they close and stop; if failure occurs in the bootloader, report that state rather than claim normal operation. The separately approved installation must:

1. Decode actual partition MD5/table, OTA selection and active valid application from both full backups. Inspect bootloader/app headers, flash size/mode/frequency and chip compatibility. **These facts have not yet been read from flash.**
2. Confirm the unchanged FULL72 candidate fits the actual selected application partition and works with the installed bootloader. Derive offsets from evidence; do not assume `0x10000`.
3. Obtain `APPROVE RX FLASH`, write only the verified RX application region, verify actual flash readback, then confirm FULL72/RX/disarmed/#1 and startup register checks.
4. Obtain `APPROVE TX FLASH` only after RX passes; perform the corresponding TX steps. Preserve bootloader, partitions, NVS and OTA metadata; stop if compatibility requires replacing them. No merged-image/full-chip erase or automatic rollback.

Do not repeat already-passing firmware builds. The candidate paths/hashes remain in [IMPLEMENTATION_72_CONFIGURATIONS.md](IMPLEMENTATION_72_CONFIGURATIONS.md). Source backups and old flash evidence remain intact.

## RF evidence without a blanket lab requirement

The relevant published Indian entry covers 433.05–434.79 MHz, up to 10 mW ERP and 10% duty cycle, with its equipment/EN 300 220 conditions. This is the existing project gate, not a new certification program. [DoT rule](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf).

Manufacturer documentation identifies Ra-02 as SX1278-based, operating around 433 MHz with a 3.3 V supply. The current product page gives a maximum output specification; it does **not** identify your attached antenna gain or guarantee an output-error bound at every 10/14/17-dBm register setting. An older sheet's maximum-power tolerance must not silently become a tolerance for all settings. [Ai-Thinker Ra-02](https://docs.ai-thinker.com/en/Ra-02/index.html), [older product specification](https://docs.ai-thinker.com/_media/lora/docs/c048ps01a1_ra-02_product_specification_v1.1.pdf).

The smallest missing inputs are the actual module/antenna purchase links or part numbers, antenna maximum gain, and supplier output/conformity documentation applicable to the supplied module and operating settings. Ask the seller for those documents first. No new measuring equipment is required merely to gather them.

Use a supported conservative bound for each enabled setting:

`ERP upper dBm = conducted output upper dBm + antenna maximum gain dBi - 2.15 - guaranteed minimum feed loss dB`.

For a documented passive feed, taking zero loss is conservative; do not require a cable-loss measurement when that worst-case assumption suffices. Both ends need coverage because RX sends control messages. Keep 14/17 dBm and any other unsupported setting blocked. The fixed 433.920 MHz center and nominal 125/250 kHz bandwidths fit the band; nominal bandwidth alone is not evidence of spurious-emission conformity. Retain the existing cumulative DATA/control/retry airtime budget. Supplier conformity/test evidence can address applicable equipment requirements; if it does not, identify the specific unresolved requirement instead of declaring all work lab-dependent.

All 72 actions, existing persistent learner, independent supervisor, GPS, RX-only dashboard, portable power-bank TX and real-data recording remain implemented and unchanged. Installation and successful RF commissioning are still needed before claiming autonomous physical adaptation.

## Changes and focused checks

- `Tools/Hardware/portable_rx_diagnostic.py`: simple bounded diagnostic, normal-boot restoration and actual STATUS verification.
- `Tools/Hardware/portable_backup.py`: prepared existing backup runner moved into the project; corrected handshake, explicit fresh approval reference, preview default, no duplicate raw flash capture, verified RX prerequisite before TX.
- `Tools/Hardware/portable_preflight.py`: existing identity/artifact check moved into the project with explicit current ports and preview default.
- `Tests/Unit/test_portable_backup_handshake.py`: five offline regressions, including observed fourth-SYNC success, limit exhaustion, corruption and disconnection.
- This guide, maintenance README, field guide, latest handoff, RF guidance and status/change-log pointers were updated. Working application, Safety Supervisor, learner, firmware and datasets were not rewritten.

Results: actual RX diagnostic **PASS**; five focused regressions **PASS**; read-only CLI acceptance and maintenance previews **PASS**, without further port access. No firmware builds or historical full suites repeated.
