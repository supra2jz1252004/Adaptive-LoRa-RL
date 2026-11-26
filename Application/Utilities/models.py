from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import datetime, timezone
import hashlib
from importlib.metadata import distributions
import json
import platform
import sys
import uuid

from Application import __version__
from Application.Configuration_Control.catalog import RadioConfig


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix):
    return prefix + '_' + uuid.uuid4().hex


def json_value(value):
    if is_dataclass(value):
        return {k: json_value(v) for k, v in asdict(value).items()}
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, set):
        return [json_value(v) for v in sorted(value)]
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    if isinstance(value, bytes):
        return {'hex': value.hex(), 'preview': value.decode('utf-8', errors='backslashreplace')}
    return value


@dataclass(frozen=True)
class DataPacket:
    packet_id: int
    config: RadioConfig
    gps_fix: bool
    latitude: float | None
    longitude: float | None
    satellites: int
    rssi_dbm: float
    snr_db: float


@dataclass(frozen=True)
class ConfigEvent:
    name: str
    config: RadioConfig | None = None
    reported_index: int | None = None
    transaction_id: int | None = None
    message: str = ''
    index_matches_tuple: bool | None = None
    peer_verified: bool = False


@dataclass(frozen=True)
class DiagnosticEvent:
    text: str


@dataclass(frozen=True)
class BootEvent:
    node: str
    evidence: str


@dataclass(frozen=True)
class SessionMetadata:
    session_id: str
    started_utc: str
    evidence: str
    settings: dict
    environment: dict
    schema_version: int = 1
    historical_dataset_role: str = 'EXPLORATORY_HISTORICAL_ONLY'
    firmware_build: str = 'UNKNOWN_NOT_FLASHED_OR_VERIFIED'


@dataclass(frozen=True)
class BootMetadata:
    epoch_id: str
    node: str
    source: str
    observed_monotonic: float
    physical_boot_confirmed: bool = False


@dataclass
class RunMetadata:
    run_id: str
    session_id: str
    started_utc: str
    started_monotonic: float
    evidence: str
    floor: str = ''
    place: str = ''
    ended_monotonic: float | None = None
    flags: set = field(default_factory=set)


def environment_record(settings=None):
    record = {
        'application_version': __version__, 'python_version': platform.python_version(),
        'python_executable': sys.executable, 'prefix': sys.prefix, 'base_prefix': sys.base_prefix,
        'isolated_venv': sys.prefix != sys.base_prefix, 'platform': platform.platform(),
        'packages': sorted(({'name': d.metadata['Name'], 'version': d.version} for d in distributions()), key=lambda d: d['name'].lower()),
        'device_io_performed_by_environment_probe': False,
    }
    if settings:
        encoded = json.dumps(settings.as_dict(), sort_keys=True, allow_nan=False).encode()
        record['settings_sha256'] = hashlib.sha256(encoded).hexdigest()
    return record
