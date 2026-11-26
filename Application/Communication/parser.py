"""Parse the actual legacy USB grammar; never issue commands or infer peer sync."""
import math
import re

from Application.Configuration_Control.catalog import RadioConfig
from Application.Utilities.errors import PacketParseError
from Application.Utilities.models import BootEvent, ConfigEvent, DataPacket, DiagnosticEvent

UINT32_MAX = 2**32 - 1


def uint(text, maximum=UINT32_MAX):
    if not re.fullmatch(r'0|[1-9]\d*', text, flags=re.ASCII):
        raise PacketParseError(f'Invalid unsigned integer: {text!r}')
    value = int(text)
    if value > maximum:
        raise PacketParseError('Integer out of range')
    return value


def number(text, low, high):
    if not re.fullmatch(r'-?(?:0|[1-9]\d*)(?:\.\d+)?', text, flags=re.ASCII):
        raise PacketParseError(f'Invalid decimal: {text!r}')
    value = float(text)
    if not math.isfinite(value) or not low <= value <= high:
        raise PacketParseError(f'Number outside {low}..{high}')
    return value


def radio(fields):
    try:
        return RadioConfig(*(uint(x, 250) for x in fields))
    except ValueError as exc:
        raise PacketParseError(str(exc)) from exc


class PacketParser:
    def __init__(self, max_line_bytes=512):
        self.max_line_bytes = max_line_bytes

    def parse(self, raw):
        try:
            if isinstance(raw, str):
                raw = raw.encode('utf-8', errors='strict')
            if not isinstance(raw, bytes) or len(raw) > self.max_line_bytes:
                raise PacketParseError('Line is not bytes/text or exceeds the length limit')
            text = raw.decode('utf-8', errors='strict')
        except UnicodeError as exc:
            raise PacketParseError('Invalid UTF-8') from exc
        if text.endswith('\n'):
            text = text[:-1]
            if text.endswith('\r'):
                text = text[:-1]
        if any(ord(c) < 32 or ord(c) > 126 for c in text):
            raise PacketParseError('Expected one printable ASCII protocol line')
        fields = text.split(',')
        name = fields[0]
        if name == 'DATA':
            if len(fields) != 12:
                raise PacketParseError('DATA requires exactly 12 fields')
            pid = uint(fields[1])
            config = radio(fields[2:6])
            fix = bool(uint(fields[6], 1))
            if fix:
                lat, lon = number(fields[7], -90, 90), number(fields[8], -180, 180)
            else:
                if fields[7:9] != ['NA', 'NA']:
                    raise PacketParseError('No-fix coordinates must both be NA')
                lat = lon = None
            sats = uint(fields[9], 255)
            # Library register conversion bounds, not empirical quality filtering.
            # RegPktRssiValue 0..255 minus LF offset 164; signed SNR / 4.
            rssi = number(fields[10], -164, 91)
            snr = number(fields[11], -32, 31.75)
            return DataPacket(pid, config, fix, lat, lon, sats, rssi, snr)
        if name in {'CONFIG_STATUS', 'CONFIG_QUEUED', 'CONFIG_SYNCED', 'CONFIG_APPLIED_UNCONFIRMED'}:
            if len(fields) != 6:
                raise PacketParseError(f'{name} requires exactly 6 fields')
            custom = fields[1] == 'CUSTOM' and name == 'CONFIG_QUEUED'
            index = None if custom else uint(fields[1], 72)
            if index == 0:
                raise PacketParseError('Matrix index must be 1..72')
            config = radio(fields[2:6])
            return ConfigEvent(name, config, index, index_matches_tuple=None if custom else index == config.config_id)
        if name in {'CONFIG_SENT', 'CONFIG_RETRY_NO_READY'}:
            if len(fields) != 2 or uint(fields[1]) == 0:
                raise PacketParseError('Expected a nonzero transaction ID')
            return ConfigEvent(name, transaction_id=uint(fields[1]))
        if name == 'CONFIG_WARNING':
            if len(fields) != 3 or fields[1] != 'DONE not heard; applying target' or uint(fields[2]) == 0:
                raise PacketParseError('Unknown CONFIG_WARNING grammar')
            return ConfigEvent(name, transaction_id=uint(fields[2]), message=fields[1])
        if name == 'CONFIG_ERROR':
            if len(fields) < 2 or not text[len(name)+1:].strip():
                raise PacketParseError('CONFIG_ERROR requires text')
            return ConfigEvent(name, message=text[len(name)+1:])
        if name.startswith(('DATA', 'CONFIG_')):
            raise PacketParseError('Unrecognized machine-event grammar')
        if text == 'LoRa GPS Receiver Starting...':
            return BootEvent('rx', 'LEGACY_RX_STARTUP_BANNER')
        return DiagnosticEvent(text)
