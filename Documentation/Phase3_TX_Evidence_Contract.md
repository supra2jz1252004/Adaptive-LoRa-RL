# Mobile transmitter evidence contract — proposal0.1

Phase3 model0.3.0. **OFFLINE INTERFACE ONLY. STOP FOR REVIEW.** No durable logger or production RF protocol change is deployed. `Application/PHY/tx_evidence.py` validates proposed records and produces review candidates; it never inserts Phase2 attempts or counts unknown intervals as losses.

## Identities, clocks and transitions

| Field / event | Proposed semantics |
|---|---|
| device_id | Fixed12-hex factory eFuse MAC-derived identity; inventory actual board mapping; not authentication |
| boot_id |32-hex128-bit boot nonce plus boot metadata; physical entropy/uniqueness must be validated. Durable boot counter + nonce is preferred; detect repeated identities on import |
| session_id | Collector-assigned capture/export session in the source envelope; it is not the boot identity |
| attempt_id | Monotonic64-bit per boot; reserve before dispatch, never reuse on timeout; new boot resets numbering with new boot_id |
| record_sequence | Monotonic64-bit journal sequence; gaps/overflows remain explicit |
| config_id / revision | Full catalog tuple mapped by a hashed72-entry catalog plus increasing revision; changing tuple requires new revision and a readback snapshot |
| payload_bytes / sha256 | Exact sent buffer length/hash. Hash the finished RF bytes; do not put a self-referential hash into that payload |
| tx_command_us / tx_done_us |64-bit boot-monotonic `esp_timer_get_time()` microseconds; command immediately before MODE_TX, done on observed TxDoneIRQ; not UTC or measured RF edges |
| send_status | INTENT_ONLY, TX_COMMAND_ISSUED, RADIO_TX_DONE, TIMEOUT, ABORTED. Only RADIO_TX_DONE has done timestamp; it proves local completion observation, not RX delivery |
| persistence | RAM_ONLY, BATCH_COMMITTED, UNKNOWN; imported committed marker requires independent verification, not trust in a field alone |
| evidence_domain | SIMULATED or LIVE_EXPLORATORY, never mixed in the same boot; current tests are simulated |
| gap_before | Overflow, missing sequence, failed storage, uncertain boot prefix or other continuity break |

Reservation/intent is not proof that the radio started. Append TX_COMMAND_ISSUED only after the SPI command is issued; append completion when IRQ is observed. Each final attempt record is a materialized view of its journal transitions, not several duplicate attempts. Deduplicate exports by device/boot/attempt plus source hash; reject conflicting records. A transition journal additionally needs reason/error, firmware/core/library hashes, config readback, reset cause, clock specification and capture/export file identity. `TxAttempt` is the minimal normalized view, not the entire storage envelope.

## Practical local storage for a mobile power-bank node

Use a bounded RAM ring (proposal256 fixed records ×about 96 bytes≈24 KiB), then append batched versioned records to a reserved local flash filesystem or separately approved SD storage. The 96-byte size is a binary-layout budget, not the size of JSON records. Keep strings/dictionaries outside each record. Flush when64 records accumulate or30 seconds elapse; append a batch trailer with schema, boot, first/last sequence, byte count, checksum and previous-batch hash. A later importer accepts only verified complete prefixes. Checksums detect corruption; they do not prove physical durability or authenticity. A successful API flush or close is not a power-loss guarantee until the actual filesystem, flash and brownout behavior are tested.

At an illustrative2 s interval,43,200 records/day ×96 bytes≈4.15 MB/day before framing/write amplification. Count/time batching can mean roughly 2,880 flush opportunities/day, rather than one flash commit per packet. Actual erase wear depends on partition size, sector granularity, garbage collection, write amplification, temperature and the identified flash chip's endurance. Estimate wear from bytes written ×write amplification /partition size, then compare with the chip specification; no lifetime or endurance number is certified here. Measure RAM use, heap fragmentation and filesystem costs on the actual ESP32 core before choosing this budget. A one-write-per-boot counter is still vulnerable to interrupted commits and repeated resets; use redundant monotonic records with validity markers, not assumed atomicity.

A reset may lose all uncommitted RAM records, including completed transmissions. A power cut between RF transmission and a durable record cannot be reconstructed exactly by receiver timing. Conversely a durable intent does not establish RF transmission. Persisting every intent also fails to eliminate this window and adds wear. Therefore **no complete physical attempt ledger is promised**. Retain UNKNOWN_CENSORED tails and prefixes and report their duration/extent without inventing packet cardinality.

Ring overflow produces a LOG_GAP with affected record range if known; loss of even that marker makes continuity unknown. Storage full/error stops a supervised campaign and preserves prior segments; do not silently overwrite unexported data. Keep a RAM fault indicator, print it on USB if available, and mark the boot/session incomplete. A future autonomous system's response to storage failure is a separate recovery design, not implemented now.

## Export and minimal Phase2 integration path

1. After the mobile run, connect TX for an explicitly approved export. Record the reset caused by USB/DTR if any; it must not destroy old boot files. Export immutable per-boot files plus a manifest, checksums, complete-prefix range, firmware/catalog versions and logging gaps. Keep original exports in new exclusive session paths; preserve old Raw unchanged.
2. Introduce a separately versioned RF format, for example `PKT2,device,boot,attempt,config_revision,...`, carrying sufficient identity on air. Keep legacy PKT decoding unchanged. Recalculate payload length/airtime for this longer format before deployment. The current diagnostic P payload intentionally does not implement this protocol.
3. Extend RX capture to persist wire identity, exact payload/hash, receiver boot/config-readback, sequence and receive clock; record all port gaps, storage/parse failures and receive coverage. Align clocks by an explicit measured mapping with uncertainty, never by equating two boot timers or using an assumed2 s period.
4. A new versioned adapter joins exact TX/RX keys, hashes, tuple/revision and domains. Validate committed batch prefixes, firmware identity, reset boundaries, storage gaps and receiver coverage before admitting real explicit attempts. TX_DONE without matching reception can count as an observed miss only inside an approved, continuous RX observation interval with a verified logging contract. Outside that coverage it remains unknown. Failure/timeout/intent records remain distinct from completed sends.
5. Add fixtures for truncation, reboot identity collision, clock rollback, overflow, duplicate exports, conflicting hashes, RX disconnection and simultaneous configuration changes. Run the existing Phase2 conservation/unknown invariants on the new adapter, publish a new schema/build and review before physical evaluation admission.

Current `inspect_records()` rejects duplicate keys, backward clocks/IDs/revisions, mixed domains and tuple changes without revision; it detects gaps without synthesizing rows. `durable_completion_candidate` means only that supplied fields say committed+done; receiver key match is diagnostic and does not establish payload/config/coverage proof. Every returned record has `phase2_admission=False` and UNKNOWN_CENSORED. Historical1,752 rows, seven pilot quarantines and simulator classifications remain untouched. The legacy packet ID and sequence gaps remain inferred evidence.
