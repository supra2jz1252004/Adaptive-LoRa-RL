# Portable FULL72 operation — 21 October 2026

**Current development target is DEMO8.** See [DEMO8 operation and installation](DEMO8_OPERATION.md). Its IDs1..8 are independent of FULL72, use2/6dBm and require matching DEMO8 firmware. The FULL72 instructions below remain for the preserved original system and rollback. Do not use FULL72 data/commissioning evidence to qualify DEMO8. Latest user-confirmed physical mapping: RX COM8 / TX COM3. DEMO8 is compiled/tested but uninstalled; no automatic physical success claimed.

## Current software verification

The autonomous production connection already exists; no production fix was needed. New `Tests/Unit/test_portable_autonomous.py` runs the actual serial worker, parser, learner, cold-start rule, independent supervisor, automatic dispatcher, shared SET executor, synchronization/register verification and persistent model reload. Only serial hardware and time are mocked; no targets or policy results are patched and no manual switch call occurs.

Run from PowerShell in the project folder:

```powershell
.\.venv\Scripts\python.exe -B -m unittest Tests.Unit.test_portable_autonomous -v
```

All 72 original configurations remain ranked; 16 original 10 dBm IDs are available in a SYNTHETIC scope. A strong/weak/recovered walk selects **#1 -> #7 -> #10 -> #7 -> #19**, with three OVERRIDEs and one ACCEPT. Four switches receive `VERIFIED_SYNTHETIC_ONLY` receipts; subsequent closed windows produce 19 persisted updates, successfully reloaded. Verification packets never train the learner. REJECT/HOLD, absent scope, missing SYNC, bad registers and short writes are checked; no blind retry or counterfactual reward. Samples use disposable temporary databases, never genuine evidence stores.

Final focused run: **27 passed, zero failed**, about 10 seconds: new three integration tests, 21 existing supervisor tests and three FULL72 catalog/parser/scope tests. No builds or broad suites repeated. Hashes confirm four production sources, six firmware sources and both genuine databases unchanged. This proves autonomous software operation, not a physical automatic switch. Physical verification still requires the existing live operating/commissioning gates and a successful real test.

**Corrections to the historical field notes below:** latest user-reported mapping is TX COM11 / RX COM3; no ports were reopened or reverified this turn. The USB failure was superseded by the user's miniterm-style reader correction: saved session `20261020T160830-8e4584029d` contains 74 genuine FULL72 records and seven learning updates at #1, with no switch. FULL72 database totals 80 packets/seven updates; original-profile database retains five updates. Preserve the `in_waiting`/bounded-read code. Older COM8 commands, zero-update claims and USB-repair next steps below are historical; use the actual current receiver port for any separately authorized hardware operation.

## Historical field notes — 20 October evening

## Current state

Both FULL72 application installations have already succeeded. Do not repeat backups, builds or flashing. Their saved 4 MiB readback receipts match the unchanged candidates plus their preserved original flash contents. Original Arduino sketches and six FULL72 source files match their earlier hashes.

User reports RX COM8, TX COM3. Both USB devices enumerate. Earlier saved CRC-valid STATUS confirmed FULL72/RX on COM8 and FULL72/TX on COM3, disarmed at #1. **The two latest COM8 read-only checks failed:** each returned only repeated `e0` lines, no P2 or valid STATUS, and stopped at the 12-second identity deadline with zero serial writes. No TX port was opened. Current RX identity cannot be re-verified from those fragments. No automatic retry was performed.

The successful earlier session `20261020T124735-1df45d5fe9` contains six real #1 packets with matching registers, RSSI -47 to -48 dBm, SNR 9.75 to 12 dB, and no GPS fix. There is no complete learning window: an anchor plus ten subsequent counter steps is needed. Do not reinterpret six packets as 100% reliability or invent updates. Five original-profile genuine updates remain intact; FULL72 has zero complete updates so far.

| Item | Verified current evidence |
|---|---|
| Catalog / installed firmware support | All 72 original configurations |
| FULL72 physical packet observations | 1 configuration: #1, six packets |
| FULL72 completed commissioning PASS | 0 |
| Historical original-profile functional configurations | 2: #1 and #25; manual switch preserved |
| RF-qualified / autonomous-eligible configurations | 0 / 0 |
| Verified automatic RL-controlled hardware switches | 0 |
| Software integration | 49 focused tests passed, 0 failed |

## One launcher

From Command Prompt:

