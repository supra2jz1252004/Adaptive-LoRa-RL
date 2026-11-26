# Firmware and serial protocol audit

Phase 0, 12 September 2026. Everything under **Current behavior** is extracted from the supplied source. The recovery design is a proposal, not deployed firmware. Line references use the unchanged originals copied under `Firmware/Stable_Backup/`.

## Current behavior

TX: `Transmitter_WirelessConfig.ino` (346 lines). RX: `Receiver_WirelessConfig.ino` (448 lines). These are the newest discovered application sketches and implement wireless changes. Their contents cannot establish what binary is currently flashed.

Both start at SF7, 125 kHz, CR4/5, TX 10 dBm, 433,000,000 Hz, sync word 0x12, payload CRC enabled. Receiver DATA mode does not set output power because it is receiving. Its `currentTxPower` records the transmitter's advertised/selected power. Control transmission uses 17 dBm. No preamble setter appears in either sketch: eight programmed symbols are inferred from SX127x reset defaults, to be confirmed by register readback. `beginPacket()` uses explicit headers. Semtech requires low-data-rate optimization when symbol duration exceeds 16 ms: SF11/12 at 125 kHz and SF12 at 250 kHz. **Installed LoRa 0.8.0 has an integer rounding issue**: `1000 / (BW / (1L << SF))` truncates 16.384 ms to 16, leaving LDRO off for SF11/BW125 and SF12/BW250. Source arithmetic predicts LDRO on only for SF12/BW125 within this matrix. Confirm actual RegModemConfig 3 bit 3 on both boards before using affected actions. Catalog columns distinguish required and inferred installed LDRO; theoretical comparisons use required LDRO.

The 72 configurations are the Cartesian product SF7–12 × BW{125,250} kHz × CR denominator{5,7} × power{10,14,17} dBm. Power varies fastest. For zero-based indices `s=SF-7`, `b∈{0,1}`, `c∈{0,1}`, `p∈{0,1,2}`, matrix ID = `1+12s+6b+3c+p`. The complete mapping is `Data/Derived/configuration_catalog.csv`; #1=7/125/5/10, #72=12/250/7/17. These are supported values, not certified reliable actions.

### DATA payload and USB output

TX emits ASCII without an application newline inside the RF payload:

```text
PKT,ID,SF,BW_KHZ,CR_DENOMINATOR,TXPOWER_DBM,GPSFIX,LAT,LON,SATELLITES
PKT,25,7,125,5,17,1,16.493990,80.501100,8
PKT,25,7,125,5,17,0,NA,NA,0
```

`ID` starts at 1 on boot and increments once after blocking `endPacket()` completes. It is an ESP32 `unsigned long`, normally 32 bits. Reboots are not distinguished from wraparound in the wire format. Latitude/longitude are printed with six decimal places. Fix means valid TinyGPSPlus location younger than 5,000 ms; satellites have a separate validity test without an age check. The GPS hardware runs asynchronously and can report a recent position with stale satellite information.

RX writes verbose diagnostic lines plus the machine-readable line at 115200 baud:

```text
DATA,ID,SF,BW_KHZ,CR_DENOMINATOR,TXPOWER_DBM,GPSFIX,LAT,LON,SATELLITES,RSSI_DBM,SNR_DB
DATA,143,7,125,5,17,0,NA,NA,0,-108,-6.25
```

The recorder accepts exactly 12 comma-separated fields after checking the `DATA,` prefix. RX only checks the `PKT,` prefix, then retrieves fields; it does not validate field count/ranges or compare advertised configuration against its actual radio registers. Successful reception is physical evidence of decoding, not proof that every advertised field is correct.

Installed LoRa 0.8.0 `packetRssi()` subtracts the low-frequency offset (164 at 433 MHz) from RegPktRssiValue; `packetSnr()` is a signed register value times 0.25 dB. The library RSSI is a library-defined register conversion, not calibrated antenna power. Do not apply another dataset's corrected-RSSI transformation silently.

### Serial commands

Commands are case-sensitive and newline terminated; carriage returns are ignored. RX accumulates at most 100 characters before clearing the buffer.

| Command | Meaning |
|---|---|
| `STATUS` | Reports RX's local configuration variables; does not interrogate TX |
| `NEXT` | Queue next matrix entry, unless pending or already #72 |
| `SET,17` | Queue matrix ID 17; valid IDs 1–72 |
| `CFG,9,125,5,14` | Queue a supported tuple; CR is denominator 5 or 7 |

String `toInt()` parsing is permissive: numeric prefixes and extra fields are not strictly rejected. The Python GUI exposes STATUS and NEXT, not SET/CFG controls.

| Serial event | Exact payload after event name |
|---|---|
| CONFIG_STATUS | `matrix_index,SF,BW_KHZ,CR,POWER` |
| CONFIG_QUEUED | `matrix_index,SF,BW_KHZ,CR,POWER` or `CUSTOM,SF,BW_KHZ,CR,POWER` |
| CONFIG_SENT | `transaction_id` |
| CONFIG_RETRY_NO_READY | `transaction_id` |
| CONFIG_WARNING | `DONE not heard; applying target,transaction_id` |
| CONFIG_SYNCED | `matrix_index,SF,BW_KHZ,CR,POWER` |
| CONFIG_APPLIED_UNCONFIRMED | `matrix_index,SF,BW_KHZ,CR,POWER` |
| CONFIG_ERROR | Free text: invalid index/values, already pending, end of matrix, unknown command |

