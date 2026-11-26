FULL72 PC-SIDE SERIAL DIAGNOSTIC MATCH (20 Oct 2026)

Original source sha256: 22feef35e5b8c65c18cb576ebeb5f56111c9d388577633dc7ab2f4d2f140b779
Patched source sha256:  160a37877a0c8565c3b9fca98af5ab7c2a1a403ebccf45aa5df848eaa17817af

What changed in Application/Final/portable_live.py:
- RX port opens using exactly the previously passing standalone diagnostic settings:
  115200 baud, 8N1, 200ms timeout, explicit flow-control OFF.
- Worker reads 512-byte chunks rather than 4096-byte chunks.
- The 64KiB no-STATUS guard stays in place and now reports the first 96 raw bytes.
- No changes to firmware, RF parameters, 72 catalog, RL, safety supervisor,
  hardware installation, commissioning evidence, or learned data.

IMPORTANT: This is a controlled attempt to match a successful serial transport;
it cannot repair a CP210x/USB stream that produces invalid bytes. The fault
is intermittent (the standalone script once captured four CRC-valid statuses,
but the app later encountered an e0/CRLF flood). Do not declare this fixed
until a real COM status is received by the dashboard, repeatedly.

INSTRUCTIONS (Windows CMD, from project folder):
1. Save this ZIP into the project root and extract with:
   tar -xf FULL72_Serial_Patch.zip
2. Check original source matches the uploaded version:
   .\.venv\Scripts\python.exe -B install_full72_serial_patch.py --check
3. Apply after check reports CHECK_PASS:
   .\.venv\Scripts\python.exe -B install_full72_serial_patch.py --apply
4. Check PC-side syntax, signatures and real P2 parsing without opening USB:
   .\.venv\Scripts\python.exe -B full72_serial_offline_checks.py
5. With RX (currently COM3) and TX OFF, no Serial Monitor/dashboard open:
   Start_Portable_LoRa.bat --rx COM3 --seconds 120 --scenario usb-status-only --serial-approved

If the same flood recurs, share the new 'First bytes hex' error. It means
serial transport remains invalid; do not ARM/SET/reflash. No automatic retry.

ROLLBACK: close dashboard first; if needed, use the exact BACKUP path printed
by --apply, and copy it back to Application/Final/portable_live.py.
