# WirelessConfig RF candidate 1 — prepared, not RF-qualified

17 October 2026. Matching derivatives of the known-working ESP32/SX1278 sketches. No COM port, reset, upload or RF operation was performed. This is the deployment candidate for the existing live application, not a new learning algorithm.

## Files and preservation

- `TX/Transmitter_RF_Candidate/Transmitter_RF_Candidate.ino`
- `RX/Receiver_RF_Candidate/Receiver_RF_Candidate.ino`
- Each sketch contains an identical `CandidateRadio.h`; keep it beside its `.ino`.
- `manifest.json`: exact source, app/bootloader/partition image hashes, image sizes, build commands, tool versions and test results.
- Existing host integration: `Application/Final/candidate_serial.py` (new), `legacy_live.py`, `legacy_switch.py`, `static/legacy_live.html` (updated). One launcher: `Start_Legacy_Live.bat`.
- Build reproduction: `Tools/Diagnostics/build_rf_candidate.py`. Focused tests: `Tests/Unit/test_final_candidate.py` and `Tests/Firmware/run_candidate_tests.py` with `CandidateNative/` mocks.

The originals under `Firmware/Known_Working_20261016/` AND the user's original `Desktop/IoT/LoRa with RL/` sketches still match the recorded SHA-256 hashes. No changes to `learning.py`, `store.py`, `legacy_adapter.py`, the 72-entry catalog, statistical parameters, installed LoRa library or historical data. Verified pre-edit host files are retained in `Host_Integration_Backup/`. Candidate live observations use `Runtime/LegacyLive/candidate-rf433920-v1/`, separate from the original successful four-update database; do not pool the two RF profiles for claims of reliability.

## Exact candidate behavior

SPI remains SCK18/MISO19/MOSI23/SS5, RESET14, DIO0 26. TX GPS remains UART2, RX16/TX17, 9600 baud. USB serial remains 115200 8N1. Common center is 433,920,000 Hz; bandwidth 125kHz, CR4/5, sync word0x12, CRC, explicit header and eight-symbol preamble. DATA supports only catalog #1(SF7 / 10dBm) and #25(SF9 / 10dBm). CONTROL uses SF9/125kHz/4/5/10dBm. Other 72-catalog entries remain in the project, but NEXT/custom CFG/other SET values are rejected by this candidate. SF11/12 are not enabled: the separate original LoRa 0.8.0 LDRO finding remains unresolved outside this profile; no library patch was made.

DATA cadence is at least 12 seconds; payload ceiling 64 bytes includes GPS. Airtime deferrals create no TX attempt marker or packet-ID increment. A radio failure after a marker leaves an incomplete/uncertain attempt for the unchanged collector. Packet and RX DATA formats remain compatible; TX role status uses `TX_CONFIG_STATUS` to avoid masquerading as RX.

Every DATA/control frame uses the same airtime gate. Each board starts with zero credit, accrues 5% of elapsed time and caps its credit at 1.5 seconds. It reserves the full nominal airtime plus 10% and 15 ms, including the bounded TX watchdog/stop allowance. In the software timing model, any 60 seconds permit at most4.5 seconds (7.5%) and any hour 181.5 seconds (5.042%). Resetting cannot create fresh credit; ARM does not reset it. `RF_TX` records bytes, reserved microseconds and software completion time; `RF_BUDGET` records remaining/cumulative charge. These are software records, not measured radiated emissions. Physical timing and the applicable observation interval still need validation. A public LoRa TxDone callback is attached only for TX and detached before polling RX; missing TxDone causes a bounded fault/sleep, not an infinite wait.

Both boards boot DISARMED with radio asleep, including after incidental USB resets. No startup DATA/control transmissions. Explicit `ARM,RF433920_V1,<30..1800 seconds>` is required per board; the firmware lease expires independently of Python. `DISARM` sleeps the radio. A clean disarm/rearm preserves the last confirmed setting so a later separately authorized learner-selected #25→#1 switch is possible; reboot starts #1. No NVS writes were added.

