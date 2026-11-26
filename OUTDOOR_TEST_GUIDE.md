# Outdoor experiment guide — not yet executed

Do not begin until indoor switch/accounting/recovery qualification passes and a separate outdoor RF approval is granted. Confirm campus/land access and the India433MHz conditions. Pick practical safe locations; no tested range is claimed.

Remote TX uses a suitable battery supply and its attached433MHz antenna. RX stays on the laptop USB with its antenna. Record battery/regulator details and check supply capacity/voltage; no ESP32/radio battery-current measurements exist yet. Use another person for remote placement when practical. The design requires no permanent TX USB or GPS. Distance must be supplied with measurement/estimate method; missing distance remains UNKNOWN.

Begin at a qualified rendezvous within the currently approved RF session. Use the same firmware/pair key/build, frequency and two qualified candidates. Allow sufficiently long bounded trial windows for duty pacing. Close after the exact approved duration; never reconnect or extend silently.

At each documented location/obstacle condition, record the fields from the indoor guide. Capture raw receiver serial, source hashes, invalid-window counts and checkpoint IDs. Compare matched fixed-versus-adaptive later sessions; do not compare different distances as if they isolate algorithm effects. Sampling a distant successful packet does not establish a reliable range.

On outage, the firmware independently returns to passive rendezvous after trial/session expiry. On reboot, a new TX boot invalidates the active interval and adaptation stops. Restore proximity/power physically under approval, confirm identity and start a new authorized RF session. Recovery never assumes a final command crossed a broken link. Do not sweep random configurations or increase power automatically.

Stop for supply instability, missing antenna, stale identity, unqualified registers, invalid coverage, excessive queue pressure or interference complaints. Preserve evidence; no invalid window may become a learning reward. No outdoor final-firmware tests or battery endurance results have been obtained.
