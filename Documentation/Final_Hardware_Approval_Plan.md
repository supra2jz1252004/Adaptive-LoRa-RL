# Superseded installation proposal

The RX full-4MiB write and bare esptool commands below must not be executed. Use [the current staged RX runbook](RX_Installation_Runbook.md). Its project-local guard addresses internal reset/sync/write/reconnect retries. Approval A and B are separate. No hardware is authorized.

# Concrete next hardware step — approval required, not executed

Stage1 proposed: verify user-confirmed current ports; back up and install the exact final-demo-1.0.0 paired firmware, one board at a time. User-reported RX=COM12, TX=COM3. The mapping must be freshly confirmed; do not enumerate/open merely to identify it. Receiver-only consent cannot authorize TX access.

| Board | Candidate current port | New tag | Merged image SHA256 |
|---|---|---|---|
| RX |COM12, confirmation required|0x4e14c1d0|`2fc277196b7ab9e7b8033d0aacc6313151ec999208bd1f29413406ff3790e8d0`|
| TX |COM3, confirmation required|0x6e8bf168|`ac17ddd92e117d8d67867692dbf07642d1d7d90ddb787349780cf0e1c0c0b4a9`|

Exact installed tool: C:\Users\Supratim Das\AppData\Local\Arduino15\packages\esp32\tools\esptool_py\5.3.1\esptool.exe. After board/port approval, each command will explicitly use that port,115200baud, --connect-attempts1; no port enumeration or automatic retry. Proposed sequence per board: `--before default-reset --after no-reset read-flash 0 ALL <new-unique-backup.bin>`; verify backup length/hash and preserve; then `--before no-reset --after no-reset write-flash 0 <exact-merged-image.bin>`; then independently `--before no-reset --after no-reset verify-flash 0 <same-image.bin>`. Confirm supported CLI spellings offline before execution. Device reset/bootloader entry is involved; devices remain in ROM bootloader after this stage. A later authorized reset boots the new passive/disarmed firmware.

Allow up to20minutes per board at115200baud (historical4MB backup took about6.5minutes). Stop on a timeout, wrong chip/flash size, backup failure, identity mismatch, verification error or lost port. No automatic retry. No intentional RF during flashing, but old firmware may already transmit or a failed reset/bootloader transition could boot it; this risk must be included in the approval and antenna/regulatory checks. Software cannot certify the present installed firmware without device access.

Recovery: leave a failed board in bootloader, keep every backup/log, stop and report. Restoring an old image or resetting it may initiate old RF behaviour, so needs separate approval. Never erase or overwrite the historical backup.

Preconditions still needed: current physical port mapping; attached suitable antennas; verified radio3.3V wiring and power; Serial Monitor/Plotter closed; module model/manufacturer approval/ETA evidence and antenna gain/feed losses for the433MHz India review; campus requirements. These details are not implied by the supplied location.

Stage2 (separate approval): boot/reset/read identities, with the exact duration and ports stated. Stage3 (separate both-node RF approval): preview then execute the600s bench sequence described below. Stage4: only after independent physical evidence review, create a qualification receipt and approve supervised/automatic learning separately.

Bench preview: `.venv\Scripts\python.exe -B -m Application.Final.bench --approval <reviewed-bench-receipt.json>`. No hardware access without `--execute`. Actual execution opens RX once at1152008N1, READ, ARM <=560s, SWITCH25/180s, waits verified link/summary and reversion, then SWITCH1/180s, STOP/close. Both nodes transmit under≤8% pacing. No automatic retries/reconnect, firmware flash or learner updates. Invalid evidence stops before a later trial. Successful capture is not automatic qualification.

Bench receipt fields are strictly validated in bench.py: schema final-bench-1; unique approval_id; board RX; confirmed port; monotonic session_id; fresh expires_utc; max_seconds600; explicit tx_rf_authorized and rx_rf_authorized; antenna_power_regulatory_confirmed; exact manifest SHA256; configurations[25,1]; operator_reviewed. Do not create a valid receipt before actual human approval.

Deployment qualification schema is in safety.py. It requires operator-reviewed physical qualification, configs/fallback/nodes/build tags/expiry/frequency/duty/packet interval, and hashed evidence for registers, switch_recovery, accounting_coverage, regulatory, power_antennas and firmware_identity. Default profile requires10s packet spacing and enough approved duty/time to fit the180s window. This review is an explicit trust boundary, not independently certified legal or RF compliance.

Deployment approval binds that qualification SHA, RX port, explicit remote TX node/build/RF scope, allowed actions, unique session/approval, max_seconds<=1800, max_switches<=20, config subset and current antenna/power/regulatory confirmation. Single-use approval files are consumed before opening. UI arming cannot widen their scope.

Offline CLI help check completed: installed esptool5.3.1 exposes --connect-attempts, default-reset/no-reset, read-flash, write-flash and verify-flash with the documented address/file syntax. No device command was executed.
