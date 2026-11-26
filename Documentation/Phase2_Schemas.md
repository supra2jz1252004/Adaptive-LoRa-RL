# Phase 2 schema and column dictionary

Version 0.2.0 / schema 2.0. STOP FOR REVIEW.

CSV booleans are true/false; arrays/objects are JSON cells; blank cells are null, not zero. Rows validate against the executable registry before publication. All table columns are listed below. The JSON schema describes individual decoded rows; evidence and denominator cross-field constraints are also enforced in Python.

## attempt_evidence

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| config_id | int or null | Legacy configuration index 1..72, not an RL action. |
| sf | int or null | Spreading factor. |
| bandwidth_khz | int or null | Bandwidth in kHz. |
| coding_rate_denominator | int or null | Denominator of coding rate 4/N. |
| tx_power_dbm | int or null | Configured transmit power dBm; not a measured power. |
| segment_id | str | Stable safe-continuity segment; label changes also split segments. |
| packet_id | int or null | Original or explicitly inferred uint32 ID; null for unknown intervals. |
| evidence_type | str | Classification; UNKNOWN_CENSORED is never an attempt or a loss. |
| is_attempt | bool | Whether admitted to the recorded-attempt denominator. |
| legacy_received | int or null | Unchanged original CSV 0/1 designation; null for new sessions. |
| timestamp | str or null | Original observation timestamp, unconverted; no timestamps invented for losses. |
| floor | str | Original recorded label; not a verified physical position. |
| place | str | Original place label. |
| gps_fix | int or null | Original/decoded GPS fix 0/1; null if unavailable. |
| latitude | float or null | Original/decoded latitude degrees; retained even if questionable. |
| longitude | float or null | Original/decoded longitude degrees; retained even if questionable. |
| satellites | int or null | Original/decoded satellite count. |
| rssi_dbm | float or null | Decoded RSSI dBm; null on all non-reception records. |
| snr_db | float or null | Decoded SNR dB; null on all non-reception records. |
| gps_quality | str | NO_FIX, GPS_REVIEW_REQUIRED, UNVERIFIED_FIX, or NOT_AVAILABLE. No distance admission. |
| quarantined | bool | Inherited pilot quarantine, based on protocol adequacy, never PDR. |
| window_admissible | bool | Admitted attempt outside pilot quarantine; does not imply learning eligibility. |
| reason | str | Evidence admission or exclusion explanation. |
| original_row | dict or null | All original CSV strings unchanged; null for journal-derived evidence. |

## transport_event

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| event_kind | str | Original event kind, including accounting/diagnostic records. |
| observed_monotonic | float | Original finite monotonic observation time. |
| epoch_id | str | Original host observation epoch, not proof of a physical boot. |
| payload | dict | Original event payload; raw bytes retained as hex by the Phase 1 producer. |

## session

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| session_kind | str | PHASE1_JOURNAL or HISTORICAL_FILE_CONTAINER (not a physical session). |
| started_utc | str or null | Original start timestamp; null if historical physical start is unknown. |
| completion_status | str | Completed, absent, invalid, interrupted, or historical unknown. |
| recovery_required | bool | Whether journal/completion defects require explicit recovery. |
| issues | list | Inspection findings; source evidence is never overwritten. |

## run

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| segment_ids | list | Ordered derived segments, retaining this original run ID. |
| attempts | int | Recorded admitted attempts including quarantined rows. |
| received | int | Direct receptions. |
| inferred_lost | int | Recorded missed attempts, with type distinctions in evidence table. |
| unknown_interval_count | int | Number of explicit unknown markers; not number of lost packets. |
| denominator_complete | bool | False: total physical transmissions cannot be certified by this pipeline. |
| floor_labels | list | Recorded floor labels in encounter order. |
| flags | list | Evidence-quality limitations. |

