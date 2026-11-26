"""Receive-only interfaces. Construction/import never opens hardware."""
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
import math
import re
import threading
import time

from Application.Utilities.errors import TransportError


@dataclass(frozen=True)
class TransportEvent:
    kind: str
    at: float
    raw: bytes = b''
    detail: str = ''
    node: str = ''


class SerialTransport(ABC):
    @abstractmethod
    def open(self): ...

    @abstractmethod
    def read_event(self) -> TransportEvent: ...

    @abstractmethod
    def close(self): ...

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()


class LineFramer:
    """Keep timeout fragments; reject one overlong frame and resync at LF."""
    def __init__(self, limit=512):
        if type(limit) is not int or limit < 1:
            raise ValueError('Positive frame limit required')
        self.limit = limit
        self.buffer = bytearray()
        self.discarding = False

    def feed(self, chunk, at):
        events = []
        for byte in chunk:
            if self.discarding:
                if byte == 10:
                    self.discarding = False
                continue
            self.buffer.append(byte)
            if len(self.buffer) > self.limit:
                events.append(TransportEvent('framing_error', at, bytes(self.buffer), 'Line length exceeded; remainder discarded through newline'))
                self.buffer.clear()
                self.discarding = byte != 10
            elif byte == 10:
                events.append(TransportEvent('line', at, bytes(self.buffer)))
                self.buffer.clear()
        return events


_ports = set()
_port_lock = threading.Lock()


class RealSerialTransport(SerialTransport):
    """Explicit open only; no write/command API. CLI never constructs this class.

    pySerial DTR/RTS are set low before open, but OS/driver glitches may still
    reboot an ESP32. Real port opening remains untested and deferred in Phase 1.
    """
    def __init__(self, port, settings, *, enable_device_io=False, serial_factory=None, clock=time.monotonic):
        if not isinstance(port, str) or not re.fullmatch(r'COM[1-9]\d{0,3}', port, flags=re.ASCII):
            raise TransportError('Expected a Windows COM port, not a URL')
        self.port, self.settings = port, settings
        self.enabled, self.factory, self.clock = enable_device_io, serial_factory, clock
        self.serial = None
        self.owned = False
        self.framer = LineFramer(settings.max_line_bytes)
        self.pending = deque()
        self.lock = threading.RLock()
        self.open_count = 0

    def open(self):
        with self.lock:
            if not self.enabled:
                raise TransportError('Device I/O is disabled; Phase 1 runs mocks only')
            if self.serial is not None:
                raise TransportError('Transport already open')
            with _port_lock:
                if self.port in _ports:
                    raise TransportError('Another transport already owns this COM port')
                _ports.add(self.port)
                self.owned = True
            try:
                factory = self.factory
                if factory is None:
                    import serial
                    factory = serial.Serial
                device = factory(port=None, baudrate=self.settings.baudrate,
                                 timeout=self.settings.read_timeout_seconds, write_timeout=self.settings.read_timeout_seconds,
                                 xonxoff=False, rtscts=False, dsrdtr=False)
                self.serial = device
                device.dtr = False
                device.rts = False
                device.port = self.port
                device.open()
                self.framer = LineFramer(self.settings.max_line_bytes)
                self.pending.clear()
                kind = 'connected' if not self.open_count else 'reconnected'
                self.open_count += 1
                self.pending.append(TransportEvent(kind, self.clock(), detail='Explicit receive-only port open; boot state unknown'))
            except (OSError, ValueError, ImportError) as exc:
                try:
                    self.close()
                except TransportError as cleanup_error:
                    raise TransportError(f'Cannot open {self.port}: {exc}; cleanup also failed: {cleanup_error}') from exc
                raise TransportError(f'Cannot open {self.port}: {exc}') from exc

    def read_event(self):
        with self.lock:
            if self.pending:
                return self.pending.popleft()
            if self.serial is None:
                raise TransportError('Transport closed; reconnect must be explicit')
            try:
                chunk = self.serial.read(min(max(self.serial.in_waiting, 1), 4096))
                now = self.clock()
                self.pending.extend(self.framer.feed(chunk, now))
                return self.pending.popleft() if self.pending else TransportEvent('timeout', now)
            except OSError as exc:
                fragment = bytes(self.framer.buffer)
                detail = str(exc)
                try:
                    self.close()
                except TransportError as cleanup_error:
                    detail += '; cleanup also failed: ' + str(cleanup_error)
                return TransportEvent('disconnected', self.clock(), fragment, detail)

    def close(self):
        with self.lock:
            device, self.serial = self.serial, None
            try:
                if device is not None:
                    device.close()
            except OSError as exc:
                raise TransportError(f'Cannot close {self.port}: {exc}') from exc
            finally:
                self.pending.clear()
                self.framer = LineFramer(self.settings.max_line_bytes)
                if self.owned:
                    with _port_lock:
                        _ports.discard(self.port)
                    self.owned = False


class MockSerialTransport(SerialTransport):
    """Deterministic virtual-time input; silence is separate from RF truth.

    mock_loss carries simulator truth for audit only. The recorder must infer
    loss through sequence gaps or an explicit stop boundary, never this hint.
    """
    evidence = 'SIMULATED'

    def __init__(self, script):
        self.script = tuple(script)
        allowed = {'line', 'timeout', 'mock_loss', 'disconnected', 'reconnected', 'boot', 'connected', 'framing_error'}
        previous = -math.inf
        connected = True
        for event in self.script:
            if not isinstance(event, TransportEvent) or event.kind not in allowed:
                raise TransportError('Invalid mock event')
            if type(event.at) not in (int, float) or not math.isfinite(event.at) or event.at < previous:
                raise TransportError('Mock timestamps must be finite and nondecreasing')
            if event.kind == 'line' and not connected:
                raise TransportError('Mock cannot deliver a line while disconnected')
            if event.kind == 'disconnected':
                connected = False
            if event.kind in {'connected', 'reconnected'}:
                connected = True
            if event.kind == 'boot' and event.node not in {'tx', 'rx'}:
                raise TransportError('Mock boot node must be tx or rx')
            previous = event.at
        self.opened = False
        self.index = 0

    def open(self):
        if self.opened:
            raise TransportError('Mock already open')
        self.opened = True

    def read_event(self):
        if not self.opened:
            raise TransportError('Mock is closed')
        if self.index == len(self.script):
            return TransportEvent('eof', self.script[-1].at if self.script else 0)
        result = self.script[self.index]
        self.index += 1
        return result

    def close(self):
        self.opened = False
