# 23 October 2026 - DEMO8 per-packet efficiency recovery

Implemented `EFFICIENCY_LINK_RECOVERY` alongside the unchanged protective path. This is a separate independently supervised rule override, not relaxed RL confidence or a different learning algorithm. It evaluates each fresh unique stable, CRC/register-verified DATA observation. Ordinary RL exploration and evidence-backed decisions retain their existing rules.

Recovery requires five consecutive observations with RSSI >= -90 dBm and source SF-relative SNR margin >= 12 dB, no SNR fall greater than 1 dB across the five-sample streak, and eleven consecutive same-boot/config/epoch counter anchors establishing a rolling 10/10 successful attempt span. Any counter gap blocks the entire span until ten clean steps follow. Weak samples restart the five-sample streak. Source censorship, transitions and switch requests clear all samples. This rolling check does not create training data: the original nonoverlapping ten-attempt learning windows and eight-sample RL features are unchanged. DEMO8 retains eleven bounded samples solely to make the counter check possible.

For each already functionally verified lower-cost candidate, the supervisor projects RSSI as minimum measured RSSI plus TX-power difference, and SNR margin as minimum measured SNR plus TX-power difference minus the target SF reference. Require projected RSSI >= -95 dBm, margin >= 12 dB, no worsening smoothed SNR trend (< -1 dB), and at least 10% cost benefit including the existing amortized control-cost proxy. These projections are engineering heuristics, not measured target performance or statistical reliability confidence. Choose the lowest-cost passing candidate without increasing either SF or power; use an intermediate when #1 lacks headroom. Failed candidate reasons are retained even when another target passes.

Only this qualified recovery path bypasses the three-window dwell and stale completed-window reduction checks. Protection has priority. ARM authorization, STATUS/DATA freshness, register/boot/config/continuity checks, functional evidence, 60-second airtime accumulation, 90-second cooldown, remaining lease, four-switch limit, firmware airtime limits, pending/failed-switch exclusion, SYNCED and three real target verification packets remain. No blind retry or automatic recovery after failure. Four switches may be exhausted before a later return journey; the cap is unchanged.

Dashboard/journal display the recovery mode, five-sample count/span, rolling attempt count, target, projected margin/RSSI, decision time and explicit reasons. Authorized SET and physically verified configuration remain separate. Restart the existing launcher normally to load the software; no firmware changes are needed:

```powershell
& "C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Adaptive_LoRa_DEMO8.bat" --rx COM3 --scenario corridor
```

Validation: 81 distinct tests pass across recovery, protection, DEMO8 acceptance/preflight/serial, independent supervisor, FULL72 and autonomous integration. The prior synthetic walk fixture exhausted four switches before returning even with recovery disabled; only that fixture's weak interval/headroom was updated. Revised mock path: #1 -> #3 -> #4 -> #6 -> #1, four verified mock switches and 11 persisted temporary updates. No physical success is inferred from that simulation.

Historical decision replay: session `20261022T181716-d57d77f27f` authorizes hypothetical #8 -> #1 at **2026-10-23 00:00:48.772749 IST**, **180.001888 seconds earlier** than its actual fourth SET. Five strong observations span60.003s; counters16..26 establish10/10; projected target margin14.25dB and RSSI-91dBm. Existing RL proposes#2; supervisor overrides to#1. Replay stops on its single in-memory SET, with zero new verification events or invented replies. Only one earlier actual #8 learning window is reconstructed into a temporary SYNTHETIC model.

Limitation: raw serial files for this session are empty. Replay uses digest-checked database measurements/payload CRCs and journal decisions, restoring the already verified #8 checkpoint. Exact STATUS frames/timestamps are unavailable; the contemporaneous supervisor journal attests those gates, and replay conservatively substitutes the oldest permitted STATUS timestamp. This is a decision reconstruction, not raw STATUS/serial CRC replay or proof of an earlier physical switch. The original successful #8 -> #1 switch remains historical fact. New recovery hardware behavior has not been tested.