## Switching and practical recovery

One SET transaction is allowed per armed lease. RX consumes it before sending RF; there are no internal RF retries or repeated copies. Flow: CFG → READY → COMMIT → DONE → real target DATA → CONFIRM → ACCEPT. Existing CONFIG_QUEUED/CONFIG_SENT and TX applied-PHY lines are retained. RX emits CONFIG_SYNCED only after real target DATA and matching ACCEPT. Missing DONE alone can be resolved by target proof; it is never treated as success by assumption. Queue/target-proof waits are bounded 45 seconds; stage waits 1.5 seconds. TX awaiting confirmation sends at most three target probes and then disarms. Failed stages disarm the detecting board and report an error. The host additionally needs fresh STATUS and three distinct paired target packets; candidate verification deadline 58 seconds includes waiting for the next 12-second packet.

Lost final ACCEPT can leave TX at the target while RX disarms; this is detected failure, not guaranteed atomic commit. There is no silent rollback or endless RF retry. On any error/uncertainty: Stop in the dashboard attempts DISARM once on TX then RX and closes both ports. A serial write is not a confirmed sleep acknowledgment. If either board is uncertain/unresponsive, remove power from both; preserve the capture. Never send SET again in that lease. With fresh approval, power-cycle both into disarmed #1 and verify matching role/profile/configuration before rearming. No flashing is needed for this recovery. The independent RF lease is the fallback for host/USB failure, not a substitute for prompt manual power removal on an alarm.

## RF conditions required before ARM

The applicable published wideband exemption lists 433.05–434.79MHz, <=10mW ERP and <=10% duty cycle, with EN300220 and equipment conditions. Faculty project permission is not an exemption from those requirements. [DoT G.S.R.347(E)](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf).

This build's conditional power budget is:

`10 dBm setting + <=2 dB output error + <=2.15 dBi antenna gain -2.15 dB - >=3 dB feed attenuation = <=9 dBm ERP`.

That leaves 1 dB engineering margin below 10 dBm ERP. These are required bounds, NOT measurements of the user's antennas. The university RF lab must verify both assemblies, including antenna gain, maximum conducted power/tolerance and total feed/attenuator loss at 433.920MHz. A calibrated suitable 50-ohm attenuator may be needed on EACH radio; do not assume the existing short cable provides 3 dB loss or alter wiring without an approved lab procedure. If the bounds cannot be demonstrated, revise the budget/profile before activation; never silently label lower actual power as catalog10dBm. Also verify module identity/type-approval applicability, occupied bandwidth, frequency error/spurious emissions, duty cycle and campus indoor/outdoor conditions. The nominal 125 kHz channel fits the band; nominal frequency and register power alone are not certification. Software cannot establish RF compliance.

## Arduino IDE preparation and later installation

1. Open the RX `.ino` from its own folder; its adjacent header must be present. Open TX in a separate IDE window when needed. Leave both original sketch folders unchanged.
2. Reproduce the tested build with Espressif ESP32 core 3.3.11, board **ESP32 Dev Module**, Flash Size **4MB (32Mb)**, Partition Scheme **Default 4MB with spiffs (1.2MB APP/1.5MB SPIFFS)**; other options retain that board's defaults. Libraries: Sandeep Mistry **LoRa 0.8.0**, **TinyGPSPlus 1.0.3** for TX; SPI ships with the core. These are the versions already installed here.
3. Click **Verify** only. Verify/compile needs no selected COM port. Both sketches were successfully compiled with Arduino CLI 1.5.1 and the equivalent FQBN recorded in the manifest.
4. Before any Upload, separately authorize and verify the actual board model, flash size, existing partition map and recovery/backup scope for that specific board. Previous IDE settings remain unknown; a successful 4 MiB compile is NOT proof of the physical layout. Do not assume app-only flashing is compatible. A verified full current flash backup does not yet exist; obsolete A2/old-port approvals cannot be reused.
5. After installation authorization, install/verify RX first while TX is unpowered, then install/verify TX. Never overwrite both simultaneously. Both candidate boards must be installed and verified before ARM; they do not interoperate with originals at 433.000MHz. Upload/reset, bootloader operations and even serial verification require their own described permission. No upload is authorized by this README.

