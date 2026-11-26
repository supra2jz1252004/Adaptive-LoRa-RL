# Current physical PHY evidence —5 October 2026

PHY model 0.3.0. **Phase 3 partially physically validated: Stage A PASS and the authorized Stage B PASS (30 local TX_DONE, 30 matching receptions). STOP FOR REVIEW.**

Current user authorization covered Stage A and conditionally Stage B in one request, superseding the historical separate-approval language below. Both passed. Read [the current report](../Results/Hardware_Phase3/20261004_validation_01/HARDWARE_VALIDATION_REPORT.md) and [current handoff](../CHATGPT_HANDOFF.md).

| ID | SF/BW kHz | Reg1d | Reg1e | Original Reg26, both boards | Candidate Reg26, both boards |
|---|---|---|---|---|---|
| 1 | 7/125 | 0x72 | 0x74 | 0x04 | 0x04 |
| 37 | 10/125 | 0x72 | 0xa4 | 0x04 | 0x04 |
| 49 | 11/125 | 0x72 | 0xb4 | 0x04 | 0x0c |
| 61 | 12/125 | 0x72 | 0xc4 | 0x0c | 0x0c |
| 67 | 12/250 | 0x82 | 0xc4 | 0x04 | 0x0c |

Both boards agree on all recorded static fields. Reg01=81 and FRF=6c4000; see [Reg01 review](../Results/Hardware_Phase3/20261004_validation_01/Reg01_Review.md). Both uploads and 20 readback cases passed, then all 30 diagnostic packets completed and matched. The hardware sketch 0.1.1 and its identifier-only correction are versioned in the session; old source remains preserved.

The prepared probe initially failed ESP32 compilation because RX/TX enum identifiers collided with core pin constants. A separate PhyProbe 0.1.1 copy renames those identifiers only; old source/results are intact. COM3 flash read failed at 460800 baud, then completed at 115200. COM11 candidate upload failed at 115200, then one bounded 57600 retry passed with image verification. Both full 4 MB production backups are retained. A later approval-service usage-limit interruption executed no command; work resumed after the user said Continue. Bulk-transfer root cause remains unproven; 12 READ replies per board and all subsequent RF batches passed without UART failure or unexpected reboot.

Both boards are currently disarmed idle/config 1 under the candidate diagnostic. Production restoration is documented but not executed. Theoretical RF airtime and estimated electrical energy remain distinct from the measured software command-to-TX_DONE intervals. RF waveform duration, carrier accuracy, current, energy, long-range PDR and final action ranking remain unmeasured. Uniform P payloads contain no wire packet ID; batch/size/order alignment is diagnostic only. Placement, distance and antenna gain were not measured. All 72 catalog configurations remain. Both 24-entry proposals remain provisional. The 1,752-row dataset and seven tiny quarantined runs remain exploratory/historical, with Raw and quarantine provenance unchanged. No RL, autonomous selection, production recovery deployment, large campaign or Phase 4 was started.

---

# Historical offline plan/audit —25 September2026

The following original text describes the pre-hardware state. Its NOT EXECUTED, unknown-toolchain and separate-approval statements apply to that date, not the completed session above. It is retained for provenance and the unchanged offline acceptance script. Do not treat old command templates as instructions to rerun hardware.

# Phase 3 PHY, serialization and timing audit

Version 0.3.0 · 25 September 2026 · **OFFLINE VERIFIED, NOT PHYSICALLY VALIDATED. STOP FOR REVIEW.**

## Verified starting state

The review copy and actual OneDrive Desktop project matched all 274 Phase 2 delivery files before implementation. Phase 2 build `751911d125205c47d1037d26` and its 131-test result were present. No initial scope discrepancy was found. The prompt's 1,752 attempts are **recorded historical attempts**, including inferred rows, not a complete physical TX ledger. Current firmware binary identity, ESP32 core, board FQBN and COM assignments are unknown. The unmodified source sketches contain 346 TX and 448 RX lines.

## Configuration evidence

