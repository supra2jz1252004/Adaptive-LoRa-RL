"""Read-only bridge from the preserved WirelessConfig serial logs to the existing learner.

This is an exploratory legacy-observation path. It never opens serial ports or sends
commands. Its evidence domain is deliberately separate from qualified final firmware.
"""
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
import hashlib
import json
import re
import time
import uuid
import math

from Application.Configuration_Control.catalog import RadioConfig
from Application.Shadow.receiver_parser import ReceiverTelemetryParser, TelemetryError
from . import CANDIDATES, LEGACY, LEGACY_SAMPLE, MODEL_VERSION
from .learning import Learner, Parameters, context, cost
from .store import ExperienceStore, digest, encoded


class LegacyProtocolError(ValueError):
    pass


@dataclass(frozen=True)
class TxAttempt:
    packet_id: int
    config_id: int
    timestamp: float
    raw_lines: tuple


class LegacyTxParser:
    """Parse only the packet markers emitted by the archived TX sketch."""
    _start = re.compile(r"Sending Packet: ([0-9]+)\Z")
    _sf = re.compile(r"SF: ([0-9]+)\Z")
    _bw = re.compile(r"Bandwidth: ([0-9]+) kHz\Z")
    _cr = re.compile(r"Coding Rate: 4/([0-9]+)\Z")
    _power = re.compile(r"TX Power: ([0-9]+) dBm\Z")
    _recognized = (b"Sending Packet:", b"SF:", b"Bandwidth:", b"Coding Rate:", b"TX Power:", b"Packet sent successfully.")

    def __init__(self):
        self.pending = None
        self.attempts = []
        self.last_id = None
        self.line_count = 0
        self.nonpacket_lines = 0
        self.startup_fragments = 0
        self.startup_unattributed_completions = 0
        self.startup_unattributed_fields = 0
        self.startup_other_lines = 0

    @staticmethod
    def _line(raw):
        if type(raw) is not bytes:
            raise LegacyProtocolError("TX serial record must be bytes")
        if len(raw) > 2048:
            raise LegacyProtocolError(f"TX framed line exceeds 2048 bytes ({len(raw)} received)")
        line = raw.rstrip(b"\r\n")
        # Console decoration is not a packet field. The saved failure contained
        # 1349 hyphens + CRLF; keep the framing bound without weakening records.
        if not line.strip(b" \t") or re.fullmatch(rb"(?:-+|=+)", line):
            return ""
        if len(raw) > 512:
            raise LegacyProtocolError(f"TX packet/debug record exceeds 512 bytes ({len(raw)} received)")
        try:
            text = line.decode("ascii", "strict")
        except UnicodeDecodeError as error:
            raise LegacyProtocolError("TX serial line is not ASCII") from error
        if any(ord(ch) < 32 or ord(ch) > 126 for ch in text):
            raise LegacyProtocolError("TX serial line contains controls")
        return text

    def feed(self, raw, timestamp):
        if type(raw) is bytes and not raw:
            return None
        first_line = self.line_count == 0
        self.line_count += 1
        try:
            text = self._line(raw)
        except LegacyProtocolError:
            # Opening USB serial can expose a prefix fragment before the first LF.
            # Censor only that first bounded fragment, never a declared TX record
            # or any malformed line once framing has reached its first boundary.
            if (first_line and type(raw) is bytes and 0 < len(raw) <= 512
                    and not any(marker in raw for marker in self._recognized)
                    and any(byte > 126 or byte < 32 and byte not in (9, 10, 13) for byte in raw)):
                self.startup_fragments += 1
                return None
            raise
        if not text:
            self.nonpacket_lines += 1
            return None
        if any(marker in raw and not raw.startswith(marker) for marker in self._recognized):
            raise LegacyProtocolError("TX record marker is not at the line boundary")
        if "Transmitter Starting" in text and (self.attempts or self.pending):
            raise LegacyProtocolError("TX reboot/banner inside an observation session")
        if text.startswith("Sending Packet:"):
            match = self._start.fullmatch(text)
            if not match or self.pending is not None:
                raise LegacyProtocolError("Malformed or overlapping TX packet marker")
            packet_id = int(match.group(1))
            if packet_id > 2**32-1:
                raise LegacyProtocolError("TX packet ID outside uint32")
            if self.last_id is not None and packet_id != (self.last_id + 1) & 0xffffffff:
                raise LegacyProtocolError("TX packet ID gap, duplicate, or reset")
            self.pending = {"packet_id": packet_id, "timestamp": float(timestamp), "raw": [raw], "fields": {}}
            return None
        if text == "Packet sent successfully.":
            if self.pending is None:
                if self.last_id is None:
                    self.startup_unattributed_completions += 1
                    return None  # Port opened during an already-started packet.
                raise LegacyProtocolError("TX completion without a packet marker")
            pending = self.pending
            pending["raw"].append(raw)
            values = pending["fields"]
            if set(values) != {"sf", "bw", "cr", "power"}:
                self.pending = None
                raise LegacyProtocolError("TX completion lacks a complete PHY tuple")
            try:
                config_id = RadioConfig(values["sf"], values["bw"], values["cr"], values["power"]).config_id
            except ValueError as error:
                self.pending = None
                raise LegacyProtocolError("TX PHY tuple is outside the 72-entry catalog") from error
            attempt = TxAttempt(pending["packet_id"], config_id, pending["timestamp"], tuple(pending["raw"]))
            self.attempts.append(attempt)
            self.last_id = attempt.packet_id
            self.pending = None
            return attempt
        if raw.startswith(self._recognized[-1]):
            raise LegacyProtocolError("Malformed TX completion marker")
        if any(raw.startswith(prefix) for prefix in self._recognized[:-1]):
            if self.pending is None:
                if self.last_id is None:
                    self.startup_unattributed_fields += 1
                    return None  # Align at the first complete Sending Packet marker.
                raise LegacyProtocolError("TX PHY field without a packet marker")
            parsers = ((b"SF:", "sf", self._sf), (b"Bandwidth:", "bw", self._bw),
                       (b"Coding Rate:", "cr", self._cr), (b"TX Power:", "power", self._power))
            for prefix, name, parser in parsers:
                if raw.startswith(prefix):
                    match = parser.fullmatch(text)
                    if not match or name in self.pending["fields"]:
                        raise LegacyProtocolError("Malformed or duplicate TX PHY field")
                    self.pending["fields"][name] = int(match.group(1))
                    self.pending["raw"].append(raw)
                    return None
            raise LegacyProtocolError("Malformed TX packet marker")
        if self.pending is None and self.last_id is None:
            self.startup_other_lines += 1
        return None


