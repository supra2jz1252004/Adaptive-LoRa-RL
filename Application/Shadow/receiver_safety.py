"""An ephemeral, exact-port approval gate. No UI/config file can grant approval."""
from dataclasses import dataclass, field
import json
import math
import re
import time
from .integrity import ROOT


def load_settings(root=ROOT):
    settings = json.loads((root/'Configuration/phase8b.json').read_text(encoding='utf-8'))
    expected = dict(schema='8B.0', hardware_enabled=False, default_mode='LIVE_RECEIVER',
                    protocol='phase3-probe-0.1.1', baudrate=115200,
                    read_timeout_seconds=.25, maximum_hardware_seconds=30,
                    no_telemetry_seconds=10, maximum_line_bytes=2048,
                    maximum_session_records=10000, default_http_port=8768,
                    radio_control=False, training=False)
    if settings != expected or settings['hardware_enabled'] is not False:
        raise ValueError('Stage A configuration must keep hardware, control and training disabled')
    return settings


@dataclass
class HardwareAuthorization:
    """Stage B caller must first obtain new human consent outside the application.

    This is an accident-prevention capability, not authentication against a
    malicious Python caller. Never persist it. The Stage A UI/CLI cannot create it.
    """
    port: str
    confirmation_reference: str
    receiver_only: bool
    reset_risk_accepted: bool
    expires_at: float
    consumed: bool = field(default=False, init=False)

    def consume(self, port, now):
        if (self.consumed or self.receiver_only is not True or self.reset_risk_accepted is not True
                or not isinstance(self.confirmation_reference, str) or not self.confirmation_reference.strip()
                or self.port != port or type(self.expires_at) not in (int, float)
                or not math.isfinite(self.expires_at) or not now < self.expires_at <= now+300):
            raise PermissionError('New exact-port receiver approval and reset-risk acceptance required')
        self.consumed = True


def explicit_port(port):
    if not isinstance(port, str) or not re.fullmatch(r'COM[1-9][0-9]{0,3}', port):
        raise ValueError('An explicitly confirmed Windows COM port is required; no discovery is supported')
    return port