```bat
cd /d "C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project"
Start_Portable_LoRa.bat --rx COM8 --scenario corridor --serial-approved
```

Default: FULL72, 1800 seconds, RX-only, read-only, dashboard at http://127.0.0.1:8766/. Omit `--rx` to enter the actual receiver port. COM numbers can change. The TX USB port is never opened. An explicit read-only launch sends no STATUS, ARM or SET. No automatic reconnect. Receiver opening may still affect USB reset lines. A read-only receiver can record and learn from complete genuine packet windows; **this launch does not authorize or activate TX RF**.

For the next USB check only, after resolving the cable/port issue:

```bat
Start_Portable_LoRa.bat --rx COM8 --seconds 30 --scenario usb-status-only --serial-approved
```

Expected: `RX STATUS received: DISARMED`, FULL72 profile, config #1, zero writes. Until that appears, do not start field control. Keep TX disarmed and use the known-working data cable directly in the laptop. If the fault remains, inspect 115200-baud Serial Monitor output on RX only and report its exact text; close Serial Monitor before the application. No bootloader test, reflash or factory reset is indicated by the current evidence. The USB/driver/board cause of repeated fragments has not been isolated.

## The adaptive system is already connected to this application

Real RX packets -> CRC/pair/sequence/register validation -> closed counter-anchored windows -> persistent contextual bandit over 72 IDs -> independent Safety Supervisor -> one bounded existing firmware SET handshake -> SYNCED + three distinct target packets/register evidence -> new windows labeled with the **actually observed** configuration.

The cold-start controller provides an independent robust fallback while learning is sparse. All 72 are ranked; only the intersection of installed support, RF-qualified scope, explicit operating scope and genuine functional commissioning is available for normal physical selection. The supervisor stays active after training. Rejected proposals receive neither a serial write nor invented rewards. Verification packets and uncertain switch intervals are excluded from training.

### Connectivity rules currently implemented (engineering heuristics)

| Condition | Behavior |
|---|---|
| PDR < 0.90, trailing loss burst >=2, SNR margin <3 dB, SNR trend <-3 dB, **or RSSI <-110 dBm** | Cold-start rule prefers an eligible more robust PHY; supervisor blocks robustness reductions |
| PDR >=0.99, SNR margin >=10 dB, trend >=-1 dB, no trailing loss | Rule may suggest a >=10% cheaper eligible configuration |
| PDR <0.50 or SNR margin <-3 dB | HOLD: suspected link collapse; no blind switch |
| Unqualified / uncommissioned / out-of-scope target | REJECT (or OVERRIDE only to an independently checked rule target) |
| Missing/stale status, packet continuity fault, pending/failed switch, exhausted lease | HOLD or stop; no automatic retry |
| Evidence-backed RL proposal | >=50 attempts, >=5 windows, >=2 sessions, recent evidence and Wilson lower bound >=0.90; minimum counts alone do not guarantee the bound |
| Exploration | Explicitly enabled, every sixth dwell window on a stable strong link; result is exploratory, not reliability-qualified |

SNR margin uses SF7..12 reference levels -7.5/-10/-12.5/-15/-17.5/-20 dB. These are heuristic references, not measured receiver sensitivities. RSSI/SNR are smoothed over up to eight stable packets (EWMA alpha .35). A normal change requires at least three closed dwell windows, 90 seconds between switches, fresh identities and sufficient verification time. Firmware independently limits airtime and protocol retries. Rule overrides still require physical/RF eligibility, continuity, timing and reduction checks; they do not claim the RL reliability gate has been met.

Tests explicitly exercise ACCEPT -> automatic SET -> verified synthetic target -> target-only learning; REJECT -> no write/no invented reward; and weak-link OVERRIDE from proposed #7 to tested #25. These are isolated software tests, **not physical automatic switching evidence**.

## RF evidence needed before commissioning or walking with an active TX

The unbranded antennas have no documented gain and the current module setting has no supplied upper output bound. No valid RF_SCOPE_1 file exists. Obtain the actual module/antenna purchase specification or supplier documentation: antenna maximum gain, output upper bound/tolerance for each intended power, and applicable equipment conformity coverage. Zero feed loss may be used conservatively for a passive feed. No laboratory is required for USB operation, code, backups or documentation review.

