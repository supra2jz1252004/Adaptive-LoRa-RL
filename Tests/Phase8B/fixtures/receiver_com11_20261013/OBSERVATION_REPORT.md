# Receiver-only serial observation — 13 October 2026

The single authorized COM11 capture completed and the port was closed. No further hardware operations were performed. This is an observation receipt, not full Phase 8B Stage B/dashboard acceptance.

## Scope and timing

- Receiver: COM11; 115200 baud, 8 data bits, no parity, 1 stop bit.
- One open attempt; no retries or reconnects. No serial commands or writes, no COM3 access, no firmware operations, no configuration commands and no deliberately initiated RF transmission.
- Requested duration: 30 seconds. Measured interval from successful open return through close: 30.001385600 seconds (about 1.386 ms scheduling/close overhead).
- No new blocking read began within the final 0.25-second guard interval.
- First read timestamp: 2026-10-13T16:41:14.963260+00:00; last read timestamp: 2026-10-13T16:41:44.742202+00:00. These are host receipt times, not over-air packet timestamps.
- Capture ended at its time limit with no reported serial/disconnection/close error.
- 9,742 bytes across 25 reads containing data and 99 read timeouts. Read timeouts do not measure RF losses.

## Observed telemetry

The saved bytes are ASCII legacy human-readable output plus 15 complete `DATA,...` records, not the Phase 3 diagnostic `RX,...` protocol supported by the current Phase 8B parser. There is receiver output; zero accepted diagnostic RX records must not be interpreted as zero radio receptions.

Complete DATA records report IDs 1283–1297, SF7, bandwidth 125 kHz, coding-rate denominator 5 (4/5), and a TX-power field of 10 dBm. These are receiver-reported fields; the transmitter was not inspected and its actual radio settings were not independently verified.

The GPS output says NO FIX, latitude/longitude N/A and satellites 0. RSSI fields range from -50 to -49 dBm (mean -49.466667); SNR fields range from 9.5 to 10.25 dB (mean 9.833333). These statistics were extracted offline only from the 15 complete DATA lines, without modifying the application parser or admitting records into an evaluation dataset.

Exact complete DATA lines, preserving their text and order (line terminators omitted here):

```text
DATA,1283,7,125,5,10,0,NA,NA,0,-50,9.50
DATA,1284,7,125,5,10,0,NA,NA,0,-50,9.75
DATA,1285,7,125,5,10,0,NA,NA,0,-49,10.25
DATA,1286,7,125,5,10,0,NA,NA,0,-49,9.75
DATA,1287,7,125,5,10,0,NA,NA,0,-50,9.75
DATA,1288,7,125,5,10,0,NA,NA,0,-49,10.00
DATA,1289,7,125,5,10,0,NA,NA,0,-50,9.75
DATA,1290,7,125,5,10,0,NA,NA,0,-50,10.00
DATA,1291,7,125,5,10,0,NA,NA,0,-49,9.75
DATA,1292,7,125,5,10,0,NA,NA,0,-49,9.75
DATA,1293,7,125,5,10,0,NA,NA,0,-50,9.50
DATA,1294,7,125,5,10,0,NA,NA,0,-50,9.75
DATA,1295,7,125,5,10,0,NA,NA,0,-49,10.00
DATA,1296,7,125,5,10,0,NA,NA,0,-49,10.00
DATA,1297,7,125,5,10,0,NA,NA,0,-49,10.00
```

The raw capture also contains leading blank lines, a long equals-sign separator, and 44 repeated partial `--- TRA====` fragments associated with repeated `Packet ID: 1283` text before the complete readable records. Their cause is unverified; they are not counted as duplicate radio receptions. All bytes remain preserved in observed_serial.txt and raw_serial.jsonl, including line endings and these fragments.

## Parser result and limits

The existing strict parser admitted no supported records: 1,680 framed lines were rejected, comprising 1,337 empty lines and 343 unsupported nonempty lines. This is a protocol compatibility finding, not proof of RF failure. No live SHADOW recommendations or policy evaluation were run.

The 15 complete DATA IDs are consecutive within this captured subset. Verified PDR, total transmitter attempts, leading/trailing losses and RF loss rate remain UNKNOWN because there is no verified transmitter attempt ledger. No supported boot identifier or boot record was captured, so a reset cannot be confirmed or ruled out. No firmware/configuration-status identity was independently established.

Next software work, if requested, is offline compatibility analysis using this saved legacy serial fixture. No parser/firmware/configuration changes were made during this test. Any further hardware access needs new explicit permission.

## Evidence

- authorization_scope.json: consumed, one-test authorization receipt; not reusable approval.
- raw_serial.jsonl: timestamped read outcomes and exact raw bytes encoded as hex.
- parsed_events.jsonl: existing parser output/rejection details.
- capture_report.json: bounded-capture and diagnostic-parser results.
- manifest.json: original capture evidence SHA-256 hashes; all verified after capture.
- observed_serial.txt: exact concatenation of captured bytes, written without newline conversion.

Test stopped. COM11 is closed; COM3 was not accessed.