Reproduce offline (from project folder):
```powershell
.\.venv\Scripts\python.exe -B -m Tools.Diagnostics.replay_demo8_recovery --session Runtime/DEMO8/PORTABLE_V2_DEMO8/live/sessions/20261022T181716-d57d77f27f
```

Exact production changes: `Application/Final/demo8_recovery.py` (new); `Application/Final/portable.py`, `portable_live.py`, `safety_supervisor.py`, `static/portable_live.html` (modified). Validation: `Tests/Unit/test_demo8_recovery.py` (new), `Tests/Unit/test_demo8.py` (one synthetic walk fixture updated), `Tools/Diagnostics/replay_demo8_recovery.py` (new). Documents: `Documentation/DEMO8_OPERATION.md`, `CODEX_HANDOFF_LATEST.md`, `Change_Log.md`. Before-copies, replay and verification/preservation summaries: `Results/DEMO8_Recovery_20261023`.

All211 protected files byte-identical, including firmware, learner/hybrid feature code, profiles, protective helper, genuine datasets/databases and commissioning ledger. No hardware access, RF, firmware installation or historical evidence modification occurred.

# 22 October 2026 — Per-packet protective adaptation

DEMO8 now evaluates a protective rule on fresh valid DATA, independently of RL confidence and exploration scheduling. Three consecutive unique, stable, register-verified packets must each show RSSI <= -100 dBm or an SF-relative SNR margin <= 10 dB; alternatively, at least two of the last three counter intervals must show missing attempts. Samples must share TX boot/configuration/epoch, increase in time/counter, and satisfy the existing packet-freshness bounds. One noisy packet does not trigger protection. These warning thresholds and target-margin estimates are engineering heuristics, not measured receiver sensitivity or guaranteed range.

Only this protective path bypasses the three completed learning-window dwell. Normal exploration/efficiency decisions retain their existing timing. The independent supervisor chooses an already functionally verified target with no decrease in SF or power, preferring a smaller airtime increase when its estimated margin is sufficient (6 dB target); it does not blindly choose SF10. Source verification, operator ARM authority, fresh STATUS/DATA, continuity, pending/failed-switch exclusion, startup airtime wait, 90-second cooldown, four-switch limit, lease/airtime bounds and the existing SET/SYNCED/three-target-packet verification remain mandatory. No unsuccessful switch is retried. Training still uses complete 10-attempt windows on actually observed configurations.

`PROTECTIVE_LINK_ADAPTATION` logs and the dashboard show observation count/span, decision time, target and explicit blocking reasons. Normal RL selection and supervisor overrides remain separately labelled. An authorized proposal is not a verified applied configuration.

Focused validation: 31 tests passed, including the real-byte replay of `20261022T165115-9c7b36570f`. The revised supervisor hypothetically authorizes #1 -> #2 at **22:24:31 IST**, versus the original SET at 22:27:43: **192.015 seconds earlier**. Three weak packets span 24 seconds; the next historically recorded DATA was about 12 seconds later. Replay stops at the hypothetical SET, invents no response, and claims no successful switch. Evidence: `Results/DEMO8_Protective_20261022/replay.json`.

No firmware, RL algorithm, catalog, commissioning ledger or historical session was edited. An already-running dashboard continued its own recording; it was not stopped or operated by this repair. Stop that session normally and close its launcher before restarting to load the changed controller:

```powershell
& "C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Adaptive_LoRa_DEMO8.bat" --rx COM3 --scenario corridor
```

New protective behavior is offline verified and still needs physical validation. Earlier dated instructions below are historical where they conflict with this entry.

# DEMO8: build, operate and recover

22 October 2026. Both boards are installed. RX COM3 has genuine STATUS, configuration #1 register/DATA evidence and one persisted update in the preserved startup-recovery capture. DEMO8 automatic physical switching is not yet verified. No hardware access or firmware changes were performed for the preparation below. Older installation commands later in this document are historical recovery references, not instructions to reinstall or evidence of current port roles.

