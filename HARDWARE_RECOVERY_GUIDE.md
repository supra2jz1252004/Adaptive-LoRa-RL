# Recovery and rollback

This guide is a procedure, not standing hardware authorization. Never reuse a consumed approval or guess current COM ports.

New firmware starts DISARMED, passive RX at433.92MHz/#25. NVS records boot identity and the highest accepted RF session; attempt records stay in a bounded10-frame RAM window to avoid per-packet flash wear. Restart changes boot identity; unfinished windows remain unknown. Pair authentication and monotonic session/transaction identifiers reject stale control.

Both nodes independently expire a180s-or-shorter trial to rendezvous. A successfully transmitted commit acknowledgement precedes TX switching; RX uses acknowledgement receipt plus6s. Lost ACK/commit/apply/link messages reach a bounded timeout/reversion. This is software-tested; clock/airtime/half-duplex behaviour must still be qualified physically.

STOP on RX stops/reverts the local radio and closes the serial session. It does not assert that the remote TX heard a stop. The remote trial/session lease bounds any remaining activity. Disconnected/corrupt telemetry disarms the host; no automatic reconnect or re-arm occurs. A remote power restart returns passive to rendezvous, requiring a new explicit RF session and reliable power, not permanent TX USB.

The task watchdog checks the firmware loop; the per-frame TxDone wait is bounded. Actual fault/reset behaviour remains a hardware qualification item. If supply/hardware is unhealthy, bring the boards back together and resolve the physical fault under approval instead of repeatedly commanding RF.

Rollback learner: export current raw evidence/checkpoint, stop/disarm, preserve the current SQLite file, verify a prior checkpoint and restore it into a NEW path using Application.Final.manage. Reopening never restores arming. Rollback firmware: use a hash-verified full flash backup for the exact board, under separate explicit flash/RF-startup approval. Old production firmware may transmit automatically on reset; do not boot it as an unreviewed recovery shortcut.

Known original flash backups are retained under Results/Hardware_Phase3/20261004_validation_01/production_flash. They describe the old board mappings, not proof of today's ports or installed image. Take a fresh backup before installing this release.


Current update —16October2026: candidate final-demo-1.0.1 and the separate RX backup/segmented-install guard supersede the old full-flash installation proposal. No hardware has been accessed. Approval A/B remain pending. See Documentation/RX_Installation_Runbook.md, Tools/Hardware/rx_install_plan.json and Results/Final/RX_Installation_Review for exact commands, hashes and tests. NVS/partition bytes are preserved during installation; first boot has a separate Arduino NVS-formatting risk. Existing originals, models, raw data and earlier firmware builds remain preserved.
