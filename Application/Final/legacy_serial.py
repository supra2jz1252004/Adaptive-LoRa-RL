"""One bounded serial open per board; read-only unless separately authorized."""
import math
import re
import time


def port_name(value):
    value = value.strip().upper()
    if not re.fullmatch(r"COM[1-9][0-9]{0,3}", value):
        raise ValueError("Select an explicit Windows COM port")
    return value


def port_inventory():
    # Windows SetupAPI metadata enumeration only; no serial device is opened.
    from serial.tools import list_ports
    return [dict(port=p.device.upper(), description=p.description, vid=p.vid, pid=p.pid,
                 serial_number=p.serial_number, location=p.location, hwid=p.hwid)
            for p in list_ports.comports()]


def verify_selected(ports, identities):
    current = {item['port']: item for item in port_inventory()}
    for side, port in ports.items():
        if current.get(port) != identities.get(side):
            raise PermissionError(f"{side} {port} metadata changed since selection; stopped before open")


class SerialPairReader:
    def __init__(self, rx, tx, seconds, *, approved=False, status_approved=False,
                 factory=None, clock=time.monotonic, identity_check=None,
                 switch_target=None, switch_approved=False, rf_basis='', recovery_ready=False):
        self.ports = {'RX': port_name(rx), 'TX': port_name(tx)}
        if self.ports['RX'] == self.ports['TX']:
            raise ValueError("RX and TX must be different physical ports")
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 1 <= seconds <= 1800:
            raise ValueError("Duration must be 1..1800 seconds")
        self.seconds, self.approved = seconds, approved
        self.status_approved, self.status_attempted = status_approved, False
        self.factory, self.clock, self.identity_check = factory, clock, identity_check
        self.handles = {}
        self.open_attempted = False
        self.started = self.deadline = None
        self.finished = False
        self.opens = {'RX': 0, 'TX': 0}
        self.closes = {'RX': 0, 'TX': 0}
        self.serial_writes = 0
        self.switch_target = switch_target
        self.switch_approved = switch_approved is True and bool(rf_basis.strip()) and recovery_ready is True
        if switch_target is not None and (type(switch_target) is not int or switch_target not in (1, 25) or not self.switch_approved):
            raise PermissionError('Specific one-target SET, RF basis and manual recovery approval required')
        self.set_attempted = self.post_status_attempted = False

    def set_config_once(self, target):
        if (not self.switch_approved or type(target) is not int or target != self.switch_target
                or self.set_attempted or self.finished or self.deadline is None or self.clock() >= self.deadline):
            raise PermissionError('One separately approved RX SET to the exact target only')
        self.set_attempted = True
        self._write_exact_rx(f'SET,{target}\n'.encode('ascii'))

    def verify_switch_status_once(self):
        if (not self.switch_approved or not self.set_attempted or self.post_status_attempted
                or self.finished or self.deadline is None or self.clock() >= self.deadline):
            raise PermissionError('One approved post-switch RX STATUS only')
        self.post_status_attempted = True
        self._write_exact_rx(b'STATUS\n')

    def _write_exact_rx(self, data):
        try:
            self.serial_writes += 1
            if self.handles['RX'].write(data) != len(data):
                raise ConnectionError('Partial supervised serial write; no retry; manually remove RX power')
        except BaseException:
            self.close()
            raise

    def open(self):
        if self.approved is not True or self.open_attempted or self.finished:
            raise PermissionError("Fresh explicit paired-port approval required; no automatic reopen")
        self.open_attempted = True
        if self.identity_check:
            self.identity_check()
        self.started = self.clock()
        self.deadline = self.started + self.seconds
        if self.factory is None:
            from serial import Serial
            self.factory = Serial
        try:
            for side in ('RX', 'TX'):
                if self.clock() >= self.deadline:
                    raise TimeoutError("Time limit reached during port opening")
                handle = self.factory(port=None, baudrate=115200, bytesize=8, parity='N',
                                      stopbits=1, timeout=0, write_timeout=.1,
                                      xonxoff=False, rtscts=False, dsrdtr=False)
                self.handles[side] = handle
                handle.dtr = False
                handle.rts = False
                handle.port = self.ports[side]
                handle.open()
                if not handle.is_open:
                    raise OSError(f"{side} did not open")
                self.opens[side] += 1
            # DTR/RTS are never toggled after open. A USB/driver pulse is still possible.
        except BaseException:
            self.close()
            raise

    def read_available(self):
        if self.finished:
            return [], False
        if self.started is None or len(self.handles) != 2:
            raise ConnectionError("Serial pair is not open")
        if self.clock() >= self.deadline:
            self.close()
            return [], False
        chunks = []
        try:
            # Both streams drain fairly. Bounded nonblocking reads prevent one side
            # from starving the other or extending the approved duration.
            for _ in range(4):
                for side in ('RX', 'TX'):
                    if self.clock() >= self.deadline:
                        self.close()
                        return chunks, False
                    handle = self.handles[side]
                    count = min(handle.in_waiting, 4096)
                    if count:
                        raw = handle.read(count)
                        if not raw:
                            raise ConnectionError(f"{side} read returned no bytes after data was signalled")
                        chunks.append((side, raw, self.clock()))
                if all(h.in_waiting == 0 for h in self.handles.values()):
                    return chunks, True
            return chunks, False
        except BaseException:
            self.close()
            raise

    def query_status_once(self):
        """Non-mutating RX query, but a serial WRITE: requires separate approval."""
        if (self.status_approved is not True or self.status_attempted or self.finished
                or self.deadline is None or self.clock() >= self.deadline):
            raise PermissionError("One separately authorized RX STATUS query only")
        self.status_attempted = True
        try:
            self.serial_writes += 1
            if self.handles['RX'].write(b'STATUS\n') != 7:
                raise ConnectionError("Partial STATUS write; no retry")
        except BaseException:
            self.close()
            raise

    def close(self):
        self.finished = True
        errors = []
        for side, handle in list(self.handles.items()):
            del self.handles[side]
            try:
                handle.close()
            except Exception as error:
                errors.append(f"{side}: {error}")
            finally:
                self.closes[side] += 1
        if errors:
            raise OSError("Serial close failure: " + '; '.join(errors))