## Current single-launcher operation (22 October)

From the project folder, run:

```powershell
.\Start_Adaptive_LoRa_DEMO8.bat --rx COM3 --scenario corridor
```

Default is one **3300-second adaptive session**, maximum **four SETs**, all eight firmware IDs represented. Type `ARM COM3` at the single explicit confirmation only when intending to operate the radios. No qualification JSON, equipment reference, document, timestamp or certification assertion is requested. `--read-only` retains passive monitoring; `--self-test` runs the focused injected-serial tests without hardware. No automatic reconnect/reset/retry. STOP and the session/switch/firmware airtime limits remain active.

Close Serial Monitor. Keep both antennas attached. Start nearby, with RX USB on COM3 and TX on its power bank at normal startup #1. During the read-only 60-second startup window, if STATUS is absent, press/release RX EN once with BOOT released; do not reset after valid STATUS. When intentionally running the confirmed transmitting session, locally activate TX by holding BOOT three seconds then releasing after normal boot (never BOOT+EN). Disarmed RX can receive its baseline packets. Before host ARM, disarmed DEMO8 STATUS must agree with fresh CRC-valid DATA and radio register readback; missing pre-ARM DATA stops after120s. No firmware installation is needed.

The controller observes baseline #1, selects pending functional trials from **all eight IDs**, and uses the existing supervisor and SET/SYNCED/register/three-target-packet checks. A subsequent complete accepted observation window is required before a PASS. Passes automatically become eligible for RL. Functional discovery alternates with ordinary RL evaluation; every new target gets observation time before another trial, and switch capacity is reserved for RL comparison. Commissioning requests remain `COMMISSIONING_TRIAL`/`automatic=false`; RL requests have `automatic=true`. The controller never substitutes a manually chosen target for an RL proposal. Poor measurements can legitimately cause HOLD.

At most four changes are possible per activation. All eight configurations cannot be newly verified in one session: the same launcher continues from saved functional passes and persistent learning in later bounded sessions. Restart the boards at baseline and locally activate TX for each new intended session. A failed/interrupted functional trial is not automatically retried. Normal operation, observations and learning continue among successfully verified actions within the remaining bounds. Stop TX locally or remove its power at the end; RX STOP cannot instantly silence the portable TX.

DEMO8 no longer uses `scope.valid()`, `scope.qualified`, `load_scope()`, RF_SCOPE_1, operating records, expiry/equipment references or external commissioning approval as control prerequisites. `demo8_policy.py` was removed (before-copy preserved). FULL72 retains its previous behavior. Commissioning records are hardware-observation evidence, not administrative approvals. Functional evidence is indexed by firmware source/profile, not an equipment reference; recheck when changing physical boards or antennas. Physical and synthetic stores remain separate. Functional success is **not regulatory certification**; removing application paperwork does not change applicable radio requirements.

Changed production files: `portable_live.py`, DEMO8 branches in `safety_supervisor.py` and `commissioning.py`, `static/portable_live.html`, and `Start_Adaptive_LoRa_DEMO8.bat`. Updated focused fixtures/tests: `test_demo8.py`, `test_demo8_preflight.py`. Source snapshots and preservation hashes are in `Results/DEMO8_Autonomous_20261022`.

Ten focused tests passed: five preflight/integrated tests, three affected DEMO8 regressions, two FULL72 compatibility tests. One initial missing-DATA fixture erroneously emitted DATA; that fixture was corrected and its test passed. Integrated SYNTHETIC proof: #1→#2 commissioning, then RL #2→#1; two verified mock switches,12 persisted/reloaded updates, eight ranked actions, no physical operations. No genuine firmware/data/model was altered. Actual DEMO8 autonomous physical switching remains to be verified; the genuine205-second #1 reception/learning evidence remains intact.

## What changed