| Item | Source-selected value | Qualification |
|---|---|---|
| Carrier | 433,000,000 Hz on both nodes and control | Explicit `LoRa.begin`; 32 MHz crystal assumed by library; verify registers/board |
| DATA | Default SF7 / BW125 kHz / CR4/5 / 10 dBm; 72 catalog tuples | TX sets all four; RX DATA config sets SF/BW/CR, not its own TX power |
| Control | SF9 / BW125 kHz / CR4/5 / 17 dBm | One radio switches PHY on the same carrier |
| Header | Explicit | Default `beginPacket(false)` and receive/parse size0 |
| CRC / sync | Enabled / 0x12 | Explicit calls on each application path |
| Preamble | 8 programmed symbols | Neither legacy sketch calls a setter; inferred from reset Reg20/21=00/08 |
| IQ / hopping | Normal IQ / hop period0 | No sketch setter; reset assumptions require readback |
| PA path | PA_BOOST; PA_DAC0x84; OCP100 mA | Library default output argument and power<=17 path, not measured output |
| AGC / LNA | Reg26 initially0x04; Reg0c OR0x03 | Source behavior; these HF boost bits are not proof of LF receiver performance |
| Limits | SF6 excluded; maximum255 payload bytes | Model only SF7–12, BW125/250/500, CR denominator5–8; catalog uses125/250 and5/7 |

`Application/PHY/registers.py` predicts static fields for the diagnostic sketch. Missing observations return UNKNOWN, never a synthetic readback. Reg1e compares mask0xfc so timeout bits do not falsely fail; Reg26 uses mask0x0c for DE/AGC. Its PA predictions refer to TX and the new probe, **not legacy RX DATA power**, which is not explicitly programmed. Reg01 LF-bank selection is a separate unresolved item.

## LDRO finding and local correction

The archived and installed library identify LoRa0.8.0. Its `setLdoFlag()` performs `1000 / (BW / (1L << SF))` with integer arithmetic, then tests `>16`. SF11/BW125 and SF12/BW250 have exact Tsym=16.384 ms but evaluate to integer 16. The original compiled source, driven through the firmware's SF/BW setters in a simulated SPI register bank, reproduces this issue. Both firmware nodes call these setters on DATA/control paths; both would be affected when built with this source. This does not establish the identity of either flashed binary.

| Catalog groups | Required DE | Original source DE | Result |
|---|---|---|---|
| IDs49–54: SF11/BW125, both CRs/all powers | 1 | 0 | Six affected tuples |
| IDs67–72: SF12/BW250, both CRs/all powers | 1 | 0 | Six affected tuples |
| IDs61–66: SF12/BW125 | 1 | 1 | Six already-correct tuples |
| Other54 tuples | 0 | 0 | Unaffected |

Manufacturer rule: DE is required for symbol duration greater than16 ms, with matching settings at both ends. The isolated `Firmware/Phase3_Validation/LoRa_0.8.0_ldro1` compares `1000ULL*(1ULL<<SF) > 16ULL*BW`, using64-bit arithmetic and preserving other Reg26 bits. The diff changes only this arithmetic; local package name/version also distinguish the candidate. All 72 tuples pass host register checks, including reversed setter order and unrelated-bit preservation. No global Arduino file or original firmware was patched. The installed candidate is **not** claimed fixed on hardware.

Two additional limits surfaced. `setGain()` overwrites Reg26 and could clear DE; current sketches and probe do not call it. `RegOpMode` writes `0x80 | mode`, clearing bit3 even at 433 MHz; Semtech Rev4 describes that bit as LF versus HF register-bank access. Record this discrepancy and read Reg01 before RF review; do not infer that it already caused reception failures. Neither issue is silently bundled into the minimum LDRO patch. Readback/errata review must settle the LF-bank concern before authorizing RF.

## DATA byte audit

The RF string is ASCII `PKT,ID,SF,BW_KHZ,CR_DENOMINATOR,POWER,FIX,LAT,LON,SATS`. There is no application newline or NUL. USB `DATA,...,RSSI,SNR` and CSV columns are not transmitted. ID is an unsigned32-bit number starting1 and eventually wrapping; SF changes character count at 10; coordinates are six-decimal text or `NA`; signs, digit counts and satellite count change length. `payloads.py` accepts already-serialized coordinates so Python does not claim to reproduce Arduino floating-point rounding.

