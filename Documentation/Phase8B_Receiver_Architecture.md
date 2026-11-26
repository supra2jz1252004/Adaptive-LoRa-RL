# Phase 8B receiver architecture — Stage A

Software 0.8b.0, event/configuration schema 8B.0. **Software-only receiver integration. Stage B awaits new explicit hardware approval.** Existing Phase8A source, assets, policies, tests and immutable publication remain byte-for-byte unchanged.

```text
Explicit in-memory mock fixture (Stage A)
  -> ReceiverTransport.read / bounded byte framing
  -> strict Phase3 diagnostic parser
  -> ReceiverEventAdapter (8B.0 nullable observation contract)
  -> LiveShadowSession (past-only receiver extension)
  -> unchanged Phase8A frozen-policy adapter, unsupported-context branch
  -> existing localhost dashboard + additive receiver panel
  -> immutable consumed-evidence export

ReadOnlySerialTransport (implemented, fake-tested, disabled)
  -> separate Stage B human approval + exact COM + one-use runtime grant
  -> no UI/CLI path in this Stage A release
```

| Added component | Responsibility |
|---|---|
| receiver_safety.py | Strict Stage A settings, exact-port validation, ephemeral expiring one-use receiver grant with explicit reset-risk acknowledgment |
| receiver_transport.py | Interface, deterministic MockSerialTransport, read-only future pySerial boundary; no initialization on import/construction, no enumeration, writes or reconnect |
| receiver_parser.py | Incremental bounded framing, strict diagnostic syntax, nullable records, raw parse failures |
| receiver_events.py | Exact Phase8A field names with explicitly versioned RX-only semantics; reparse/revalidate wire evidence |
| receiver_session.py | Chronology, receiver boot/host connection boundaries, deduplication, RX metrics, unknown denominator, frozen policy support, log and controlled stop |
| receiver_fixtures.py | Deterministic normal/partial/invalid/gap/disconnect/reboot scenario; every byte is synthetic |
| receiver_dashboard.py / static/receiver.* | Compose original Playback and original HTTP handler/security; add third mode and receiver panel; mock control only |
| receiver_export.py | Exclusive immutable raw/normalized/log/summary/provenance artifacts under new Phase8B export paths |
| receiver_integrity.py / receiver_publication.py | Bind tests/source/config/models/environment, protect baseline and produce reproducible Stage A publication |

**Contract compatibility:** 8B.0 deliberately retains exactly the Phase8A observation field names. It does not claim that the old 8A.0 validator can accept receiver observations. The old engine would interpret successful packet rows as represented attempts; admitting an RX-only stream there would manufacture a denominator. The receiver extension therefore owns RX aggregation while composing the same dashboard view and unchanged policy adapter. `is_attempt=false`, `received=true` only for supported RX, `window_admissible=false`, `closed_window=null`, `censored=true`, and `denominator_status=UNKNOWN_TX_DENOMINATOR`. Boot/packet/payload/configuration/timestamps stay nullable where unsupported. Firmware microseconds and host/fixture time are distinct.

Fixed #27 uses the existing FixedController reference. The original adapter receives no supported window and returns its existing insufficient-evidence decisions for rule/Q/DCTS; the bridge replaces the output source labels with the actual receiver/mock labels. Passing the historical-mode fail-closed branch is a structural reuse only: no historical records enter receiver context. No PDR/burst state, Q choice or bandit posterior estimate is invented. All recommendations remain unapplied; source input cannot observe them. Q values/visits and DCTS posterior/effective counts are checked before and after processing. No model training, update, decay or sampling occurs in this application.

The mode selector defaults to LIVE_RECEIVER disconnected/waiting, and switching back to it stays disconnected. Only **Run mock serial fixture** (or the explicitly named mock launcher) starts the in-memory transport. No COM textbox, hardware enable checkbox, serial-connect/config/flash command or debug backdoor exists. Generic Start/Next window are disabled for RX-only mode; pause/resume/speed/step/reset/export work on mocks. The unchanged MOCK_SYNTHETIC and HISTORICAL_REPLAY paths retain their full original engine and controls.

Stage A has two gates: the saved settings loader requires `hardware_enabled=false`, and the public live-session method refuses actual transport startup. The separate transport itself checks runtime hardware_enabled is literally true plus an exact-port, fresh, unconsumed authorization before lazily importing/constructing pySerial. The grant is never persisted or exposed to JSON/HTTP. It is an accident-prevention capability, not authentication against arbitrary malicious Python code. Stage B must separately review the runtime session wiring and genuine export/UI labels after human approval; this release exposes no live launcher.

The future transport constructs a closed handle, presets DTR/RTS false, then opens only the selected port at115200/8N1 with .25s read timeout. Opening/closing may still pulse handshake lines through Windows/USB hardware and reset the board. **No zero-side-effect claim is made.** A grant is consumed even if opening fails. Reads stop at the next polling call after the30s bound (one outstanding read may finish up to .25s later); caller must keep polling or close in `finally`. No watchdog/background or automatic reopen exists. Failures/interrupts close the handle; writes always raise. Actual OS behavior remains unverified until approved Stage B.

The original standard-library server binds only127.0.0.1 with Host/Origin checks, strict small JSON control requests and whitelisted local assets. No external resources/dependencies. Mock elapsed timestamps advance by fixture records, one record/s at1× (22 records containing96 logical seconds), independently of browser time. RX intervals use receiver timestamps rather than UI playback speed. One server shares playback across tabs. Export before reset/source change to preserve the consumed trace. Record limits bound memory; browser shows the latest80 log entries while export retains all consumed evidence.

No original recorder, firmware, installed Arduino library, raw/quarantine data, earlier test or model/publication is rewritten. All72 catalog configurations remain;18+6 and learned24 action designs remain provisional. Production LDRO correction, reliable TX denominators, wrong-PHY recovery, measured energy/switching and independent field evaluation remain later work.
