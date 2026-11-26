from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import re

from .errors import SettingsError

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    schema_version: int = 1
    mode: str = 'MOCK'
    target_pdr: float = 0.90
    serial_port: str | None = None
    baudrate: int = 115200
    read_timeout_seconds: float = 0.2
    max_line_bytes: int = 512
    max_inferred_gap: int = 4096
    max_anchor_age_seconds: float = 10.0
    legacy_interval_seconds: float = 2.0
    storage_relative_path: str = 'Data/Sessions'
    action_space_status: str = 'provisional'

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise SettingsError('Unsupported settings schema')
        if self.mode != 'MOCK':
            raise SettingsError('Phase 1 launcher supports MOCK only; device I/O is not enabled')
        if self.action_space_status != 'provisional':
            raise SettingsError('Final RL action selection is deferred')
        if self.serial_port is not None and (not isinstance(self.serial_port, str) or not re.fullmatch(r'COM[1-9]\d{0,3}', self.serial_port, flags=re.ASCII)):
            raise SettingsError('serial_port must be null or a Windows COM name; URL transports are prohibited')
        for name, lo, hi in [('target_pdr', 0.01, 1), ('read_timeout_seconds', .001, 5),
                             ('max_anchor_age_seconds', .1, 60), ('legacy_interval_seconds', .1, 60)]:
            v = getattr(self, name)
            if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi:
                raise SettingsError(f'{name} must be finite and within {lo}..{hi}')
        for name, lo, hi in [('baudrate', 115200, 115200), ('max_line_bytes', 128, 4096), ('max_inferred_gap', 1, 10000)]:
            v = getattr(self, name)
            if type(v) is not int or not lo <= v <= hi:
                raise SettingsError(f'{name} must be an integer within {lo}..{hi}')
        if self.storage_relative_path != 'Data/Sessions':
            raise SettingsError('Phase 1 writes only new Data/Sessions directories; Raw/backups cannot be storage targets')

    def as_dict(self):
        return asdict(self)


def load_settings(path=None):
    path = Path(path) if path else PROJECT_ROOT / 'Configuration/settings.json'
    try:
        def unique_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise SettingsError(f'Duplicate settings key: {key}')
                result[key] = value
            return result
        obj = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique_object)
        if not isinstance(obj, dict):
            raise SettingsError('Settings must be a JSON object')
        return Settings(**obj)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise SettingsError(f'Cannot load settings from {path}: {exc}') from exc