- Added `PORTABLE_V2_DEMO8`, pair identity `0x56495438`, and eight independent IDs in `Application/Final/profiles.py`. FULL72's original mapping and firmware remain unchanged.
- Reused `learning.py`, `phy_transfer.py`, `hybrid_policy.py`, `safety_supervisor.py`, `timing.py`, `portable.py`, `portable_live.py`, `commissioning.py` and `store.py` with explicit profile selection. Added DEMO8 evidence domains in `__init__.py`. Synthetic/real DEMO8 databases cannot be opened as original-profile databases.
- Kept the existing contextual bandit, confidence requirements, independent supervision and SET executor. DEMO8's recorded reward is `PDR - 0.90 - 0.05 * airtime_ms/1000 - 0.02 * relative_RF_output_airtime/1000`. The power proxy uses `airtime_ms * 10^((power_dBm-10)/10)`; it is **not measured battery energy**. Proposals already use these cost weights. Confidence still uses actual successes/failures, never a transferred prediction as extra trials.
- Added `demo8_policy.py` and `Configuration/demo8_session.example.json`: a small experimental session policy instead of RF_SCOPE_1. Functional eligibility comes from saved commissioning passes, not assertions in that file.
- Updated the existing `static/portable_live.html`: active-profile rows, actual RL proposal, verified applied configuration, complete SET writes, verifier packets and subsequent packets. Manual target controls are hidden in DEMO8. STOP remains available. A short write is an attempt, not a completed SET.
- Added `Start_Adaptive_LoRa_DEMO8.bat`, `Tests/Unit/test_demo8.py`, native tests in `Tests/Firmware/PortableNative/run_demo8.py`, and offline build script `Tools/Diagnostics/build_demo8.py`. The old FULL72 test now checks distinct identities for all profiles instead of assuming exactly three profiles exist.

Before-edit copies of shared modules are in `Results/DEMO8_20261021/Before_Source`. No original firmware, raw evidence or genuine learning database was edited.

## Exactly eight configurations

All use **433.920 MHz, BW125 kHz, CR4/5**, explicit header, CRC, preamble 8. DEMO8 IDs must never be translated as FULL72 IDs.

| DEMO8 ID | SF | Power |
|---|---|---|
| 1 | 7 | 2 dBm |
| 2 | 7 | 6 dBm |
| 3 | 8 | 2 dBm |
| 4 | 8 | 6 dBm |
| 5 | 9 | 2 dBm |
| 6 | 9 | 6 dBm |
| 7 | 10 | 2 dBm |
| 8 | 10 | 6 dBm |

Startup/recovery is #1. The existing control rendezvous is mapped to **DEMO8 #6 (SF9/6 dBm)**; every RX and TX control frame uses this bounded power. Both boards boot DISARMED. Firmware retains the empty-at-boot cumulative 5% airtime budget, reservations for all DATA/control/retries, bounded duplicate-safe handshake, 60-minute TX lease, four switches per activation and passive RX recovery. The existing `regWrite(0x01, 0x85)` initialization correction and `if(!done)` TX-completion correction are retained. GPS remains on UART2 RX16/TX17, 9600 baud; radio SPI18/19/23, NSS5, reset14, DIO0 26. No rewiring.

## Build and test evidence

Both sketches compiled for `esp32:esp32:esp32:FlashSize=4M,PartitionScheme=default`. RX application: 290,928 bytes; TX: 289,120 bytes. Exact binaries, SHA256 hashes, partition map and compile logs: `Results/DEMO8_20261021/Builds/manifest.json` and adjacent logs. The installed Arduino libraries were not modified.

Native tests passed **eight configurations and 56 directed switching/recovery pairs per role**, including register corruption, CRC/pair rejection, TX completion failure and the cumulative airtime bound. This tests code with stubs, not RF hardware.

