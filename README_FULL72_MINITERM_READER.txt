FULL72 miniterm-style RX reader — host-only experimental patch

WHY:
The actual CP210x RX read clean FULL72 STATUS through pySerial miniterm, even
with DTR/RTS inactive. A separate dashboard run flooded ASCII bytes and hit
the existing 64 KiB safety guard. This patch changes only the read-request
size strategy to match miniterm's in_waiting-or-one behavior, capped at 512.
There is NO claim that the physical fault is fixed until the next live read.

FILES CHANGED:
Only Application/Final/portable_live.py after an exact SHA check and UTC backup.
No hardware, firmware, flash, radio commands, qualification checks, learner,
datasets or existing backups are changed by applying this patch.

FROM PROJECT ROOT WITH ZIP COPIED THERE:
  tar -xf FULL72_Miniterm_Reader_Patch.zip
  .\.venv\Scripts\python.exe -B install_full72_miniterm_reader.py --check
  .\.venv\Scripts\python.exe -B install_full72_miniterm_reader.py --apply
  .\.venv\Scripts\python.exe -B test_full72_miniterm_reader.py

Then with only RX connected, TX OFF, miniterm and Serial Monitor CLOSED:
  Start_Portable_LoRa.bat --rx COM3 --seconds 120 --scenario usb-status-only --serial-approved

No retry on a failed read; preserve the reported first bytes and session evidence.
If already altered after prior patch, installer will STOP rather than overwrite.
This is NOT RF test authorization; keep original 72 and installed boards unchanged.