## boundary

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| segment_before | str or null | Segment ending at this boundary. |
| segment_after | str or null | Segment beginning at this boundary. |
| reason | str | Reason inference/windows must stop. |
| physical_boot_confirmed | bool | True only for an explicit simulated boot, never an ID heuristic. |
| unknown_cardinality | bool | Whether unobserved attempts have unknown cardinality. |

## run_quality

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| status | str | Protocol/evidence status, independent of PDR. |
| reasons | list | Decision reasons and limitations. |
| quarantine_source | dict or null | Exact prior decision source reference. |
| usable_for_learning | bool | False until a separately approved experimental admission policy exists. |
| usable_for_evaluation | bool | False; no formal evaluation admission in Phase 2. |

## split_metadata

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| group_run | str | All segments from one run must remain grouped. |
| group_session | str | Physical session where known, otherwise historical file container. |
| group_day | str or null | Original recorded calendar day; historical timezone not certified. |
| group_route | str or null | Explicit route if recorded; null otherwise, never inferred from floor. |
| assignment | str | UNASSIGNED: no training or splitting performed. |

## decision_window

| Column | Type | Meaning |
|---|---|---|
| schema_name | str | Table schema name. |
| schema_version | str | Table schema version. |
| pipeline_version | str | Producer pipeline version. |
| record_id | str | Stable content-derived row identifier. |
| generated_utc | str | UTC generation time; retained on an identical rerun. |
| source_file | str | Primary project-relative source file; additional sources are in lineage. |
| source_sha256 | str | SHA-256 of exact original primary source bytes. |
| source_session_id | str | Original session ID, or explicitly synthetic historical file container ID. |
| source_run_id | str or null | Original run ID; null for session-only records. |
| source_ref | str | Primary reference: csv physical line, JSONL physical line, or document. |
| config_hash | str or null | SHA-256 of radio tuple [SF,BW kHz,CR denominator,power dBm]; null when unknown/multiple. |
| pipeline_config_hash | str | SHA-256 of canonical pipeline policy JSON. |
| evidence_domain | str | HISTORICAL, SIMULATED or LIVE_EXPLORATORY; domains are never pooled in reports. |
| lineage | list | Objects with source_file, source_sha256, source_ref, session_id, run_id, packet_id. Exact original references. |
| config_id | int or null | Legacy configuration index 1..72, not an RL action. |
| sf | int or null | Spreading factor. |
| bandwidth_khz | int or null | Bandwidth in kHz. |
| coding_rate_denominator | int or null | Denominator of coding rate 4/N. |
| tx_power_dbm | int or null | Configured transmit power dBm; not a measured power. |
| window_id | str | Same stable identifier as record_id. |
| segment_id | str | One safe-continuity segment only. |
| target_attempts | int | Requested window size 5, 10 or 20. |
| attempt_ids | list | Ordered clean evidence record IDs; every admitted row appears once per size. |
| start_attempt | int | First packet ID in this window. |
| end_attempt | int | Last packet ID in this window. |
| floor | str | One recorded floor label. |
| place | str | One recorded place label. |
| attempts | int | Received plus recorded missed attempts; unknowns excluded. |
| received | int | DIRECT_RECEIVED count. |
| inferred_lost | int | Sequence, timing or legacy unverified loss count. |
| explicit_missed | int | Simulator-supported explicit missed attempts. |
| unknown_count | int or null | Null when denominator completeness is unknown; never treated as zero losses. |
| unknown_interval_count | int | Unknown markers attached at segment edges; interval cardinality remains unknown. |
| pdr_observed | float | received / attempts; descriptive recorded-evidence ratio, not certified physical PDR. |
| mean_rssi | float or null | Mean of direct-reception RSSI only, dBm. |
| median_rssi | float or null | Median received RSSI, dBm. |
| min_rssi | float or null | Minimum received RSSI, dBm. |
| mean_snr | float or null | Mean received SNR, dB. |
| median_snr | float or null | Median received SNR, dB. |
| min_snr | float or null | Minimum received SNR, dB. |
| maximum_consecutive_loss | int | Longest run of admitted missed attempts within this window. |
| no_reception | bool | Zero receptions among positive admitted attempt count; never a silent unknown interval. |
| complete | bool | Exactly target_attempts recorded attempts; does not certify a physical denominator. |
| partial_reason | str or null | Reason fewer than target attempts; null for complete windows. |
| evidence_quality | str | Conditional evidence category; leading legacy/timing assumptions distinguished. |
| evidence_counts | dict | Count by evidence type, including explicit simulator support. |
| censored | bool | True because physical attempt denominator is not certified. |
| usable_for_learning | bool | False pending future admission protocol. |
| usable_for_evaluation | bool | False in Phase 2. |

