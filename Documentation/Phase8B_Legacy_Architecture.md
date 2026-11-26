# Phase 8B legacy compatibility architecture — parser 8B.1

The original diagnostic RX branch is unchanged. Added `legacy-data-12` recognizes exactly an entire ASCII line of 12 comma-separated tokens: `DATA,packet_id,sf,bandwidth_khz,cr_denominator,reported_tx_power_dbm,gps_fix,latitude,longitude,satellites,rssi_dbm,snr_db`. No searching for embedded DATA, whitespace stripping, suffix recovery or filling missing fields occurs.

| Field | Validation and meaning |
|---|---|
| packet_id | Integer 0..2^32−1; legacy ESP32 unsigned-long payload ID. Zero allows wraparound. No boot ID is inferred. |
| SF/BW/CR/power | SF7–12, BW125/250 kHz, CR denominator5/7, power10/14/17 dBm; all 72 safe catalog tuples retained as payload reports, never independent register verification. |
| GPS fix | Exactly integer0 or1. No fix requires literal NA,NA → null coordinates. Fix requires finite latitude±90/longitude±180 with six decimal places. |
| satellites | Integer0..2^31−1 matching the emitted ESP32 int; independent GPS validity means no forced relation to fix status. Not a claim of plausible physical satellite count. |
| RSSI | Integer -164..91 dBm; existing low-band LoRa library conversion, not calibrated antenna power. |
| SNR | Two-place finite decimal, -32..31.75 dB on quarter-dB steps; no NaN/Inf or out-of-range replacement. |

The shared framer accepts CR, LF and CRLF (including split CRLF), retains a maximum 2,048-byte pending line, reports one bounded overflow prefix, and discards the remainder through its delimiter so an embedded suffix cannot become a reception. The full bytes remain in the transport journal. Unterminated final lines are rejected even if their text resembles a complete record. Every emitted frame records an absolute byte range and line number. Empty and pure separator lines are ignored with reasons; other unsupported human text/partial headers and malformed records are logged with raw hex and provenance.

`RecordedSerialTransport` verifies the exact 9,742-byte source SHA and the original journal SHA before any parsing, checks read chronology and byte reconstruction, and exposes the same ReadResult interface as the serial transport. File activation has no OS serial handle. An absent or mismatched fixture fails without a hardware fallback. The pinned copies of all eight capture files preserve the original failed parser logs, metadata, authorization receipt, report and manifests. The receipt is historical data, never a runtime hardware grant.

Completed line timestamps are the original host receipt timestamp of the read containing that line's delimiter. They do not measure TX time or packet spacing. Mock data without a host receipt remains timestamp-null. File replay always reports DISCONNECTED; playback status is independent. `RECORDED_SERIAL_CAPTURE` has distinct labels from MOCK_SYNTHETIC, HISTORICAL_REPLAY and LIVE_RECEIVER. The UI preserves receiver readings and uses two-decimal presentation without modifying values.

DATA events use schema8B.1 and the existing nullable field names; original diagnostic live/mock RX retains8B.0. DATA carries its payload packet ID but null receiver boot, receiver uptime, payload length and independently supported local configuration. `payload_reported_tx` and `gps` remain in the revalidated source record. No complete attempt ledger exists: is_attempt=false, window_admissible=false, censored=true, denominator UNKNOWN. Repeated/decreasing IDs create ambiguity notices, never confirmed RF duplicates, resets or losses. Counts describe complete notifications, not independently deduplicated over-air attempts. The exact capture has 15 unique complete IDs and 44 partial repeated headers that contribute no receptions.

The original Phase 8A engine and frozen policy adapters are untouched. Receiver sessions call the adapters' unsupported-context branch with no fabricated window. Fixed #27 is visible; the other policies remain insufficient. Config #1 is not silently assigned merely because the payload tuple matches it. Models are verified unchanged in memory and on disk. No source receives policy outputs.

Corrected exports use a separate content-addressed directory, parser_version8B.1, source capture/journal hashes, model IDs/hashes, complete raw-read provenance, accepted events and parser log. Original Stage A and Phase0–8A publications are never regenerated. Living modules/docs were archived before edits; the compatibility baseline covers all2,098 prior files. No persistent hardware setting was changed, and the new launcher runs within offline_guard.

Live SHADOW with the new parser is not yet revalidated on hardware. A later explicitly approved runtime binding must maintain genuine live provenance and the one-open bounded receiver-only procedure; this offline dashboard cannot grant permission.
