# Portable V2 — software verified, physical validation pending

19 October 2026. Coding stopped at the user's manual-hardware checkpoint. No COM port, reset, flash, or RF action was performed by this implementation work.

## Files and compatibility

- TX: `TX/Transmitter_Portable/Transmitter_Portable.ino`
- RX: `RX/Receiver_Portable/Receiver_Portable.ino`
- Each sketch requires its accompanying `PortableProtocol.h` and `PortableRadio.h` in the same sketch directory. Open the `.ino` in place; do not copy only the tab.
- Existing launcher: project-root `Start_Legacy_Live.bat`, with new `--rx-only` mode.
- Backend: `Application/Final/portable.py`, `portable_live.py`; dashboard: `Application/Final/static/portable_live.html`.
- Original sketches, Tkinter recorder, V1 candidate, research datasets and four original physical learner updates remain preserved. The user reports V1 installed and serial-verified; V2 installation has NOT been observed.
- Portable V2 TX and RX must be installed as a matching pair. V1/legacy RF packets cannot be used as V2 evidence.

## Final offline results

67 distinct focused Python tests passed: the 65-test suite plus two added control-scope tests; the 16 affected portable checks passed after the final register-mode correction. No unresolved test failures.

The pure C++ protocol executable passed 72 ID round-trips, CRC rejection, duplicate/lost acknowledgment handling, wrong-peer rejection, bounded baseline recovery and cumulative airtime assertions. These are software tests, not physical RF measurements.

Final Arduino builds: ESP32 core 3.3.11, LoRa 0.8.0, TinyGPSPlus 1.0.3. Compile target `esp32:esp32:esp32:FlashSize=4M,PartitionScheme=default`. TX application uses 288,796 bytes; RX 289,436 bytes; app partition capacity 1,310,720 bytes. This compile target does NOT verify the actual board's flash layout. The installed LoRa library was not modified.

Complete existing batch launcher verified in offline sample mode: HTTP state/UI, JavaScript syntax, CSV export (107 synthetic records), tokenless control rejection, 72 catalog rows, 10 persistent synthetic updates, checkpoint reload, zero serial writes. The sample switch remains `VERIFIED_SYNTHETIC_ONLY`. Details: `Builds/launcher-offline.json`.

## RX-only launch (after separate serial approval)

From CMD:

```bat
"C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project\Start_Legacy_Live.bat" --rx-only --seconds 120 --scenario indoor
```

Enter the actual current receiver COM port when prompted. The application describes the single 115200-baud, 8N1 session and requests `READ COMx` before opening. No transmitter COM port is used. Default mode sends zero serial commands. DTR/RTS are set inactive before opening, but USB/driver behavior can still reset the board. No automatic reconnect occurs. The dashboard remains available after close; an explicit new read-only connection requires a fresh UI confirmation.

Persistent records: `Runtime/LegacyLive/portable-v2/live/learner.sqlite3`; per-session raw serial chunks, parsed lines, CSV, metadata and checkpoints under `live/sessions/`. Offline data are isolated under `samples/`. To reconstruct a recorded model after a walk, use `--replay <session checkpoint.json> --output <NEW directory>`; original domains, experience IDs and rewards are retained. This restores recorded learning rather than duplicating it.

## Standalone TX and switching (implemented; not yet physically verified)

Both boards boot disarmed. RX initially listens passively on #1. The portable TX uses the board's existing BOOT/GPIO0 button **after normal boot**: release it, hold for at least 3 seconds, then release. This explicitly starts a maximum 30-minute lease. The same gesture disarms. Never hold BOOT through EN/reset for this action. Verify that the actual board's button is GPIO0; no additional component is assumed. Activation is an RF action and awaits separate approval and verified RF conditions.

Packets carry activation identity, sequence, configuration epoch, per-configuration attempted-send counter, GPS validity and optional coordinates. Periodic opportunities are 12 seconds apart; airtime deferral can lengthen this. RX-only delivery estimates use received counter anchors. Serial gaps, resets, transitions, duplicates and unknown tails cannot become invented TX completions. Missing indoor GPS is not a radio failure.

All 72 original IDs are represented in firmware, dashboard, SQLite catalog and the optional learner action list. The statistical algorithm and its confidence/session requirements are unchanged. Portable payload cost uses 60-byte airtime; this is an uncalibrated communication-cost proxy, not measured energy. High-power IDs and SF11/SF12 remain physically blocked. The initial conditional software envelope is 16 configurations at 10 dBm and SF7–SF10. RF authority is an additional gate, not conferred by this list.

The host can request supervised changes or explicitly authorized bounded policy decisions. It requires a documented RF scope, approved allowed IDs, fresh receiver status/data, dwell and time limits, and typed control authorization. Maximum four changes per lease. No such command is authorized now. Firmware allows bounded CFG/CONFIRM attempts and KEEP messages. Verification requires SYNCED plus three distinct stable target frames with matching transaction/peer/epoch and RX register readback; merely sending SET is never success. Loss of KEEP returns TX to baseline within 90 seconds; RX returns to passive baseline on timeout. Lost link or power does not guarantee that reception will resume. On uncertainty, stop RF activity physically and inspect; do not issue repeated commands.

## RF and physical checks still open

433.920 MHz is a candidate profile. Applicable India 433.05–434.79 MHz rules include 10 mW ERP, duty-cycle and equipment conditions; faculty supervision alone is not qualification. Check the official DoT 2022 exemption rules and the equipment conditions before activation. Ten dBm PA programming is not measured ERP. One conditional budget is PA error <=2 dB, antenna <=2.15 dBi, feed attenuation >=3 dB, giving <=9 dBm ERP; these are required verified bounds if using that budget, not facts about the user's hardware. An appropriately measured/approved setup may establish another acceptable budget. No attenuator or shielded facility is assumed present.

The empty-at-boot airtime bucket refills at 5%, caps stored credit at 3 seconds and charges conservative watchdog airtime for DATA/control/retries; TX reserves handshake credit before allocating an attempt counter. The theoretical cap over any hour is 183 seconds including stored credit. Physical frequency, ERP, bandwidth/spurious emissions, timing and equipment conformity remain unmeasured.

The local LDRO correction is computed and read back for all catalog conversions; SF11/12 remain blocked pending actual PHY validation. Still to verify: real board/flash layout, disarmed boot, standalone button/power-bank behavior, GPS UART, repeated RX-only packets, physical switching/recovery, real counter accounting, live model reload and indoor/outdoor performance. No improvement claim is justified yet.

## First manual step only

Keep the transmitter completely unpowered. Connect only the receiver by USB and report its current Device Manager COM port and the ESP32 board/module label. Do not open Serial Monitor, press BOOT/EN or upload yet. The next action will be described after that identification; prior port assignments and approvals are not reused.
