# Guarded board maintenance

Current procedure: [practical B.Tech operation](../../Documentation/BTECH_OPERATION.md). RX COM12 was freshly verified on 20 October 2026, disarmed/#1, and its bounded ROM diagnostic succeeded on SYNC attempt four before restoring normal operation. TX COM3 is the last verified mapping; it was not accessed in that diagnostic. Always verify actual role; old COM numbers and approval files are historical.

Use `portable_rx_diagnostic.py` only under scoped diagnostic authorization. `portable_preflight.py` and `portable_backup.py` default to preview. One fresh backup-only approval can cover sequential RX/TX backups, with no separate single-use approval-file ceremony; record its reference. Installation still needs actual layout checks and separate approval for each board. No RF lab/engineer or RF scope is required for disarmed USB maintenance.

`board_flash_guard.py`, `rx_flash_guard.py`, `rx_backup_manual.py` and old diagnostic entry points retain historical fixed-port/build assumptions; do not execute their old commands for FULL72. The new tools reuse only `rx_flash_guard.vendor_runtime()` for integrity-checked esptool loading, not the obsolete installation plan. Vendor files are unchanged. No prepared backup command installs firmware.
