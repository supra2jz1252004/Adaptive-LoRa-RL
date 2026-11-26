"""One explicit receiver connection. No discovery, retries or implicit reopen."""
import time


class ReceiverSerial:
    def __init__(self, safety, factory=None):
        self.safety = safety
        self.factory = factory
        self.serial = None
        self.open_attempted = False
        self.buffer = bytearray()
        self.opens = self.closes = self.writes = 0

    def open(self):
        for action in ('open', 'read'):
            self.safety.permits(action)
        if self.open_attempted:
            raise PermissionError('One connection only; new approval and process required')
        self.open_attempted = True
        if self.factory is None:
            import serial
            self.factory = serial.Serial
        # Construction with port=None cannot open a device. DTR/RTS are lowered
        # before the sole open; driver-induced reset still cannot be excluded.
        self.serial = self.factory(port=None, baudrate=115200, bytesize=8,
                                   parity='N', stopbits=1, timeout=.05, write_timeout=.2)
        self.serial.dtr = False
        self.serial.rts = False
        self.serial.port = self.safety.authority['port']
        try:
            self.serial.open()
            self.opens += 1
        except Exception:
            self.close()
            raise

    def read(self):
        self.safety.permits('read')
        if self.serial is None:
            raise ConnectionError('Receiver disconnected')
        chunk = self.serial.read(256)
        self.buffer.extend(chunk)
        lines = []
        while b'\n' in self.buffer:
            index = self.buffer.index(10) + 1
            lines.append(bytes(self.buffer[:index]))
            del self.buffer[:index]
        if len(self.buffer) > 1024:
            raise ValueError('Unterminated/oversized serial line; connection closed')
        return lines

    def send(self, command):
        self.safety.permits('write')
        if not isinstance(command, str) or '\n' in command or '\r' in command or len(command) > 150:
            raise ValueError('Single bounded command required')
        if command not in ('STOP','READ') and not command.startswith(('ARM ', 'SWITCH ')):
            raise PermissionError('Command not in final controller interface')
        if command not in ('STOP','READ'):
            self.safety.permits('rf')
        payload = (command+'\n').encode('ascii')
        if self.serial is None:
            raise ConnectionError('Receiver disconnected')
        if self.serial.write(payload) != len(payload):
            self.close()
            raise ConnectionError('Partial serial command; no retry')
        self.writes += 1

    def close(self):
        if self.serial is not None:
            device, self.serial = self.serial, None
            try:
                device.close()
            finally:
                self.closes += 1


class MockReceiver:
    """Byte-identical ingestion fixture; deliberately has no serial dependency."""
    def __init__(self, events=()):
        self.events = iter(events)
        self.commands = []
        self.closed = False
    def open(self):
        if self.closed: raise ConnectionError('Closed mock')
    def read(self):
        value = next(self.events, None)
        if isinstance(value, Exception): raise value
        return [] if value is None else [value]
    def send(self, command): self.commands.append(command)
    def close(self): self.closed = True