class LegacySketchBridge:
    """Persistent online learner for paired legacy observations; never controls radios."""
    def __init__(self, store_path, parameters=None, wall=time.time, domain=LEGACY):
        if domain not in (LEGACY, LEGACY_SAMPLE):
            raise ValueError("Legacy live or explicitly labelled offline sample domain required")
        self.domain = domain
        self.store = ExperienceStore(store_path, domain)
        self.learner = Learner(self.store, parameters or Parameters())
        self.wall = wall
        self.previous = self.store.experiences()[-1] if self.store.experiences() else None
        self.observed_configs = {row["applied_config"] for row in self.learner.records}
        self.dwell_windows = 0

    def start_session(self, journal_root, scenario="UNLABELLED", session_id=None):
        self.previous = None  # A new session has no observed preceding window.
        self.dwell_windows = 0
        return LegacySketchSession(self, journal_root, scenario, session_id)

    def recommendation(self, current_config, scenario="UNLABELLED", dwell=None):
        dwell = self.dwell_windows if dwell is None else dwell
        if current_config not in CANDIDATES:
            return dict(domain=self.domain, model_version=MODEL_VERSION, selected=None,
                        reason="CURRENT_CONFIG_OUTSIDE_EXISTING_LEARNER_CANDIDATES",
                        switch_eligible=False, applied=False, candidates=[])
        ctx = context(self.previous, scenario)
        observed = tuple(sorted(self.observed_configs & set(CANDIDATES)))
        fallback = current_config if current_config in observed else None
        # The archived handshake sends one CFG, two READY, three COMMIT and three DONE
        # frames. Charge a conservative theoretical control airtime proxy; this is not RF timing data.
        control_messages = (["CFG,4294967295,12,250,7,17"] + ["READY,4294967295"] * 2
                            + ["COMMIT,4294967295"] * 3 + ["DONE,4294967295"] * 3)
        switch_airtime = sum(cost(25, payload_bytes=len(message))["packet_airtime_ms"]
                             for message in control_messages)
        result = self.learner.choose(ctx, self.wall(), current_config, observed, fallback, dwell,
                                     switch_airtime_ms=switch_airtime, exploration=False)
        rows = []
        for source in result["candidates"]:
            row = dict(source)
            row["legacy_observed_for_learning"] = row.pop("qualified")
            row["qualified_for_physical_switching"] = False
            row["domain"] = self.domain
            rows.append(row)
        return dict(domain=self.domain, model_version=MODEL_VERSION, context=ctx,
                    selected=result["selected"], reason=result["reason"], candidates=rows,
                    switch_eligible=False, applied=False,
                    note="Recommendation from legacy sketch observations only; no control or deployment qualification.")

    def close(self):
        self.store.close()


