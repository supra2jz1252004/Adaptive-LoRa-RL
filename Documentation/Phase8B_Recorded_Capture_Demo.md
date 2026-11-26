# Faculty demonstration — genuine receiver capture, offline replay

From `C:\Users\Supratim Das\OneDrive\Desktop\Adaptive-LoRa-Project`, double-click `Run_Phase8B_Recorded_Capture_Demo.bat` and visit `http://127.0.0.1:8768/`. If the port is in use, close that demo or use `--port 8769` (HTTP only). If browser binding fails, the launcher provides a console fallback; use `--console --export` explicitly for console plus evidence export. No dependency installation or ESP32 is required. Connected boards are not touched.

1. Point to **RECORDED RECEIVER SERIAL CAPTURE — OFFLINE REPLAY** and **REAL CAPTURED TELEMETRY, NOT A CURRENT LIVE CONNECTION**. The original session was captured from receiver COM11 on 13 October 2026; current serial connection is DISCONNECTED.
2. Playback starts automatically. At 1× it presents four saved read outcomes per second, including timeouts. This is a presentation setting, not a measured transmission interval. Pause/resume, step or reset as needed. **Finish saved replay** processes the remainder immediately without hardware activity.
3. At completion show **15 DATA records**, **1283–1297**, **-49.47 dBm RSSI**, **9.83 dB SNR**. The per-record table retains original host receipt times, not RF times.
4. Show payload-reported SF7/125 kHz/CR4/5/10 dBm and GPS NO FIX. The verified receiver PHY remains UNKNOWN. TX power was not independently measured or read from the transmitter.
5. Point to **VERIFIED PDR: UNKNOWN**. Fifteen consecutive IDs are an incomplete reception subset, not proof of 100% delivery. Parser warnings, blank lines and read timeouts cannot establish RF losses.
6. Show Fixed #27 as a static reference. Rule/Q/DCTS display **INSUFFICIENT EVIDENCE — VERIFIED PDR UNKNOWN**. No learning, posterior decay, sampling, radio command or recommendation feedback occurs.
7. Export the trace to a new content-addressed `Results/Phase8B_Legacy_Compatibility` directory. Partial exports are labelled partial. Full exports include complete parser reasons, rejected raw bytes, byte offsets and original read provenance; the UI displays a bounded recent log.
8. Stop the local server with Ctrl+C. Another live receiver test requires separate, specific permission. The already consumed 30-second authorization cannot be reused.

The source selector retains MOCK_SYNTHETIC, HISTORICAL_REPLAY, RECORDED_SERIAL_CAPTURE and LIVE_RECEIVER as separate modes. LIVE_RECEIVER stays gated/disconnected; its explicit mock fixture is synthetic. Existing Phase 8A launchers are unchanged. Export before switching/resetting if the current trace is needed.