Transaction ID and matrix ID are different. Transaction ID increments in receiver RAM and restarts after reboot. `loadMatrixConfig()` changes `currentMatrixIndex` immediately when queueing (RX line 170), before radio application. STATUS can therefore mix the target matrix ID with the old tuple. `queueCustomConfig()` never updates the matrix index, so custom switches can also report a stale ID. Future protocol must report actual and pending separately and map all tuples back to IDs.

### Current wireless handshake

Control PHY: same 433 MHz and sync word; SF9, BW125 kHz, CR4/5, 17 dBm, CRC enabled. This is time multiplexing on one radio, not a separate simultaneous radio channel.

```mermaid
sequenceDiagram
  participant PC
  participant RX
  participant TX
  PC->>RX: NEXT / SET / CFG
  RX-->>PC: CONFIG_QUEUED
  TX->>RX: DATA on old PHY
  Note over TX: Switch to control PHY; listen 450 ms
  Note over RX: Print DATA; switch control PHY; wait 20 ms
  RX->>TX: CFG,transaction,SF,BW,CR,POWER (1 copy)
  TX->>RX: READY,transaction (2 copies)
  RX->>TX: COMMIT,transaction (3 copies)
  Note over TX: Wait 250 ms
  TX->>RX: DONE,transaction (3 copies)
  Note over TX: Update tuple; wait 250 ms; apply DATA PHY
  Note over RX: Apply target even if DONE absent
  RX-->>PC: CONFIG_SYNCED or CONFIG_APPLIED_UNCONFIRMED
```

Each control send is blocking with a 45 ms delay after every copy. RX waits 1,600 ms for READY and 1,800 ms for DONE. TX waits 1,600 ms for COMMIT. Invalid TX configuration produces `REJECT,transaction` twice; RX has no explicit REJECT branch and times out waiting for READY. A missing READY keeps the request pending for the next received DATA. A missing COMMIT keeps TX on old data settings, but RX still applies target after DONE timeout. DONE is sent **before** TX applies the new DATA configuration. CONFIG_SYNCED thus certifies receipt of a control acknowledgment, not a post-switch working link.

TX updates `previousSendTime` before the blocking DATA send and control phase (TX lines 274–277). Its 2,000 ms interval is a minimum scheduling threshold, not a guaranteed period. DATA airtime, handshake duration, serial prints, and the 450 ms control listen can extend the period. For an illustrative 44-byte GPS payload at SF12/125/4/5, analytical DATA airtime is 2,138.112 ms and DATA+control listen is at least 2,588.112 ms. At CR4/7 those values are 2,727.936 and 3,177.936 ms. These are calculations, not timed hardware measurements.

## Safety findings

| Severity | Finding and evidence | Consequence |
|---|---|---|
| Critical | RX calls `tryPendingConfig()` only at line 447 after DATA | No DATA means no configuration recovery request |
| Critical | RX applies target without DONE, lines 308–326 | Lost COMMIT can split the radios indefinitely |
| Critical | No post-switch probes, rollback, recovery rendezvous or durable configuration | A bad learner action or one-node reboot can strand the link |
| High | DATA/control windows and repeated packets overlap without explicit per-copy ACK scheduling | READY/COMMIT/DONE copies can collide or be missed during TX; timing needs trace-based validation |
| High | Reboot returns either node to #1, regardless of peer state | USB reopen can break an otherwise working nondefault link |
| High | Blocking LoRa `endPacket()` has no application timeout | A driver/hardware fault can prevent firmware recovery without a watchdog |
| High | Installed LoRa 0.8.0 truncates 16.384 ms in `setLdoFlag()` | SF11/BW125 and SF12/BW250 can lack required LDRO; verify and fix in a reviewed later phase |
| Medium | No protocol version, node identity, boot epoch, replay protection, strict validation | Stale/control traffic and resets are ambiguous |
| Medium | GPS reads pause during blocking sends and delays | UART overflow/stale GPS possible at slow PHYs |

Current manual recovery: stop recording, bring TX near RX, close all port owners, restart both nodes so both load #1, then wait for DATA. There is no reliable existing FORCE RECOVERY serial command. Do not confuse STATUS with a two-node synchronization check.

See `Recovery_Design.md` for the proposed replacement. No autonomous mode or hardware flashing is authorized in Phase 0.


## Phase3 offline update — model0.3.0

STOP FOR REVIEW BEFORE HARDWARE. Source LDRO defect is now reproduced using the actual archived library in host SPI simulation and a project-local arithmetic correction passes72 configurations. Neither library is physically read back or deployed. Full actual byte-length/control/timing/default audit is Phase3_PHY_Audit.md. Legacy application sketches and this current-behavior description remain unchanged; the new diagnostic sketch is isolated in Firmware/Phase3_Validation, starts idle and uses manually matched local configurations rather than the wireless handshake. It is not ESP32-compiled. Phase3_Hardware_Validation_Plan.md gates each future physical stage; Phase3_TX_Evidence_Contract.md is a proposed future wire/ledger integration, not a current protocol revision. All 72 catalog tuples remain available; original DATA-dependent recovery remains unsafe for unattended use.