| Configuration | Profile | ASCII bytes | Required-DE ToA ms |
|---|---|---|---|
| 1 | no_fix_id1_sat0 | 26 | 61.696 |
| 1 | no_fix_id1000_sat0 | 29 | 66.816 |
| 1 | fix_id1000_local_sat8 | 43 | 87.296 |
| 1 | bounded_longest_valid_fields | 54 | 102.656 |
| 61 | no_fix_id1_sat0 | 27 | 1646.592 |
| 61 | no_fix_id1000_sat0 | 30 | 1646.592 |
| 61 | fix_id1000_local_sat8 | 44 | 2138.112 |
| 61 | bounded_longest_valid_fields | 55 | 2465.792 |
| 72 | no_fix_id1_sat0 | 27 | 1019.904 |
| 72 | no_fix_id1000_sat0 | 30 | 1019.904 |
| 72 | fix_id1000_local_sat8 | 44 | 1363.968 |
| 72 | bounded_longest_valid_fields | 55 | 1593.344 |

Profiles use IDs1/1000 or4294967295. The fixed-location example uses `16.493990,80.501099,8` as a **synthetic serialization example**, not a new GPS observation. `bounded_longest_valid_fields` assumes valid coordinate ranges and satellites0–255; the old sketch does not itself enforce that satellite bound, so it is not an unconditional maximum for malformed state. Tables retain each exact example string. A typical #1 no-fix ID1 string is `PKT,1,7,125,5,10,0,NA,NA,0` (26 bytes). The two fixed32/64 profiles are diagnostic ASCII P bytes, not production DATA. Historical RF bytes were not captured; computed examples must not be relabeled as captures.

## Control byte and timing audit

| Target / transaction | Message | Bytes | Copies | One-copy ToA ms |
|---|---|---|---|---|
| 1 / 1 | CFG | 16 | 1 | 164.864 |
| 1 / 1 | READY | 7 | 2 | 123.904 |
| 1 / 1 | COMMIT | 8 | 3 | 123.904 |
| 1 / 1 | DONE | 6 | 3 | 123.904 |
| 1 / 1 | REJECT | 8 | 2 | 123.904 |
| 72 / 4294967295 | CFG | 26 | 1 | 205.824 |
| 72 / 4294967295 | READY | 16 | 2 | 164.864 |
| 72 / 4294967295 | COMMIT | 17 | 3 | 164.864 |
| 72 / 4294967295 | DONE | 15 | 3 | 164.864 |
| 72 / 4294967295 | REJECT | 17 | 2 | 164.864 |

CFG, READY, COMMIT and DONE form the nominal success branch, with 1+2+3+3=9 RF copies. REJECT has two copies on an alternative branch; summing all 11 as a success handshake would be wrong. Theoretical aggregate RF occupancy is1156.096 ms for target1/transaction1 and1524.736 ms for target72/maximum transaction ID. These sums can include overlapping node transmissions, so they are neither wall-clock handshake time nor unique occupied-channel time. The cost table separates the transmitting node.

Each control send has a45 ms post-send delay, including the last copy:405 ms over the success branch. RX initially delays20 ms. TX uses250 ms guards before and after DONE. READY/COMMIT/DONE wait limits are1600/1600/1800 ms. These node-local intervals overlap; collisions, timeout branches, retransmission on later DATA and blocked sends prevent a simple total-duration bound. Complete switch energy remains unknown because RX/listen, MCU/GPS and idle energy are not measured. Only radio TX components are estimated.

Legacy `endPacket()` blocks until IRQ TxDone and has no timeout. Its return1 is local software completion, not receiver delivery. The TX loop stores `previousSendTime` before sending, then blocks for RF and the 450 ms control listen window. With no CFG, stable pre-send overhead and zero unmodeled overhead, period≈max(2 s, ToA+0.450 s); `scheduling()` exposes additional overhead. This is a software scheduling model, not a measured rate or RF regulatory allowance. GPS parsing pauses during blocking work and verbose115200 serial may also delay execution. High-SF examples exceed the nominal 2 s schedule.

## Reference basis and physical work remaining

The exact model basis is [Semtech Rev4 March2015](https://cdn-shop.adafruit.com/product-files/3179/sx1276_77_78_79.pdf), sections4.1.1.6–7/p31 and register tables. The independent [Semtech driver](https://github.com/Lora-net/LoRaMac-node/blob/672b37deec7589b2e7346d3acb6a0e8ba79fa9fe/src/radio/sx1276/sx1276.c) is pinned and retained with its license. `Research_References/Phase3/README.md` records the later-PDF acquisition limitation. Versioned output is `Results/Phase3/95d8560778d151706a53d106`. All physical values, board/core/library identity, reset defaults, IRQ timing, RF waveform and supply/current require the separate hardware plan. No packet capture or register log has been fabricated.
