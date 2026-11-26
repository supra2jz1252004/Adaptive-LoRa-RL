
"""Supported pySerial reads and bounded, explicitly read-only startup diagnostics."""
import hashlib
from .portable import parse

STARTUP_SECONDS = 60

def read_chunk(port):
    # pySerial 3.5 miniterm uses read(in_waiting or 1); cap each request here.
    return port.read(min(512, port.in_waiting or 1))


class StartupRecovery:
    """Summarize startup noise without filling the engine's event list or raw logs.

    Complete CRC-valid frames are forwarded unchanged. All other bytes are
    diagnostic evidence, never packets. No reset, serial write, or retry API.
    """
    def __init__(self, profile, opened_at):
        self.profile = profile
        self.deadline = opened_at + STARTUP_SECONDS
        self.verified = False
        self.received = self.invalid = self.valid_frames = 0
        self.blank_lines = self.text_lines = self.malformed_lines = 0
        self.buffer = bytearray()
        self.prefix = bytearray()
        self.dropping = False
        self.digest = hashlib.sha256()

    def feed(self, data):
        if type(data) is not bytes or len(data) > 512:
            raise ValueError('Startup chunks must be bounded bytes')
        self.received += len(data)
        self.digest.update(data)
        self.prefix.extend(data[:max(0, 512-len(self.prefix))])
        accepted = []
        for index, value in enumerate(data):
            if self.dropping:
                self.invalid += 1
                if value == 10:
                    self.dropping = False
                continue
            self.buffer.append(value)
            if len(self.buffer) > 512:
                self.invalid += len(self.buffer)
                self.malformed_lines += 1
                self.buffer.clear()
                self.dropping = value != 10
            elif value == 10:
                raw = bytes(self.buffer)
                self.buffer.clear()
                try:
                    frame = parse(raw, self.profile)
                except (ValueError, UnicodeError):
                    frame = None
                    self.malformed_lines += 1
                else:
                    if frame is None:
                        if not raw.strip(b'\r\n'):
                            self.blank_lines += 1
                        else:
                            self.text_lines += 1
                if frame is None:
                    self.invalid += len(raw)
                else:
                    accepted.append(raw)
                    self.valid_frames += 1
                    if frame['type'] == 'STATUS':
                        self.verified = True
                        # Preserve a following partial frame for the normal parser.
                        self.buffer.extend(data[index+1:])
                        break
        return accepted

    def snapshot(self, now):
        return dict(active=not self.verified, status_verified=self.verified,
                    remaining_seconds=max(0, self.deadline-now) if not self.verified else 0,
                    deadline_seconds=STARTUP_SECONDS, received_bytes=self.received,
                    invalid_bytes=self.invalid, pending_bytes=len(self.buffer),
                    valid_frames=self.valid_frames, blank_lines=self.blank_lines,
                    diagnostic_text_lines=self.text_lines, malformed_lines=self.malformed_lines,
                    prefix_hex=self.prefix.hex(), sha256=self.digest.hexdigest(),
                    manual_reset_policy='At most one operator EN press/release; BOOT released. No automatic reset.')