Seven DEMO8 Python acceptance tests plus 42 relevant existing FULL72/supervisor tests pass. The old hardcoded three-profile assertion was updated for the fourth distinct identity and retested separately; initial output and the correction are preserved in `focused_tests.txt` and `profile_count_retest.txt`. Deterministic production-controller walk: **#1 -> #3 -> #4 -> #1**, one ACCEPT, two OVERRIDEs, three verified mock switches, 13 persisted/reloaded synthetic updates. No proposal or safety decision was patched. Missing SYNC, wrong target, bad registers, CRC corruption, link loss and short writes stop without a successful-switch receipt, retry or invented target reward. Automatic commissioning, STOP, independent storage and the actual Windows launcher/page are tested.

From the project root, one offline verification command:

```powershell
.\Start_Adaptive_LoRa_DEMO8.bat --self-test
```

## Historical installation/rollback reference — already installed; do not repeat

Exact sketch paths, each kept with its two matching headers:

- `C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_DEMO8\RX\Receiver_Portable\Receiver_Portable.ino`
- `C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Firmware\WirelessConfig_Portable_DEMO8\TX\Transmitter_Portable\Transmitter_Portable.ino`

Arduino IDE: open the matching sketch; ESP32 Dev Module, 4 MB flash, default partition scheme; verify/compile. **Do not click Upload until that board's installation is approved.** Prefer the prepared application-only binaries to preserve bootloader, partition table, OTA metadata and NVS. Do not use a merged image or erase-flash.

`Results/DEMO8_20261021/backup_install_readiness.json` confirms both archived 4 MiB backup hashes/device-digest receipts, both known-working FULL72 application hashes, and the actual saved partition-table compatibility. Both DEMO8 applications fit app0 at **0x10000**, capacity **0x140000**. Offline reconstruction of each FULL72 installed flash matches its saved full-readback SHA256; that reconstruction is not a fresh backup. Before any write, match the connected chip MAC and current layout to the receipt: RX `8c:94:df:58:e7:f4`, TX `78:1c:3c:b7:9e:90`. Stop on mismatch; do not replace other flash regions to force compatibility.

Next requested operation is **RX COM8 only**: identify/read the current app/partition state, install the RX DEMO8 app at 0x10000, verify flash bytes, normal reset, then a bounded read-only status/register check. TX remains untouched. Budget ten minutes, one programming pass; stop on any mismatch or programming/verification error. No automatic rollback or RF activation. TX installation requires a later separate approval after RX passes.

Application-only command forms below are for the approved deployment/rollback operator, **not authorization to execute**. Use the project's existing vendored esptool 5.3.1 and guard config; do not install another tool or modify it. The guard permits one port-open attempt, one connection cycle (esptool internally permits up to five SYNC requests), one block-write attempt. Execute each command with an external 600-second process timeout and stop on nonzero exit. Verification is a separate explicitly planned serial session, not a failed-operation retry.

```powershell
$env:PYTHONPATH = "$PWD\Tools\Hardware\vendor"
$env:ESPTOOL_CFGFILE = "$PWD\Tools\Hardware\guard-esptool.cfg"
# Only AFTER RX approval and identity/partition checks:
.\.venv\Scripts\python.exe -B -m esptool --chip esp32 --port COM8 --baud 115200 --connect-attempts 1 --before default-reset --after no-reset write-flash 0x10000 Results\DEMO8_20261021\Builds\RX\Receiver_Portable.ino.bin
.\.venv\Scripts\python.exe -B -m esptool --chip esp32 --port COM8 --baud 115200 --connect-attempts 1 --before no-reset --after hard-reset verify-flash 0x10000 Results\DEMO8_20261021\Builds\RX\Receiver_Portable.ino.bin
```

The TX equivalents use COM3 and `Builds\TX\Transmitter_Portable.ino.bin`, only after its separate approval. Opening/resetting interrupts the running sketch; interrupted programming can require restoring the application. Successful verification must be followed by `STATUS,PORTABLE_V2_DEMO8,RX,0,1` (or TX) and passing register diagnostics. Startup identity can be wrapped in the usual CRC-framed P2 line.

