# Phase 8B receiver telemetry protocol — Stage A

Profile: **phase3-probe-0.1.1**, inspected from the preserved source `Results/Hardware_Phase3/20261004_validation_01/firmware/PhyProbe/PhyProbe.ino` and its saved serial capture. No device was queried. Syntax support does not establish which firmware is currently on a connected board.

The saved source calls `Serial.begin(115200)`. Proposed later serial settings are **115200 baud, 8 data bits, no parity, one stop bit, no flow control**. The last documented physical observation left both diagnostic boards OFF/disarmed/idle, configuration 1. This has not been reverified. In that state USB serial may remain silent; RX events require the radio already to be receiving. Stage A sends nothing and does not enable that role.

| Record | Exact supported fields | Interpretation |
|---|---|---|
| BOOT | `BOOT,phase3-probe-0.1.1,device12hex,boot32hex,RAM_ONLY,IDLE,NOT_A_DURABLE_LEDGER` | Receiver device identity and RAM-only receiver boot token; never TX identity or durable ledger |
| RX | `RX,boot32hex,config_id,uptime_us,payload_length,rssi,snr,HEX=payloadhex` | Receiver notification, local config ID, receiver microsecond timer, complete payload bytes and RX signals |
| STATE | `STATE,device12hex,boot32hex,config_id,revision,sf,bw_khz,cr_denominator,power_dbm,ROLE=role` | Receiver-local diagnostic state; exact tuple must agree with the unchanged 72-entry catalog; role 0=OFF, 1=RX, 2=TX |
| REG | `REG,address2hex,value2hex` | Diagnostic register readback; does not independently identify a boot/configuration |
| POST_BEGIN_DEFAULTS | `POST_BEGIN_DEFAULTS,PRE_MSB=xx,PRE_LSB=xx,HOP=xx,IQ=xx,IQ2=xx` | Reset-derived register diagnostic |
| STOPPED / ERROR | `STOPPED,UPPERCASE_REASON` / `ERROR,UPPERCASE_REASON` | Diagnostic notices only; never successful reception |

ASCII is strict. LF/CRLF framing accepts split reads and multiple records per read. Empty, malformed, control-character, invalid-encoding and incomplete records are logged with explanations and bounded raw hex. Lines above 2,048 bytes are discarded through the next newline, preventing a valid-looking suffix from becoming a packet. Disconnect/end flush partial bytes; reconnection never joins old fragments. Raw transport reads are capped at 4,096 fixture bytes / 512 actual-read bytes. Sessions stop at 10,000 transport records.

RX config IDs must be 1–72, payload length 1–255 with exactly twice as many lowercase hexadecimal characters, RSSI an integer in -164..91 dBm, SNR a finite two-decimal value in -32..31.75 dB on the signed quarter-dB grid. Receiver uptime is a nonnegative signed-64-bit-range microsecond value. STATE revision is uint32. Invalid/missing values are rejected, not replaced by zeros or previous fields.

The Phase3 diagnostic payloads previously transmitted were repeated ASCII `P` bytes. **There is no wire packet sequence number, TX boot/session identity, scheduled-attempt count or durable TX ledger in RX.** Do not parse the payload as an invented packet ID. A local receiver configuration includes its configured TX-power field, which does not establish the remote transmitter's power.

Every accepted RX is an observed notification, with packet ID null. Exact repeated `(connection/segment, receiver boot, receiver uptime, local config, payload)` identities are logged as duplicate notifications and excluded from count. Identical payloads at different uptime values remain separate receptions. This is serial-notification deduplication, not proof of unique over-air messages. Boot changes/explicit BOOT reset the host segment; decreasing uptime creates an ambiguity boundary, not an inferred TX reset or loss. Disconnect clears the current identity/configuration. Intervals use consecutive receiver uptime values only within the same connection, boot and observed configuration. Aggregated RX signal means cover the entire host session and are labelled accordingly.

Missing configuration is valid on BOOT/REG/ERROR or before any STATE/RX; UI shows UNKNOWN. RX with a missing/invalid config is rejected because this profile requires it. Missing/partial boot fields are never manufactured. Host session and segment identifiers are explicitly namespaced `host:` and do not assert a physical device boot.

Legacy `DATA,...`, TX_COMMAND/TX_DONE, ARMED/batch responses, unknown firmware versions and ESP32 ROM boot text are **unsupported** in this receiver profile. They remain visible in raw/error evidence; none supplies a receiver success or denominator. Supporting another production format or a trustworthy attempt ledger needs separate reviewed protocol work, not automatic format guessing.

**VERIFIED PDR: UNKNOWN.** Received counts/signals/timing are supported when valid RX is present; TX attempts, RF losses, loss bursts, energy, switching overhead and counterfactual performance remain null. Silence means no serial telemetry, not failed RF delivery. Future firmware requirements include suitable TX/boot identities, durable attempted-transmission provenance and validated RX-coverage linkage. Firmware modification/flashing is not authorized here.
