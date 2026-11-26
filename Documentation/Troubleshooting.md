# Troubleshooting

Phase 0 added no live application. The instructions below distinguish existing hardware behavior from later planned controls.

**COM connection:** COM3 is only the recorder's hardcoded value. Open Device Manager → Ports, unplug/replug RX to identify it, then close Arduino Serial Monitor and every other port owner. Confirm which Python interpreter runs the working recorder and whether it has pyserial. Do not launch the backed-up recorder from its stable archive: it writes `indoor_dataset.csv` beside itself. Phase 1 should provide a working copy and configured new session output before use. A CSV open in Excel can deny append access. Disk errors can also lose evidence; stop the run and keep the exception/raw serial trace.

**No DATA:** first confirm antenna and 3.3 V Ra-02 supply with power off before rewiring. Ensure both boards run matching firmware/frequency/sync/CRC/tuple. RX STATUS is local only. If a nondefault link is stranded, stop recording, bring nodes near, close serial, restart both boards to default #1, reopen and wait for fresh DATA. If no DATA arrives after both restart, inspect each boot log and wiring; do not keep issuing NEXT. Restarting only one node can create a mismatch.

**Leading-loss anchor:** the existing START requires a matching DATA anchor. A very old anchor may be wrong after a hidden reboot, serial backlog, blocked send or long-PHY cadence. A reset before first run reception can be ignored as a pre-start ID. Stop the run, re-establish a fresh anchor, mark the interrupted run for review. Do not relabel its losses as observed attempts.

**GPS:** GPS TX connects to ESP32 GPIO16, GPS RX to GPIO17, UART2/9600/8N1. Verify breakout supply compatibility before applying 5 V. Place the GPS antenna outdoors with sky view and wait for fresh valid location; indoor no-fix is unsurprising but not proof of faulty wiring. GPS does not prevent LoRa transmission. One current CSV row has fix=1 and satellites=0; inspect raw NMEA/fix ages before using it for distance. Long blocking radio/control sends can starve GPS reads. Future diagnostics should show characters processed, checksum failures, fix age and HDOP.

**Configuration status mismatch:** matrix ID is currently advanced on queue; custom tuple can retain an old index. Trust a captured matching post-switch DATA tuple more than a queue/status label, but still require future probe verification. If DONE is missing, the receiver still switches and can strand the link. No safe autonomous recovery exists yet.

**Model restore later:** preserve corrupt files, load a validated compatible checkpoint, and continue only in FIXED/SHADOW until policy metadata match state/action/reward versions. Reset creates a new lineage; it must never delete raw experiments.