The compiled partition map is NVS0x9000/0x5000, OTA-data0xe000/0x2000, app0 0x10000/0x140000, app1 0x150000/0x140000, SPIFFS0x290000/0x160000, coredump0x3f0000/0x10000. Both apps fit the compiled 1,310,720-byte slot. Normal separate build segments are bootloader0x1000, partition table0x8000, boot_app0/OTA-data0xe000 and app0x10000; they must not be treated as approved writes to an unverified existing layout. NVS preservation depends on that actual map and erase settings. Do not flash the generated 4 MiB merged image; it exists as a build artifact only. Restoration of an original sketch would restore 433.000MHz/17dBm control behavior and therefore also needs separate RF/installation approval; it is not an automatic recovery action.

## Existing launcher

From the project folder, offline only:

```powershell
.\Start_Legacy_Live.bat --sample --candidate-profile --supervised-target 25 --seconds 1800 --no-browser --exit-after-run
```

AFTER actual board/RF verification and fresh authorization, the prepared live command is:

```powershell
.\Start_Legacy_Live.bat --live --candidate-profile --seconds 1800 --scenario indoor --supervised-target 25 --switch-policy comparison --rf-basis "ACTUAL_VERIFIED_RF_PROFILE_REPORT" --recovery-ready
```

This command is NOT authorized now. Enter physically confirmed ports when prompted; old COM assignments are not assumed. Use a real RF verification record, never the placeholder. It proposes one 115200 8N1 session per board, one STATUS on each, verifies correct DISARMED role/profile AND matching #1/#25 settings, then one bounded ARM on RX and only after its acknowledgment one ARM on TX. The requested firmware lease leaves a two-second margin to the host deadline, but it runs from device receipt: delayed USB delivery can shift absolute expiry. Stop/manual power removal remains necessary if timing or acknowledgments are uncertain. Optional dashboard SET is still a separate one-target approval and one click, followed by one RX STATUS. Stop/deadline attempts at most one DISARM on each armed board. Total maximum 8 serial writes including the switch; no serial retries/reconnects/resets. Opening USB may incidentally reset a board. If a board presents original/unknown firmware or mismatched roles/configurations, no ARM is sent.

For initial observation only omit `--supervised-target` and `--switch-policy`; candidate RF activation still needs approval. Original launcher mode remains read-only by default. Candidate live evidence remains isolated from original/synthetic stores. At 12 seconds per packet, ten-attempt windows need roughly two minutes; collect enough valid observations in independent sessions for the UNCHANGED contextual confidence/session/dwell requirements. A subsequent fresh run can use `--supervised-target 1 --switch-policy learner` only if both boards still confirm #25 and the learner supports #1. If either resets to#1, the application must hold; do not fake #25 or weaken the requirements. No physical adaptation has yet been demonstrated with this derivative.

## Verification

74 focused Python tests and 22 native tests of the actual sketch sources passed. Native radio/SPI/serial are mocks; they cover both switch directions, bounded loss/failure paths, role/profile guards, framing, cumulative airtime, lease expiry, partial writes and original-session isolation. The complete offline launcher passed with 11 synthetic updates, zero serial opens/writes and a verified simulated #1→#25 switch. Dashboard JavaScript syntax passed; no claim of visual-browser QA. Exact logs are in `Builds/`, including mock traces. Physical sensitivity, antenna power, TxDone wiring/timing and outdoor performance remain untested. External-library deprecation/fallthrough and shared-header unused-function warnings remain; no compiler errors.

| Role | App image bytes | SHA-256 |
|---|---:|---|
| TX | 293,424 | `c550bbcf810212900da077a44859254ce16d73743f8042af10ebe20ebb9c1bf4` |
| RX | 290,800 | `b43cca66f5d935472aeaec5e396ce05b02f8912b1c07b1f2d717adb1e1045973` |