## Artifact envelopes and nested references

All non-tabular data artifacts use schema_version, pipeline_version, generated_utc and pipeline_config_hash. `sources` entries contain source_file, sha256 and bytes; table lineage entries use source_sha256 for the same exact byte hash. source_run_ids/source_session_ids enumerate covered original identities. Source run/session can be null only when the source is session-wide or policy-wide. Aggregate documents identify original row/event references through their row tables and lineage rather than claiming a single originating row.

Pipeline manifest: schema_name, build_id (content identity), semantic_sha256 (all table rows without generation time), pipeline_code (source_file/sha256 for each Application Python module), clean_directory, derived_directory, hardware_io_performed=false, phase (review stop), artifacts (path/schema_name/row_count/sha256), recovery_manifests (recovery metadata). The manifest excludes its own hash to avoid a circular checksum; the release delivery receipt hashes it externally.

Clean publication receipt: common artifact metadata, schema_name, build_id and sha256 of clean_attempts.csv. It allows verified adoption after an interruption between directory renames.

Quality summary: common artifact metadata, schema_name and result. result contains by_domain, discrepancies, recovered_sessions, pdr_definition, unknown_definition, learning_performed and formal_evaluation_eligible_runs. by_domain contains clean_attempts, received, recorded_missed, recorded_attempt_pdr, evidence_types, run_count, run_quality, quarantined_attempts/runs, gps_review_rows and windows. Each window-size entry contains total, complete, partial, partial_attempts, censored, zero_reception, zero_reception_complete, pdr_at_least_90, pdr_at_least_90_complete, represented_attempts, configuration_coverage, location_coverage and evidence_quality. These are counts except recorded_attempt_pdr, the dictionaries and reference lists. Discrepancy entries contain the exact source reference, reason, summary_trailing_lost and admitted_trailing_lost.

Traceability document: common artifact metadata, schema_name and result with status, records_verified, source_files_verified and window_sizes.

Recovery manifest: schema_name, common versions/time/policy hash, source_session_id, source_run_ids, sources, issues, recovered_records, artifacts and interpretation. issues contain reason and, for journal damage, original line, byte_offset and byte_length (0-based byte offsets, 1-based lines). Artifact entries contain path and sha256. source_line_map.json is an ordered list of original line/byte_offset/byte_length for each recovered record; its schema, version, source session/run identity, original file/hash and generation timestamp are supplied by the accompanying recovery manifest. recovered_events.jsonl retains original schema-1 envelopes and original run/session IDs without rewriting source timestamps. original/ contains exact source snapshots, not new measurements.

Phase 1 source envelope remains schema_version=1: session_id, run_id, epoch_id, observed_utc, observed_monotonic, evidence, kind, payload. Transport payload has kind, at, raw (hex/preview), detail and node. New run_started payload adds requested_config (sf/bandwidth_khz/coding_rate_denominator/tx_power_dbm), attempt_anchor (packet_id/config/at or null), expected_first (ID or null) alongside existing metadata. New run_stopped payload adds attempt_boundary (epoch_id/config_id/last_attempted_id/evidence or null). These additive fields do not reinterpret older source records. Config status fields and peer-verification limits are described in Phase1_Foundation.md and Firmware_Protocol.md.
