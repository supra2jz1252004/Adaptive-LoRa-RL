"""Receiver reads only; construction/imports never touch a device."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import importlib
import math
import time
from .receiver_safety import HardwareAuthorization, explicit_port


@dataclass(frozen=True)
class ReadResult:
    kind: str
    elapsed_s: float
    data: bytes = b''
    detail: str = ''

    def __post_init__(self):
        if self.kind not in {'DATA', 'TIMEOUT', 'DISCONNECTED', 'RECONNECTED', 'END'}:
            raise ValueError('Unknown transport event')
        if type(self.elapsed_s) not in (int, float) or not math.isfinite(self.elapsed_s) or self.elapsed_s < 0:
            raise ValueError('Finite nonnegative elapsed time required')
        if type(self.data) is not bytes or len(self.data) > 4096 or (self.kind != 'DATA' and self.data):
            raise ValueError('Bounded bytes belong only to DATA')


class ReceiverTransport(ABC):
    origin = None
    @abstractmethod
    def open(self): ...
    @abstractmethod
    def read(self): ...
    @abstractmethod
    def close(self): ...

    def write(self, *args, **kwargs):
        raise PermissionError('Serial writes are disabled; SHADOW has no command interface')


class MockSerialTransport(ReceiverTransport):
    origin = 'MOCK_SERIAL'
    def __init__(self, records):
        self.records = tuple(records)
        if any(not isinstance(r, ReadResult) for r in self.records):
            raise TypeError('ReadResult fixtures required')
        if any(a.elapsed_s > b.elapsed_s for a,b in zip(self.records,self.records[1:])):
            raise ValueError('Fixture must be chronological')
        self.active = False
        self.cursor = 0

    def open(self):
        if self.active or self.cursor:
            raise ValueError('Use a new mock instance for a new session')
        self.active = True

    def read(self):
        if not self.active:
            raise ValueError('Mock transport not open')
        if self.cursor == len(self.records):
            return ReadResult('END', self.records[-1].elapsed_s if self.records else 0)
        record = self.records[self.cursor]
        self.cursor += 1
        return record

    def close(self):
        self.active = False


class ReadOnlySerialTransport(ReceiverTransport):
    origin = 'REAL_SERIAL'
    def __init__(self, port, *, hardware_enabled=False, authorization=None,
                 clock=time.monotonic, serial_factory=None):
        self.port = explicit_port(port)
        self.hardware_enabled = hardware_enabled
        self.authorization = authorization
        self.clock = clock
        self._factory = serial_factory
        self._handle = None
        self._opened_once = False
        self.started = None

    def open(self):
        # All checks precede even the optional pySerial import or construction.
        if self.hardware_enabled is not True:
            raise PermissionError('Hardware disabled: Stage B requires new human authorization')
        if self._opened_once or not isinstance(self.authorization, HardwareAuthorization):
            raise PermissionError('A fresh one-use hardware authorization is required')
        now = self.clock()
        self.authorization.consume(self.port, now)
        self._opened_once = True
        factory = self._factory
        if factory is None:
            factory = importlib.import_module('serial').Serial
        handle = None
        try:
            handle = factory(port=None, baudrate=115200, bytesize=8, parity='N', stopbits=1,
                             timeout=.25, write_timeout=.25, xonxoff=False, rtscts=False, dsrdtr=False)
            # Preset inactive handshake states before opening. OS/USB bridge may
            # still pulse them: approval must explicitly cover that reset risk.
            handle.dtr = False
            handle.rts = False
            handle.port = self.port
            handle.open()
            if not handle.is_open:
                raise OSError('Serial handle did not open')
            self._handle = handle
            self.started = self.clock()
        except BaseException:
            if handle is not None:
                handle.close()
            raise

    def read(self):
        if self._handle is None:
            raise ValueError('Receiver port is not open; there is no automatic reconnect')
        elapsed = self.clock()-self.started
        if elapsed >= 30:
            self.close()
            return ReadResult('END', elapsed, detail='Approved 30-second bound reached')
        try:
            data = self._handle.read(512)
        except OSError as error:
            self.close()
            return ReadResult('DISCONNECTED', self.clock()-self.started, detail=str(error))
        return ReadResult('DATA' if data else 'TIMEOUT', self.clock()-self.started, data)

    def close(self):
        handle, self._handle = self._handle, None
        if handle is not None:
            handle.close()
