# Phase 1 implementation contract

Version 0.1.0. Phase 1 only; STOP FOR REVIEW before Phase 2.

## Settings and dependencies

`Configuration/settings.json` is consumed by a frozen `Settings` model. JSON uses the standard library, so a YAML dependency is unnecessary at this stage. Schema 1 rejects duplicate and unknown keys, booleans used as numeric values, nonfinite values, unsupported ranges, URL serial ports, finalized action-space labels and non-MOCK modes. Runtime storage is restricted to `Data/Sessions`; the root is the new project directory. `target_pdr=0.9` is recorded configuration only, not a running controller objective.

The environment is Python 3.13.5, pip 25.1.1, pySerial 3.5. Runtime dependency `requirements.txt` is pinned with the published wheel SHA-256, and the wheel plus acquisition metadata live under `Tools/Dependencies`. The environment excludes system site packages. `Setup_Environment.ps1` installs offline and does not upgrade global Python, Arduino or the installed LoRa library. Python 3.13+ is required by this foundation. Actual interpreter/prefix/package versions and the effective settings hash are stored with every session.

## Strict parser

`PacketParser.parse(bytes_or_text)` returns `DataPacket`, `ConfigEvent`, `DiagnosticEvent` or `BootEvent`, or raises `PacketParseError`. It accepts complete lines supplied by the framer; it does not accumulate fragments itself. The actual DATA and CONFIG grammars are specified in Firmware_Protocol.md. Machine values cannot contain numeric suffixes, whitespace, NaN/inf, Unicode numeric substitutes or invalid tuples. Unknown human diagnostics remain labeled diagnostic text.

Signal validation uses the installed library's register representation: RSSI −164..91 dBm at the low-frequency offset and SNR −32..31.75 dB. These broad bounds reject impossible register conversions without removing weak links based on historical percentiles. All 872 received rows in the historical CSV parse successfully under the new validation. No-fix coordinates must be NA/NA. Valid fix with zero satellites is retained because those GPS fields are asynchronous; it still cannot establish distance quality.

Legacy reported configuration index and tuple are retained separately. A mismatch is recorded; CONFIG_SYNCED always has `peer_verified=False`. The RX startup banner identifies an RX boot observation, not a TX boot identifier.

## Transports

`SerialTransport` exposes `open()`, `read_event()` and `close()`, with context-manager cleanup. There is no write/command method. `RealSerialTransport(port, settings, enable_device_io=False, serial_factory=None)` refuses opening unless explicitly enabled. It creates pySerial with `port=None`, sets DTR/RTS low, then opens; opening may still reboot hardware because OS/driver behavior is outside that setting's guarantee. URL transports are rejected. Reads are bounded by timeout/chunk/frame length; partial lines survive timeouts, one overlong line is rejected and discarded through newline, and stale fragments are removed on reconnect. Disconnects carry partial-frame evidence. Opening/reconnecting is explicit and has no retry loop.

`MockSerialTransport` consumes `TransportEvent(kind, at, raw, detail, node)` records in nondecreasing virtual time. Supported scenarios include valid/malformed lines, silent attempts, sequence gaps, duplicates, unannounced packet-ID reset, disconnect/reconnect, explicit simulated TX/RX reboot and configuration status. `mock_loss` is separate simulator truth; no physical packet is fabricated. No sleeping, serial port or RF activity is used. See Communication/scenarios.py and the unit tests for compact examples.

## Session, boot and run identities

Each session and run receives a UUID identifier and UTC time. Observation time is monotonic (virtual seconds for mocks). Boot metadata describes the source of each host observation epoch, its node and whether a simulator explicitly confirmed a boot. Legacy sequence decreases are never certified physical boot IDs. A new epoch invalidates the prior attempt anchor and records why. History remains scoped to a session/run/epoch rather than packet ID alone.

`RunTracker.start(at, config)` creates a run even without receptions. A fresh matching SF7/BW125 anchor computes `expected_first = last_live_id + floor((start - anchor_time)/interval) + 1`. The default nominal interval is 2 s, maximum anchor age 10 s. Both assumptions are recorded. Pre-start packets between the anchor and expected-first ID are ignored. A lower ID before the first accepted reception is retained as a possible TX reset, including previously seen IDs; it may also be old/reordered data, so the epoch is explicitly uncertain.

The cache remembers 4,096 recent IDs in the current epoch. Known nonadjacent duplicates are excluded; unseen decreases are retained with reset/reorder/wrap uncertainty. Duplicates older than that cache, and some resets reusing recently seen IDs after recording begins, remain ambiguous without boot identifiers. Gaps larger than 4,096 attempts are not expanded. No gap is inferred across disconnection, rejected lines, control transition or an observed configuration change.

`stop(at, boundary=None)` always creates a summary. `AttemptBoundary(epoch_id, config_id, last_attempted_id, 'MOCK_GROUND_TRUTH')` is accepted only in a simulated session with matching epoch/configuration and continuous current observation. It finalizes missed IDs after the last reception, including a fully silent anchored run. Boundaries before the latest reception, after a different boot/configuration, or exceeding the gap limit are rejected. A live session cannot borrow simulator truth. Without a trusted boundary, trailing loss is UNKNOWN_CENSORED. Clock extrapolation is not sufficient proof at high SF, during handshake pauses or after reboot. A future verified TX ledger requires protocol/firmware work and is not implemented here.

## Storage and failure handling

`Data/Sessions/session_<uuid>/` contains `session.json`, `events.jsonl`, `logs.jsonl`, one `run_<uuid>.json` per run, and `completion.json`. New directories/files use exclusive creation; an existing session is never resumed or overwritten. Symlink/junction escape and arbitrary filenames are rejected. JSON forbids nonfinite numeric values. Raw byte content is retained as hex plus an escaped preview, including malformed input. Events carry session/run/epoch, UTC/monotonic time and SIMULATED or LIVE_EXPLORATORY evidence.

Journal/log writes flush and fsync. Storage exceptions propagate and stop observation instead of silently continuing. Context-manager exit finalizes an open run where storage is still available and closes files; KeyboardInterrupt marks the session interrupted. Exclusive summaries may be incomplete after a disk/power failure. Crash-tail recovery/resume and transactional multi-file recovery remain Phase 2 proposals; no atomic recovery guarantee is claimed.

## Scope and retained limitations

The new architecture fixes acceptance of invalid signal values and the pre-first-reception reset drop demonstrated by Phase 0. It adds explicit trailing finalization when the attempt boundary is known and explicit censoring otherwise. The archived recorder retains all three known defects and its original expected-failure tests. No actual hardware boot IDs, complete real trailing counts, physical serial behavior, automatic RF recovery or LDRO register behavior has been verified.

All 72 legacy tuples remain catalogued; the 18-core + six-contrast proposal is provisional pending experimental/Pareto evidence. The historical 1,752 rows remain exploratory. Seven tiny runs/20 rows remain in Raw and their provenance copies remain in Quarantine. No clean training table, window pipeline, RL experience generator, radio command, learner, firmware change or dashboard is part of Phase 1.

Implementation references: [Python venv documentation](https://docs.python.org/3.13/library/venv.html), [pySerial API](https://pyserial.readthedocs.io/en/latest/pyserial_api.html), and [pySerial 3.5 release metadata](https://pypi.org/pypi/pyserial/3.5/json). The project decisions above are implemented locally; these references establish dependency APIs and environment behavior, not hardware validation.
