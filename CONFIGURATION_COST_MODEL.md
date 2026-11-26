# Configuration cost model

Objective: minimize supported communication cost subject to the configured reliability target and operational qualification. Current cost is THEORETICAL_AIRTIME_PER_DELIVERY_PROXY_MS, not measured energy.

| Candidate | PHY / power setting | 108-byte theoretical airtime |
|---|---|---:|
| #1 | SF7 /125kHz /CR4/5 /10dBm |184.576ms|
| #25 / rendezvous | SF9 /125kHz /CR4/5 /10dBm |594.944ms|

Both use explicit header, CRC,8-symbol preamble; LDRO must read back OFF for these candidates. Formula implementation reuses Application/PHY/airtime.py. Fixed108 bytes include protocol/authentication metadata: this demo measures delivered application frames, not arbitrary user-data throughput.

Window cost per delivery = (10×DATA airtime + modeled control airtime) / received frames. Default control charge =6 rendezvous frames plus7 trial frames, conservatively including SESSION_START/STATUS once per window. This includes the successful fixed handshake, LINK exchange and window start/ready/summary/ack; it is a deterministic theoretical charge, not a measured control ledger. Lost/failed trials have separate audit costs and no finite outcome estimate. Zero deliveries produce no finite cost per success. Unknown evidence displays UNKNOWN rather than a large placeholder.

Selection divides per-attempt airtime/overhead by the reliability lower bound, so uncertain delivery is costly. A further switching penalty amortizes four rendezvous-frame airtimes over30 anticipated packets; dwell/hysteresis prevent tiny proposed savings from causing oscillation. This extra conservative charge is a selection penalty, not an additional measured RF bill. Mandatory trial reversion also prevents claiming continuous steady-state energy optimization.

Receiver guarded listening duration is logged, but no RX-current calibration is available and it is not priced in joules. Inter-packet timing, completion and transitions determine real latency; it has not been measured. dBm radio setting is neither ERP nor ESP32 electrical draw. Battery consumption, actual joules and energy-optimality remain unmeasured. Report failed/unknown trial counts alongside conditional costs to expose selection bias.