class LegacySketchSession:
    """Join TX completion markers to RX DATA; seal only drained, complete ten-attempt windows."""
    def __init__(self, bridge, journal_root, scenario, session_id=None, wall=None):
        if not isinstance(scenario, str) or not 1 <= len(scenario) <= 80:
            raise ValueError("Scenario label must contain 1..80 characters")
        self.bridge = bridge
        self.domain = bridge.domain
        self.wall = wall or bridge.wall
        self.session_id = session_id or uuid.uuid4().hex
        if not isinstance(self.session_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", self.session_id):
            raise ValueError("Explicit bounded session identity required")
        self.scenario = scenario
        root = Path(journal_root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        self.folder = root / ("legacy-" + self.session_id)
        self.folder.mkdir(exist_ok=False)
        self.journal = (self.folder / "raw.jsonl").open("x", encoding="utf-8")
        self.metadata_path = self.folder / "metadata.json"
        metadata = dict(schema="legacy-wirelessconfig-observation-1", domain=self.domain,
                        session_id=self.session_id, scenario=scenario, started_utc=self.wall(),
                        tx_firmware_source="Firmware/Known_Working_20261016/TX/Transmitter_WirelessConfig/Transmitter_WirelessConfig.ino",
                        rx_firmware_source="Firmware/Known_Working_20261016/RX/Receiver_WirelessConfig/Receiver_WirelessConfig.ino",
                        hardware_qualification=False, command_writes=False, rf_control=False)
        with self.metadata_path.open("x", encoding="utf-8") as output:
            output.write(encoded(metadata) + "\n")
        self.tx = LegacyTxParser()
        self.rx_parser = ReceiverTelemetryParser()
        self.rx = defaultdict(list)
        self.rx_config_events = []
        self.rx_records = []
        self.faults = []
        self.cursor = 0
        self.buffers = {"TX": bytearray(), "RX": bytearray()}
        self.last_timestamps = {"TX": None, "RX": None}
        self.closed = False
        self.line_observer = None

    def _record(self, side, raw, timestamp, record_kind="serial_line"):
        if self.closed:
            raise RuntimeError("Observation session is closed")
        if type(raw) is not bytes or not 1 <= len(raw) <= 2048:
            raise LegacyProtocolError("Serial record must be bounded nonempty bytes")
        if not math.isfinite(timestamp):
            raise LegacyProtocolError("Finite host timestamp required")
        if self.last_timestamps[side] is not None and timestamp < self.last_timestamps[side]:
            self.faults.append(side + ":host timestamp moved backwards")
        self.last_timestamps[side] = float(timestamp)
        row = dict(side=side, host_utc=float(timestamp), raw_hex=raw.hex(),
                   sha256=hashlib.sha256(raw).hexdigest(), record_kind=record_kind)
        self.journal.write(encoded(row) + "\n")
        self.journal.flush()

    def _framing_fault(self, side, raw, timestamp, reason):
        # Preserve every byte in bounded journal fragments; these are NOT lines
        # passed to the packet parser. No truncation or guessed re-synchronization.
        for offset in range(0, len(raw), 2048):
            self._record(side, raw[offset:offset + 2048], timestamp, "framing_fault_fragment")
        self.faults.append(f"{side}:{reason} ({len(raw)} bytes)")

    def feed_chunk(self, side, chunk, timestamp=None):
        """Consume a bounded read-only serial chunk; this method never opens or writes a port."""
        if side not in self.buffers or type(chunk) is not bytes or len(chunk) > 4096:
            raise LegacyProtocolError("Expected TX/RX and a serial chunk of at most 4096 bytes")
        timestamp = self.wall() if timestamp is None else timestamp
        buffer = self.buffers[side]
        buffer.extend(chunk)
        events = []
        while b"\n" in buffer:
            index = buffer.index(10) + 1
            line = bytes(buffer[:index])
            del buffer[:index]
            if len(line) > 2048:
                self._framing_fault(side, line, timestamp, "oversized serial line")
                continue
            event = self.feed_tx(line, timestamp) if side == "TX" else self.feed_rx(line, timestamp)
            if self.line_observer is not None:
                self.line_observer(side, line, float(timestamp))
            if event is not None:
                events.append(event)
        if len(buffer) > 2048:
            self._framing_fault(side, bytes(buffer), timestamp, "oversized unterminated serial data")
            buffer.clear()
        return events

    def feed_tx(self, raw, timestamp=None):
        if type(raw) is bytes and not raw:
            return None  # Empty reads contain no serial line or packet evidence.
        timestamp = self.wall() if timestamp is None else timestamp
        self._record("TX", raw, timestamp)
        if self.faults:
            return None  # Keep raw evidence after a fault, never accept more attempts.
        try:
            if raw.startswith((b"DATA,", b"CONFIG_STATUS,")) or b"Receiver Starting" in raw:
                raise LegacyProtocolError("Receiver telemetry on selected TX stream; check port roles")
            return self.tx.feed(raw, timestamp)
        except (LegacyProtocolError, ValueError) as error:
            self.faults.append("TX:" + str(error))
            return None

    @staticmethod
    def _parse_config_event(text):
        parts = text.split(",")
        if parts[0] in ("CONFIG_STATUS", "CONFIG_SYNCED", "CONFIG_APPLIED_UNCONFIRMED"):
            if len(parts) != 6 or not all(re.fullmatch(r"[0-9]+", p) for p in parts[1:]):
                raise LegacyProtocolError("Malformed receiver configuration status")
            stated_id, sf, bw, cr, power = map(int, parts[1:])
            config = RadioConfig(sf, bw, cr, power)
            if stated_id != config.config_id:
                raise LegacyProtocolError("Receiver status ID disagrees with its PHY tuple")
            state = parts[0]
            return dict(timestamp=None, config_id=config.config_id, state=state,
                        trusted_legacy_status=True)
        if parts[0] == "CONFIG_QUEUED":
            return dict(timestamp=None, config_id=None, state="CONFIG_QUEUED", trusted_legacy_status=False)
        if parts[0] in ("CONFIG_ERROR", "CONFIG_WARNING"):
            return dict(timestamp=None, config_id=None, state=parts[0], trusted_legacy_status=False)
        return None

    def feed_rx(self, raw, timestamp=None):
        timestamp = self.wall() if timestamp is None else timestamp
        self._record("RX", raw, timestamp)
        if self.faults:
            return None
        line = raw.rstrip(b"\r\n")
        try:
            text = line.decode("ascii", "strict")
            if text.startswith("Sending Packet:") or "Transmitter Starting" in text:
                raise LegacyProtocolError("Transmitter telemetry on selected RX stream; check port roles")
            if "Receiver Starting" in text and (self.rx_records or self.rx_config_events or self.tx.attempts):
                raise LegacyProtocolError("RX reboot/banner inside an observation session")
            if text.startswith("DATA,"):
                parsed = self.rx_parser.parse(line)
                reported = parsed["payload_reported_tx"]
                config_id = RadioConfig(reported["sf"], reported["bandwidth_khz"],
                                        reported["coding_rate_denominator"], reported["tx_power_dbm"]).config_id
                record = dict(packet_id=parsed["packet_id"], config_id=config_id,
                              rssi_dbm=parsed["rssi_dbm"], snr_db=parsed["snr_db"],
                              timestamp=float(timestamp), raw=line,
                              reported_payload_bytes=len(b"PKT," + b",".join(line.split(b",")[1:10])),
                              sha256=hashlib.sha256(line).hexdigest())
                if (self.rx_records and record['packet_id'] not in self.rx
                        and not self._after(record['packet_id'], self.rx_records[-1]['packet_id'])):
                    raise LegacyProtocolError("RX packet ID moved backwards; reset or stream discontinuity")
                self.rx[record["packet_id"]].append(record)
                self.rx_records.append(record)
                return record
            event = self._parse_config_event(text)
            if event is not None:
                event["timestamp"] = float(timestamp)
                if event["state"] in ("CONFIG_QUEUED", "CONFIG_ERROR", "CONFIG_WARNING", "CONFIG_APPLIED_UNCONFIRMED"):
                    event["config_id"] = None
                self.rx_config_events.append(event)
                return event
            if text.startswith(("DATA,", "CONFIG_STATUS,", "CONFIG_SYNCED,", "CONFIG_QUEUED,",
                               "CONFIG_APPLIED_UNCONFIRMED,", "CONFIG_ERROR,", "CONFIG_WARNING,")):
                raise LegacyProtocolError("Malformed receiver DATA/configuration event")
            return None
        except (TelemetryError, LegacyProtocolError, UnicodeDecodeError, ValueError) as error:
            self.faults.append("RX:" + str(error))
            return None

    @staticmethod
    def _after(candidate, reference):
        delta = (candidate - reference) & 0xffffffff
        return 0 < delta < 0x80000000

    def _rx_config_at(self, timestamp):
        state = None
        for event in self.rx_config_events:
            if event["timestamp"] <= timestamp:
                state = event["config_id"] if event["state"] in ("CONFIG_STATUS", "CONFIG_SYNCED") else None
        return state

    def discard_window(self, reason):
        """Advance only a full unusable interval; retain its denominator as withheld."""
        attempts = self.tx.attempts[self.cursor:self.cursor + 10]
        if len(attempts) != 10:
            raise ValueError("Cannot discard an incomplete window")
        self.cursor += 10
        self.bridge.previous = None
        self.bridge.dwell_windows = 0
        return dict(valid=False, domain=self.domain, reason=reason, attempts=10,
                    packet_ids=[a.packet_id for a in attempts], received=None,
                    censored=True, learning_update=False)

    def censor_unsealed(self, reason):
        """Retain transition attempts outside steady-state reliability/learning."""
        if self.tx.pending or any(self.buffers.values()):
            raise ValueError('Drain complete serial lines/attempt before a transition boundary')
        attempts = self.tx.attempts[self.cursor:]
        self.cursor = len(self.tx.attempts)
        self.bridge.previous = None
        self.bridge.dwell_windows = 0
        return dict(valid=False, domain=self.domain, reason=reason, attempts=len(attempts),
                    packet_ids=[a.packet_id for a in attempts], received=None,
                    censored=True, learning_update=False)

    def seal_window(self, timestamp=None):
        """Call after draining both serial buffers; RX watermark must pass the window end."""
        timestamp = self.wall() if timestamp is None else timestamp
        if self.faults:
            return dict(valid=False, reason="SESSION_PROTOCOL_FAULT", details=list(self.faults), learning_update=False)
        if any(self.buffers.values()):
            return dict(valid=False, reason="WAITING_FOR_COMPLETE_SERIAL_LINES", learning_update=False)
        attempts = self.tx.attempts[self.cursor:self.cursor + 10]
        if len(attempts) < 10:
            return dict(valid=False, reason="NEED_TEN_COMPLETED_TX_ATTEMPTS", learning_update=False)
        ids = [item.packet_id for item in attempts]
        end_id = ids[-1]
        if self.tx.pending is not None:
            return dict(valid=False, reason="TX_PACKET_STILL_IN_PROGRESS", learning_update=False)
        if any(ids[i] != ((ids[i-1] + 1) & 0xffffffff) for i in range(1, 10)):
            return dict(valid=False, reason="TX_SEQUENCE_GAP", learning_update=False)
        completed = {a.packet_id: a for a in self.tx.attempts}
        watermarks = [r for r in self.rx_records if self._after(r["packet_id"], end_id)
                      and r["packet_id"] in completed
                      and r["config_id"] == completed[r["packet_id"]].config_id]
        if not watermarks:
            return dict(valid=False, reason="WAITING_FOR_RX_WATERMARK_TO_CLOSE_WINDOW", learning_update=False)
        config_ids = {item.config_id for item in attempts}
        if len(config_ids) != 1:
            return dict(valid=False, reason="PHY_CHANGED_WITHIN_WINDOW", learning_update=False)
        config_id = next(iter(config_ids))
        if self._rx_config_at(attempts[0].timestamp) != config_id:
            return dict(valid=False, reason="RX_CONFIGURATION_NOT_CONFIRMED_AT_WINDOW_START", learning_update=False)
        if any(self._rx_config_at(item.timestamp) != config_id for item in attempts):
            return dict(valid=False, reason="RX_CONFIGURATION_UNCERTAIN_OR_CHANGED", learning_update=False)
        relevant_config = [e for e in self.rx_config_events
                           if attempts[0].timestamp <= e["timestamp"] <= attempts[-1].timestamp]
        if any(e["config_id"] != config_id for e in relevant_config):
            return dict(valid=False, reason="RX_CONFIGURATION_TRANSITION_OVERLAPS_WINDOW", learning_update=False)
        received = []
        for item in attempts:
            matches = self.rx.get(item.packet_id, [])
            if len(matches) > 1:
                return dict(valid=False, reason="DUPLICATE_RX_PACKET_ID", packet_id=item.packet_id, learning_update=False)
            if matches:
                if matches[0]["config_id"] != item.config_id:
                    return dict(valid=False, reason="TX_RX_PHY_DISAGREEMENT", packet_id=item.packet_id, learning_update=False)
                received.append(matches[0])
        if config_id not in CANDIDATES:
            self.cursor += 10
            self.bridge.previous = None
            self.bridge.dwell_windows = 0
            return dict(valid=True, reason="OBSERVED_ACTION_OUTSIDE_EXISTING_LEARNER_CANDIDATES",
                        domain=self.domain, config_id=config_id, attempts=10, received=len(received),
                        learning_update=False)
        previous = self.bridge.previous
        trailing = (previous['trailing_loss_burst'] if previous and
                    previous['session_id'] == self.session_id and
                    previous['applied_config'] == config_id else 0)
        for item in attempts:
            if self.rx.get(item.packet_id):
                trailing = 0
            else:
                trailing += 1
        watermark = min(watermarks, key=lambda record: (record["packet_id"] - end_id) & 0xffffffff)
        raw_lines = [line for attempt in attempts for line in attempt.raw_lines]
        raw_lines.extend(record["raw"] for record in received)
        if watermark not in received:
            raw_lines.append(watermark["raw"])
        source_hashes = [hashlib.sha256(line).hexdigest() for line in raw_lines]
        source_sha = hashlib.sha256(b"\n".join(raw_lines)).hexdigest()
        first, last = attempts[0], attempts[-1]
        experience_id = digest(dict(domain=self.domain, session=self.session_id, first=first.packet_id,
                                    last=last.packet_id, config=config_id, source_sha256=source_sha))
        evidence = dict(experience_id=experience_id, domain=self.domain, session_id=self.session_id,
                        context=context(self.bridge.previous, self.scenario), applied_config=config_id,
                        recommended_config=None, attempts=10, received=len(received),
                        trailing_loss_burst=trailing, timestamp=float(timestamp), complete=True,
                        censored=False, qualified=True, source_sha256=source_sha,
                        coverage_receipt=dict(schema="legacy-paired-serial-window-1", parser="Shadow ReceiverTelemetryParser 8B.1 + strict WirelessConfig TX markers",
                            packet_ids=ids, rx_packet_ids=[r["packet_id"] for r in received],
                            rx_watermark_packet_id=watermark["packet_id"],
                            raw_line_sha256=source_hashes, tx_completion="WirelessConfig success line",
                            rx_confirmation="matching legacy DATA packet ID and reported PHY tuple",
                            rx_status=self._rx_config_at(first.timestamp), register_readback=False,
                            host_span_ms=max(0., (last.timestamp-first.timestamp)*1000.),
                            receiver_listening_time_measured=False,
                            authenticated_device_identity=False, hardware_qualification=False,
                            note="Exploratory legacy observation; never use as final-protocol physical qualification."),
                        control_airtime_ms=0.0, listening_ms=0.0)
        added = self.bridge.learner.update(evidence)
        if added:
            self.bridge.dwell_windows = (self.bridge.dwell_windows + 1 if previous and
                previous['applied_config'] == config_id and previous['session_id'] == self.session_id else 1)
            self.bridge.previous = evidence
            self.bridge.observed_configs.add(config_id)
        self.cursor += 10
        return dict(valid=True, domain=self.domain, config_id=config_id, attempts=10,
                    received=len(received), trailing_loss_burst=trailing, evidence=evidence,
                    learning_update=added, hardware_qualification=False,
                    recommendation=self.bridge.recommendation(config_id, self.scenario))

    def close(self):
        if not self.closed:
            for side, buffer in self.buffers.items():
                if buffer:
                    self._record(side, bytes(buffer), self.wall())
                    self.faults.append(side + ":unterminated serial line at close")
                    buffer.clear()
            self.journal.flush()
            self.journal.close()
            self.closed = True
