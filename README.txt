FULL72 + HISTORICAL V2 REAL EVIDENCE AUDIT
===========================================

Extract the two files in the ZIP into the original Adaptive-LoRa-Project folder.
Run:
    Start_FULL72_Actual_Evidence_Audit.bat

This is NOT another synthetic test. It checks SAVED REAL sessions, validates
line-level SHA256, UART CRC, LoRa packet CRC, pairing identity, exact config
PHY register values, CSV/summary consistency, and searches for the old #1 to
#25 manual physical switch (SYNCED + >=3 distinct verified SF9 target packets
under the same TX boot and a new epoch).

It does not open the RX/TX serial ports, rewrite configuration, flash anything,
modify SQLite, edit original session files, or grant RF operating authority.
Data is printed to CMD and a report is placed in the Windows %%TEMP%% folder.
A saved FULL72 baseline is real physical evidence but does not itself grant a
new controlled commissioning PASS or certify RF operation.

If neither recorded session is found, check whether --output was customized in
the original launcher. The expected default is:
  Runtime\LegacyLive\portable-v2\PORTABLE_V2_FULL72\live\sessions\
  Runtime\LegacyLive\portable-v2\live\sessions\

This tool never upgrades evidence from PORTABLE_V2 to PORTABLE_V2_FULL72.
