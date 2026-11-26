# Phase 8B hardware approval checkpoint

**STAGE B NOT AUTHORIZED. No device has been enumerated, connected, opened, reset, configured, flashed or operated during Stage A.** Earlier Phase3 approval and the user's earlier antenna confirmation do not authorize a new operation.

Proposed next action, only after a new affirmative answer:

1. Identify **the receiver ESP32 only**. The user connects that board by its USB data cable and reports the exact current Windows COM port; no scanning/enumeration. COM11 was the last documented receiver port, not an assumed current identity. The transmitter remains disconnected/inactive.
2. Confirm the receiver's433MHz antenna remains attached, wiring and3.3V supply are unchanged, and no other serial application owns the selected port. USB connection itself may reset/power the board.
3. Review the approved runtime binding to the existing read-only adapter and genuine evidence labels. Open only the explicitly confirmed port once at115200 baud,8N1,no flow control; preset DTR/RTS inactive before opening. Windows/CP210x may still pulse DTR/RTS or reset the ESP32 on open/close. Permission must explicitly cover this disclosed risk. No manual reset is proposed.
4. Read for at most30 seconds plus one .25-second outstanding read timeout, record raw messages and parse only supported formats, then close in `finally` (or stop earlier on disconnect/error/user stop). No automatic retry/reconnect. Inspect only resulting receiver telemetry and missing fields.
5. Send **zero serial commands**. No STATUS/READ/ROLE/CFG/ARM/STOP command, no transmitter activation, no firmware compilation/flashing/restoration, no radio configuration or autonomous switching, no model learning. Closing serial is not a radio STOP command.

Purpose: verify USB read/parsing/provenance against the actual receiver, not measure long-range reliability. Last documented hardware state was Phase3 diagnostic0.1.1, roleOFF, config1, disarmed/idle; not physically reverified. It may provide no telemetry, or only boot/state diagnostics if reset. Do not wake/arm it to obtain data. No deliberate RF transmission is part of the proposed read-only test; the currently running firmware has not been reverified, so its existing behavior cannot be guaranteed solely by host-side read-only code. Stop and seek separate permission if a different action is necessary.

Without an independently trustworthy TX ledger, even genuine RX gives **VERIFIED PDR: UNKNOWN**. If actual reception requires TX activity, first request separate transmitter approval; any firmware change requires another separate approval with exact files, backups/restore plan, risks and test procedure.

## Required request after successful Stage A

**HARDWARE APPROVAL REQUIRED**

Phase 8B Stage A is complete. The receiver adapter has passed its offline tests.

I now need your permission before proceeding with actual ESP32 hardware.

Do you authorize connecting the RECEIVER ESP32 to the computer and performing the specifically described read-only serial test?

This will not authorize firmware flashing, configuration commands, transmitter activation or autonomous LoRa switching.

Please confirm whether you want to proceed.

The actual COM port and current antenna/wiring confirmation must be obtained before any open. No operation may start while approval is pending. Declining approval retains the completed software work safely.

**PHASE 8B STAGE A COMPLETE — WAITING FOR HARDWARE APPROVAL.**

**DO NOT CONNECT, ENUMERATE, OPEN, RESET, FLASH OR OPERATE AN ESP32 WITHOUT A NEW EXPLICIT USER AUTHORIZATION.**

**STOP.**