For each transmitting end: `ERP upper = conducted output upper + antenna maximum gain dBi - 2.15 - guaranteed minimum feed loss dB`. Existing scope uses 433.920 MHz, <=10 dBm ERP and <=10% duty cycle under the applicable [Indian rule](https://eservices.dot.gov.in/sites/default/files/circular-notifications/the-use-of-low-power-radio-frequency-devices-in-the-frequency-band-433.05-to-434.79-mhz-exemption-from-license-rules-2022.pdf), including its equipment conditions. A 10 dBm register setting is not itself an ERP guarantee. Unsupported 14/17 dBm settings remain blocked; all 72 stay in the optimizer. Both #1 baseline and #25 control channel need coverage because RX also transmits control messages. The installed firmware retains its conservative 5% cumulative budget including data, control and retries.

## Commission nearby, then walk — after USB and RF gates pass

Use the existing scope record with genuine references and only justified IDs. Do not fill it with invented bounds. Installation reference can now point to the two actual installation receipts. Commissioning starts with a complete #1 observation window, then supervised handshakes and target windows. Its durable ledger enables successful targets dynamically; there is no hardcoded two-action production limit.

```bat
Start_Portable_LoRa.bat --rx COM8 --seconds 3300 --scenario corridor --commission --qualification-file "C:\path\to\verified_scope.json" --rf-scope "ACTUAL OPERATING REFERENCE" --max-switches 2
Start_Portable_LoRa.bat --rx COM8 --seconds 3300 --scenario corridor --field --qualification-file "C:\path\to\verified_scope.json" --rf-scope "ACTUAL OPERATING REFERENCE" --max-switches 2
```

These are gated command forms, not current RF authorization. Nearby commissioning and walking are separate bounded sessions. Keep the same equipment/installation references to reuse genuine ledger passes. Scope must cover the whole session and a recent antenna check; no invented historical passes. Keep the scenario label consistent for comparable learning contexts. All 72 cannot be validated in one short run.

When RF conditions are approved: power TX from the power bank, let it boot normally, then hold BOOT >=3 seconds and release to activate its bounded local lease. Do not hold BOOT while pressing EN. RX remains on the laptop; no TX USB connection is needed. Arm RX using the existing explicit launcher confirmation. Confirm real stable packets, then let commissioning/the field controller perform only approved changes. FULL72 local TX lease is 60 minutes; keep the laptop awake. GPS fix requires sky visibility; no fix does not mean the radio is broken. High-SF intervals can reach 96 seconds; these are modeled timing bounds, not a measured range or latency claim.

STOP/Ctrl+C closes USB and sends one RX DISARM only on a healthy controlled connection. This does not instantly stop remote TX. Stop TX locally with normal-boot BOOT hold/release or remove its power. No blind SET retry after failure; candidate fallback timeout is at most 396 seconds, but actual recovery still requires observed packets.

## Evidence and changes

- Both original 4 MiB backups: `Results/Portable72_20261020/Physical_Backups/20261020T100515Z/`.
- Installed receipts: `Physical_Installs/RX_20261020T105207Z/` and `TX_20261020T115654Z/` under the same result root. Full readback verified only app0 padded region changed; original NVS/bootloader/OTA/partitions preserved.
- Current review/checks: `Results/Portable_Field_20261020/verification.json`, `final_focused_tests.txt`, both `usb_dashboard*.json` files.
- Historical database: `Runtime/LegacyLive/portable-v2/live/learner.sqlite3` (five genuine updates).
- FULL72 database: `Runtime/LegacyLive/portable-v2/PORTABLE_V2_FULL72/live/learner.sqlite3` (six genuine packets, zero complete updates).
- Raw failed serial streams remain in separate FULL72 session folders; no historical data overwritten.

Changes this continuation: new `Start_Portable_LoRa.bat`; observational open-window progress in `portable.py` and the dashboard; correct profile in waiting labels; profile-correct isolated sample mode; a 64 KiB pre-identity serial bound in `portable_live.py`; focused regression/automatic-path tests in `test_portable_status.py` and `test_full72.py`. Before the bound, malformed COM8 streams each produced 226,304 repeated lines; the new guard preserves bounded startup evidence and stops without retry. No firmware, radio parameters, learner algorithm or supervisor thresholds were changed. 49 final targeted tests pass; existing native/build passes were not repeated. The first sample test exposed the old BASE-only CLI restriction; it was corrected before the final passing run.

**Next physical action: restore clean RX STATUS on USB. After that, obtain the specific RF equipment evidence above and commission the justified subset. Automatic physical adaptation remains unverified until that real test succeeds.**