Rollback, separately approved: same application-only commands at 0x10000, substituting the correct unchanged FULL72 image below. Verify it, normal boot, confirm FULL72/role/disarmed/#1. Do not automatically restore or erase the whole chip. The old full backups preserve original bootloader/NVS/partitions for recovery if required.

- RX: `Results/Portable72_20261020/Build_RX/Receiver_Portable.ino.bin`; SHA256 `fdf7381080b7b5c13b6ad2b5ef2e8ae6d45c31eb5c21a2096332928ef1b4bae1`.
- TX: `Results/Portable72_20261020/Build_TX/Transmitter_Portable.ino.bin`; SHA256 `e69a13bc07f020c6a753d9cc189441d61ef5566e0cd8939e4dce60251442d8bb`.

## Original 21 October operating notes — superseded by the current commands above

Read-only RX dashboard: `.\Start_Adaptive_LoRa_DEMO8.bat --rx COM8 --serial-approved`. Default duration is 3300 seconds; this sends no ARM or SET and cannot activate TX. Data is stored below `Runtime/DEMO8/PORTABLE_V2_DEMO8/live`; synthetic samples and commissioning ledgers are separate. Preserve a consistent scenario label for comparable learning contexts.

Use a copy of `Configuration/demo8_session.example.json` with the real pair label, session expiry, current antenna check and actual RF basis. It contains no fabricated values. No qualification document is needed for software, firmware build/install or USB inspection. The transmitting policy accepts either documented equipment/ERP bounds at both ends with applicable equipment authority, or an applicable test authorization covering this pair at 433.920 MHz and 2/6 dBm. It never treats commissioning as RF certification. Nominal `6 + 2 - 2.15 = 5.85 dBm ERP` leaves design margin, but advertised gain and nominal radio power do not establish an upper bound.

Smallest outstanding RF remedy: obtain the antenna's maximum-gain specification, module output-error bound at 2/6 dBm and applicable equipment/test authorization from the supplier/university; otherwise arrange a specifically authorized test setup. No spectrum analyzer is required to prove the software/register/handshake tests. References: [Arduino LoRa PA_BOOST API](https://github.com/sandeepmistry/arduino-LoRa/blob/master/API.md), [DoT 433 MHz rule](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf), [DoT equipment approval](https://eservices.dot.gov.in/equipment-type-approval-eta).

After actual RF authorization, start nearby commissioning, then the automatic field session with the same pair/policy. No manual target selection is needed in either command:

```powershell
.\Start_Adaptive_LoRa_DEMO8.bat --rx COM8 --scenario corridor --commission --operating-policy Configuration\demo8_session.json
.\Start_Adaptive_LoRa_DEMO8.bat --rx COM8 --scenario corridor --field --operating-policy Configuration\demo8_session.json
```

Close Serial Monitor first. Activate TX locally only under that approved RF scope: after normal boot on the power bank, hold BOOT for at least three seconds and release; do not press EN while holding BOOT. Confirm the startup RX authorization prompt. The controller commissions only allowed targets and uses saved successful passes for later automatic selection. Sessions/activations have a four-switch limit; complete commissioning across additional bounded sessions as needed. Start each new activation at baseline, keep pair identity unchanged, and never auto-retry a failed commissioning entry. Both devices must report DEMO8; mixed FULL72/DEMO8 devices intentionally cannot communicate.

Walk only after nearby operation succeeds. The dashboard shows actual signal/counter-derived PDR, proposal, safety decision, completed SET writes, verified applied configuration, verifier/subsequent packets and genuine persisted updates. GPS needs a fix; no fix does not mean radio loss. STOP sends one DISARM on a healthy controlled RX connection and closes serial; it cannot instantly silence remote TX. Stop TX locally with BOOT hold/release or remove power. On loss of synchronization, stop the session, keep evidence, inspect the first failure, then restart at baseline under fresh session authority. Do not force a switch to manufacture a result.

Stage 3 remains pending until saved real observations show an autonomous SET, matching SYNCED/register/target-packet verification, and subsequent genuine learning on the new configuration.
