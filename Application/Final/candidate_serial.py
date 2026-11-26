"""Opt-in transport for RF433920_V1 only; bounded ARM lease and one-shot DISARM.

These serial writes/RF activation require explicit approval and a reviewed RF basis.
Original WirelessConfig mode remains unchanged and read-only by default.
"""
import math
from .legacy_serial import SerialPairReader

PROFILE = 'RF433920_V1'


class CandidateSerialReader(SerialPairReader):
    def __init__(self, *args, candidate_approved=False, **kwargs):
        if candidate_approved is not True or not kwargs.get('rf_basis', '').strip() or kwargs.get('recovery_ready') is not True:
            raise PermissionError('Explicit paired candidate STATUS/ARM/DISARM and RF approval required')
        super().__init__(*args, **kwargs)
        if self.seconds < 60:
            raise ValueError('Candidate operation requires 60..1800 seconds')
        if self.status_approved:
            raise ValueError('Candidate scope already includes initial status on both boards')
        self.candidate = True
        self.profile_queries = set()
        self.profiles = {}
        self.configs = {}
        self.arm_attempts = set()
        self.arm_acks = set()
        self.disarm_attempts = set()
        self.write_evidence = []
        self.query_at = None

    def _write_candidate(self, side, data):
        if self.finished or self.clock() >= self.deadline:
            raise TimeoutError('Candidate serial-write limit expired; no retry')
        self.serial_writes += 1
        self.write_evidence.append(dict(side=side, raw_hex=data.hex(), monotonic=self.clock(), attempted=True))
        if self.handles[side].write(data) != len(data):
            raise ConnectionError('Partial candidate write; no retry; RF lease remains bounded')

    def observe_candidate(self, side, raw):
        text = raw.rstrip(b'\r\n').decode('ascii', 'strict')
        status_prefix = 'TX_CONFIG_STATUS' if side == 'TX' else 'CONFIG_STATUS'
        if text.startswith(status_prefix+',') and side in self.profile_queries and side not in self.arm_attempts:
            if text not in (status_prefix+',1,7,125,5,10', status_prefix+',25,9,125,5,10'):
                raise ValueError('Candidate configuration outside #1/#25')
            self.configs[side] = int(text.split(',')[1])
        if text.startswith('RF_PROFILE,'):
            expected = f'RF_PROFILE,{PROFILE},{side},433920000,125,10,10,12000,64,'
            if not text.startswith(expected) or text[len(expected):] not in ('ARMED', 'DISARMED'):
                raise ValueError('Wrong candidate profile or swapped TX/RX roles')
            if side in self.profile_queries:
                state = text[len(expected):]
                if side not in self.arm_attempts and state != 'DISARMED':
                    raise PermissionError('Candidate is already armed; stop for a fresh operation')
                if side in self.arm_acks and state != 'ARMED':
                    raise ConnectionError('Candidate reboot/disarm during active run')
                self.profiles[side] = state
        if text.startswith('RF_ARMED,'):
            if text != f'RF_ARMED,{PROFILE},{side}' or side not in self.arm_attempts or side in self.arm_acks:
                raise ConnectionError('Unsolicited or repeated ARM acknowledgment')
            self.arm_acks.add(side)
        if text.startswith('CONFIG_ERROR,'):
            raise ConnectionError('Candidate reported ' + text)
        if text.startswith('RF_DISARMED,') and side in self.arm_attempts:
            if text != 'RF_DISARMED,LEASE_EXPIRED' or self.clock() < self.deadline-4:
                raise ConnectionError('Candidate stopped: ' + text)

    def service_candidate(self):
        if self.finished:
            return
        now = self.clock()
        if self.query_at is None and now-self.started >= 2:
            self.query_at = now
            for side in ('RX', 'TX'):
                self.profile_queries.add(side)  # Consume authority before IO.
                self._write_candidate(side, b'STATUS\n')
        if self.query_at is None:
            return
        if now-self.query_at >= 10 and len(self.arm_acks) != 2:
            raise TimeoutError('Candidate profile/ARM verification timed out; no retry')
        if set(self.profiles) != {'RX', 'TX'} or set(self.configs) != {'RX', 'TX'}:
            return
        if self.configs['RX'] != self.configs['TX']:
            raise PermissionError('Disarmed TX/RX configurations differ; require separately approved recovery')
        for side in ('RX', 'TX'):
            if side in self.arm_attempts:
                continue
            if side == 'TX' and 'RX' not in self.arm_acks:
                return
            seconds = math.floor(self.deadline-self.clock())-2
            if seconds < 30:
                raise TimeoutError('Insufficient candidate lease time')
            self.arm_attempts.add(side)
            self._write_candidate(side, f'ARM,{PROFILE},{seconds}\n'.encode('ascii'))
            return

    def set_config_once(self, target):
        if self.arm_acks != {'RX', 'TX'}:
            raise PermissionError('Both candidate ARM acknowledgments required')
        return super().set_config_once(target)

    def read_available(self):
        if self.deadline is not None and self.clock() >= self.deadline-3:
            self.close()  # Reserve final 3s for separately authorized safety writes.
            return [], False
        return super().read_available()

    def close(self):
        errors = []
        # TX first stops DATA; RX second stops control. Each attempted once even
        # on a partial earlier write. No reconnect. Leases protect against host loss.
        for side in ('TX', 'RX'):
            if (side in self.arm_attempts and side not in self.disarm_attempts
                    and side in self.handles and self.deadline is not None and self.clock() < self.deadline):
                self.disarm_attempts.add(side)
                try:
                    self._write_candidate(side, b'DISARM\n')
                except Exception as error:
                    errors.append(f'{side} DISARM failed: {error}')
        try:
            super().close()
        except Exception as error:
            errors.append(str(error))
        if errors:
            raise ConnectionError('; '.join(errors) + '; remove both boards from power')

    def candidate_snapshot(self):
        return dict(profile=PROFILE, profiles=dict(self.profiles), initial_configs=dict(self.configs), armed_acknowledged=sorted(self.arm_acks),
                    arm_attempted=sorted(self.arm_attempts), disarm_attempted=sorted(self.disarm_attempts),
                    serial_command_evidence=list(self.write_evidence), regulatory_compliance_verified=False,
                    profile_identity='Self-reported telemetry, not authenticated image attestation')
