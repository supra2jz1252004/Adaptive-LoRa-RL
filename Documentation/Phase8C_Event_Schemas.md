# Phase 8C proposed event schemas

Build `96a077d9bcae0307571071aa`. Machine-readable schemas: `Results/Phase8C/96a077d9bcae0307571071aa/tx_attempt_schema.json`, `rx_observation_schema.json`, `capture_coverage_schema.json` and `accounting_bundle_schema.json`.

All are proposed synthetic-only contracts, not descriptions of deployed firmware. The detailed field meanings, durability, clock and identity assumptions are in [the accounting design](../PHASE_8C_PACKET_ACCOUNTING_DESIGN.md). Records reject extra fields, unknown protocol/domain and inconsistent canonical configurations. Counter values are canonical unsigned decimal strings; runtime validation additionally enforces uint64 (`x-uint64`). CRC32 excludes the checksum field and detects accidental corruption only. SHA-256 binds canonical event arrays and raw payload bytes. No secret/authentication key exists.

`evidence_refs` and qualification flags are synthetic assertions in this version; they are not proof a physical prerequisite was verified. A separately designed physical admission adapter must validate referenced evidence and qualified firmware itself. Missing legacy fields stay absent/UNKNOWN.
