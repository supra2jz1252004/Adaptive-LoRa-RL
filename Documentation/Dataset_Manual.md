# Dataset manual

Version 0.2.0 · Phase 2 complete · **STOP FOR REVIEW.**

Data/Raw/indoor_dataset.csv is immutable. Its SHA-256 is `414699cf70f1c7cdad62ce29a42cc427ee7c3dc077dc108786efafc698590718`. All 1,752 rows, 44 run IDs, 872 received and 880 inferred-loss designations are preserved. Recorded-attempt PDR is 49.7716895%; the physical denominator is incomplete. The 16 original column strings survive unchanged in `original_row`. Lost RSSI/SNR remain missing. No raw row was discarded, rewritten or promoted to formal evaluation.

Seven tiny pilots retain prior quarantine provenance: 20 rows, comprising 17 receptions and three inferred misses. They remain in Raw, prior quarantine copies and Phase 2 Clean, with windows excluded. The mixed-floor run is segmented at CSV line 426 into 42 recorded floor-14 and 10 floor-13 rows, preserving its original run ID. The GPS fix-1 / satellites-0 row at line 222 retains its coordinates with GPS_REVIEW_REQUIRED. No route or distance is invented.

Current clean data is `Data/Clean/phase2_751911d125205c47d1037d26/clean_attempts.csv`. Its 1,752 historical rows and 10 simulator attempts are labeled by evidence_domain; reports never pool them. The evidence table separately preserves unknown, rejected, duplicate and discontinuity records. See [pipeline contract](Phase2_Data_Pipeline.md) for every inclusion/transformation rule and [schema dictionary](Phase2_Schemas.md) for all columns.

| Window size | Complete | Partial | Attempts in partials | Complete zero-reception | Complete PDR>=90% |
|---|---:|---:|---:|---:|---:|
| 5 | 335 | 26 | 57 | 103 | 89 |
| 10 | 160 | 34 | 132 | 28 | 43 |
| 20 | 69 | 35 | 352 | 1 | 14 |

Every size represents all 1,732 non-pilot historical attempts once. Partials are retained. These are descriptive evidence windows, not RL-policy comparisons. Unknown packet counts are null and unknown intervals never mean failures. A complete recorded window still has an uncertified physical denominator. Signal statistics use direct receptions only. All learning/evaluation eligibility remains false.

Split metadata groups by original run/session/day, retaining null for unknown routes and UNASSIGNED for split assignment. Historical file-container sessions are explicitly synthetic; the historical timezone is unknown. Segments of a run must stay together in any future split.

Phase 0 audit files remain under Data/Derived root. Phase 2 outputs are under `Data/Derived/phase2_751911d125205c47d1037d26`. The existing Phase 1 summary's unsupported trailing miss is withheld, leaving seven receptions plus three admitted misses. The old source is unchanged. See PHASE_2_REPORT.md for exact counts and limits and the manifest for hashes/lineage. The previous dataset manual is archived under History/Phase1.
