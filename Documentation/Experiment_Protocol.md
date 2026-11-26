# Proposed experiment protocol

Phase 0 does not require new RF measurements. This document predefines later procedures for review; no listed experiment has been run by this audit.

## Stage gates

1. Passive reception: TX and RX nearby, fixed placement/orientation, no automatic commands. Capture receiver boot/status/DATA plus run start/stop metadata and transmitter attempt telemetry when available. Check parser and cadence across payload lengths.
2. Manual known-good switch: keep the same arrangement and log requested/actual tuple, transaction IDs, both node epochs and times. Verify new DATA and reverse control reachability.
3. Repeated A→B→A: at least 20 cycles as an initial engineering check, including small and large payloads. Failure requires diagnosis; 20 successes alone do not establish general recovery guarantees.
4. Fault injection: separately lose READY, all COMMITs, DONE/VERIFY, reboot either node, unplug USB, kill the PC process, and force a candidate DATA blackout. Keep a recoverable physical RF path for the recovery test. Record recovery time, attempts, journal states and actual restored tuple. Do not improvise a jammer or disconnect antennas while transmitting.
5. SHADOW: walk a known indoor route with recommendations displayed/logged and no RF control.
6. Controlled LEARN near RX after stages 1–5 pass; small exploration budget and tested actions only.
7. Indoor repeatable route evaluation.
8. Outdoor repeatable route evaluation.

## Indoor

Keep RX fixed and record floor, room, antenna height/orientation, supply and nearby obstacles. Mark TX stops, carry position and movement speed. A place label such as `Floor` is insufficient; use consistent site IDs such as `F10_stair_landing`. Keep stationary segments and walking routes separately identifiable. A floor change within a run is acceptable for a walking route, but not a single stationary location summary; segment it explicitly.

Pilot: test the 18 core tuples at a small strong/medium/weak set of marked locations before expanding to six BW/CR additions. Use actual scheduled attempts with reliable start/end counters and pause records. A provisional stationary collection block is 100 scheduled DATA attempts per tuple/location, after synchronization/probes, with at least three repeats on distinct sessions. At SF7 this is approximately 200 seconds plus overhead; high-SF duration follows its actual schedule. Reorder configurations across repeats to reduce confounding by time. Revisit weak points without excluding failures. Determine final sample size after assessing correlation and uncertainty in the pilot.

For formal fixed/rule/adaptive comparison use identical repeatable walking routes and payload/scheduling rules. Freeze evaluation policies, seeds, model hashes and action sets. Balance controller order across days; split training, tuning and held-out evaluation by whole route/session/day. Do not tune on held-out routes. Record weather/occupancy/interference observations as context, not invented explanatory causes.

## Outdoor and GPS

Define Route A (open/near-LoS) and Route B (obstructed/NLoS) before walking. RX stays at a recorded fixed latitude/longitude and antenna arrangement; do not use the lone indoor GPS fix as the receiver coordinate. Allow GPS to acquire a fresh fix outdoors. Record fix age, satellites and ideally HDOP; the current wire format lacks age/HDOP, so this requires a documented later extension.

Haversine surface distance with radians:

```text
a = sin²((lat_tx-lat_rx)/2) + cos(lat_rx)*cos(lat_tx)*sin²((lon_tx-lon_rx)/2)
distance_m = 2 * 6371000 * asin(sqrt(clamp(a,0,1)))
```

Use missing distance when either position is invalid; do not substitute zero or propagate an old GPS fix without a stale flag. Haversine is ground distance, not indoor floor separation or RF path length.

Proposed route stopping rule: stop moving farther after three consecutive complete 20-attempt windows each have PDR<10% (0 or 1 successful reception per window), or at the marked route endpoint or a physical safety limit, whichever comes first. When DATA disappears, count scheduled attempts from firmware telemetry/verified timing rather than waiting forever for another decoded packet. If denominator is unknown, report censored outage and stop the route without claiming a numeric PDR. Freeze this rule before collection. Log control pauses separately and return along the same route to document recovery.

## Outcomes to report

Report received/scheduled DATA, inferred attempts with method, unknown/censored periods, target-violation fraction and duration, burst length, time since last success, wall-clock delivery rate, DATA airtime, control airtime/downtime, estimated energy, switch count/failures, recovery count/latency and time to first feasible policy. Give both aggregate counts and per-session distributions. Do not call control pauses normal packet loss, but include their service/energy impact so a switching policy cannot hide downtime.

Use paired per-route differences with bootstrap intervals over independent route/session units, plus descriptive Wilson intervals with their independence limitation. Report confidence and number of independent repeats. One demo or one day cannot establish generalization. No such final metrics have been obtained yet.
