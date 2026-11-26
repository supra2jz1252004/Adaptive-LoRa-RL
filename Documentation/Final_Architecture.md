# Final architecture

```mermaid
flowchart LR
 TX[Remote battery TX · paired firmware] <-->|Bounded authenticated RF / lease| RX[USB RX · paired firmware]
 RX -->|F1 telemetry + registers| T[One-open receiver transport]
 T --> P[Strict parser / raw journal]
 P --> G[Boot + window + coverage gate]
 G -->|Only valid applied outcomes| DB[(SQLite experiences / updates)]
 DB --> L[Constrained contextual cost learner]
 L --> S[Qualification + approval + arming]
 S -->|Bounded proposed trial| T
 P --> UI[Existing SHADOW + final panels]
 L --> UI
 S --> UI
 DB --> C[Immutable checkpoint / replay]
```

Application/Final adds protocol.py, evidence.py, learning.py, store.py, safety.py, coordination.py, controller.py, transport.py, bench.py, offline.py, manage.py and dashboard.py/static. Old Shadow, Accounting, parsers, Q/DCTS and prior tests remain intact. New code reuses the canonical catalog, PHY airtime model, state-bin definitions, atomic checkpoint helper and old dashboard/replay server.

Firmware/Final_Demo contains separate TX/RX sketches and Shared library with actual portable state machine. Wire format is fixed little-endian108bytes: magic/version/length/type; session/node/boot/peer-boot/transaction/attempt; sequence/config/count; started/completed/received masks/lease/flags/build tag; CRC32 and truncated128-bit HMAC-SHA256. Pair key is local deployment material in Configuration/Final_Private and generated header; never put it in a public submission without rotating/rebuilding both nodes.

RF session <=1800s; physical trial <=180s. Current data profile10packets, interval10s, duty limiter<=8% on every control/data send. Radio mode/readback, NVS boot/session monotonicity, bounded USB/outbox rings and watchdog fail closed. LoRa initialization itself is passive, not proof of a healthy RF link.

USB F1 carries serial sequence, RX node/boot/uptime/config/flags/signal/build,9 registers, signed RF frame and lineCRC. B1/S1/E1 are bounded diagnostic/control-state lines; they never independently establish PDR. Qualification comes from a reviewed evidence manifest, not a dashboard setting. The bench runner has separate experimental authority and cannot train or mint a qualification.
