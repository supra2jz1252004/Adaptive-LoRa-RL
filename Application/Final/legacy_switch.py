"""One operator-approved legacy SET, with telemetry verification, never autonomous control.

The legacy RX can retry RF internally. Serial close cannot cancel that firmware
state: any failure requires the supervising operator to remove RX power.
"""
import re
from Application.Configuration_Control.catalog import by_id
from .learning import cost


RECOVERY = ('REMOVE RX POWER NOW; stop TX power next. Serial close cannot cancel legacy RF retries. '
            'Do not send SET/CFG again. Preserve evidence; restart both at startup #1 only with fresh approval.')


class SwitchFailure(RuntimeError):
    pass


class SupervisedSwitch:
    def __init__(self, target, *, approved=False, rf_basis='', recovery_ready=False, sample=False, policy='comparison', data_period_seconds=2, candidate=False):
        if type(target) is not int or target not in (1, 25):
            raise ValueError('Only the existing candidates #1 and #25 are supported')
        if not sample and (approved is not True or recovery_ready is not True or not rf_basis.strip()):
            raise PermissionError('Specific SET approval, applicable RF basis and manual power-cut readiness required')
        self.target, self.source = target, 25 if target == 1 else 1
        if policy not in ('comparison', 'learner'):
            raise ValueError('Explicit comparison or learner policy required')
        self.policy = policy
        self.candidate = candidate
        self.recovery = ("Candidate: attempt DISARM once per armed board, then close. If either board is uncertain, remove both from power. No automatic retry or rollback." if candidate else RECOVERY)
        if type(data_period_seconds) is not int or not 2 <= data_period_seconds <= 30:
            raise ValueError('Expected installed data interval must be 2..30 seconds')
        self.data_period_seconds = data_period_seconds
        self.verify_seconds = max(20, 10+(4 if candidate else 3)*data_period_seconds)
        self.required_remaining = max(150, self.verify_seconds+61*data_period_seconds)
        self.rf_basis, self.sample = rf_basis, sample
        self.state = 'WAITING_FOR_OPERATOR'
        self.requested = False
        self.sent_at = self.deadline = self.verified_at = None
        self.queued = self.synced = self.tx_applied = self.post_status = False
        self.rx_transaction = self.tx_transaction = None
        self.status_requested_at = None
        self.matches = []
        self.reason = None
        self.transitions = []
        self.target_tx_start = 0
        cfg = by_id(target)
        frames = ([f'CFG,4294967295,{cfg.sf},125,5,10'] + ['READY,4294967295']*2
                  + ['COMMIT,4294967295']*3 + ['DONE,4294967295']*3)
        self.control_airtime_proxy_ms = sum(cost(25, payload_bytes=len(f))['packet_airtime_ms'] for f in frames)

    def fail(self, reason):
        self.state, self.reason = 'RECOVERY_REQUIRED', reason
        raise SwitchFailure(reason + '. ' + self.recovery)

    def ready(self, session, now, remaining):
        if self.state != 'WAITING_FOR_OPERATOR':
            return False, self.state
        if remaining < self.required_remaining:
            return False, f'Need at least {self.required_remaining} seconds remaining for verification and target observations'
        if session.faults or any(session.buffers.values()) or session.tx.pending:
            return False, 'Wait for clean, drained serial streams and a completed TX packet'
        if session._rx_config_at(now) != self.source:
            return False, f'Need fresh observed RX status at source #{self.source}'
        if not session.tx.attempts or session.tx.attempts[-1].config_id != self.source:
            return False, 'TX source configuration does not match'
        recent = [a for a in session.tx.attempts if a.config_id == self.source
                  and 0 <= now-a.timestamp <= max(12,4*self.data_period_seconds)]
        paired = [a for a in recent if len(session.rx.get(a.packet_id, [])) == 1
                  and session.rx[a.packet_id][0]['config_id'] == self.source]
        if len(paired) < 3:
            return False, 'Need three recent, uniquely matched source packets'
        dwell = session.bridge.dwell_windows
        if dwell < session.bridge.learner.p.min_dwell_windows:
            return False, 'Need the unchanged minimum dwell of accepted source windows'
        if self.policy == 'learner':
            choice = session.bridge.recommendation(self.source, session.scenario)
            if not {1, 25}.issubset(session.bridge.observed_configs):
                return False, 'Both candidate configurations need actual accepted observations'
            if choice['selected'] != self.target or not any(r['config'] == self.target and r['eligible'] for r in choice['candidates']):
                return False, 'Unchanged learner does not support this authorized target in the current context'
        return True, 'Ready for one explicitly approved SET'

    def request(self, session, now, remaining):
        good, reason = self.ready(session, now, remaining)
        if not good or self.requested:
            raise PermissionError(reason if not good else 'One request already queued')
        self.requested = True

    def begin(self, session, now, remaining, write_set):
        if not self.requested or self.sent_at is not None:
            raise PermissionError('One operator request required')
        good, reason = self.ready(session, now, remaining)
        if not good:
            self.requested = False
            raise PermissionError(reason)
        # Seal the permission BEFORE IO: a partial write must never be retried.
        self.state, self.sent_at, self.deadline = 'VERIFYING', now, now + self.verify_seconds
        self.target_tx_start = len(session.tx.attempts)
        self.transitions.append(dict(event='SET_ATTEMPTED', timestamp=now, source=self.source,
                                     target=self.target, command=f'SET,{self.target}\\n'))
        write_set(self.target)

    def observe(self, side, raw, timestamp):
        if self.state not in ('VERIFYING', 'VERIFIED'):
            return
        text = raw.rstrip(b'\r\n').decode('ascii', 'strict')
        if (side == 'RX' and text.startswith(('CONFIG_ERROR', 'CONFIG_WARNING',
                'CONFIG_APPLIED_UNCONFIRMED', 'CONFIG_RETRY_NO_READY'))
                or side == 'TX' and text.startswith('Config cancelled:')):
            self.fail('Legacy handshake reported: ' + text)
        config = by_id(self.target)
        fields = f'{self.target},{config.sf},125,5,10'
        if side == 'RX' and text.startswith('CONFIG_QUEUED,'):
            if self.queued or self.state == 'VERIFIED' or text != 'CONFIG_QUEUED,' + fields:
                self.fail('Unexpected or repeated queued configuration')
            self.queued = True
        if side == 'RX' and text.startswith('CONFIG_SENT,'):
            match = re.fullmatch(r'CONFIG_SENT,([1-9][0-9]*)', text)
            if not match or self.rx_transaction is not None or not self.queued:
                self.fail('Repeated/malformed RF transaction or missing queue acknowledgment')
            self.rx_transaction = int(match[1])
        if side == 'TX' and text.startswith('Configuration request received:'):
            match = re.fullmatch(r'Configuration request received: CFG,([1-9][0-9]*),'+f'{config.sf},125,5,10', text)
            if not match or self.tx_transaction is not None:
                self.fail('TX did not report the exact single target request')
            self.tx_transaction = int(match[1])
        if side == 'TX' and text.startswith('SF='):
            if text != f'SF={config.sf} BW=125 CR=4/5 P=10 dBm' or self.tx_transaction is None:
                self.fail('TX applied settings differ from the approved request')
            self.tx_applied = True
        if side == 'RX' and text.startswith('CONFIG_SYNCED,'):
            if text != 'CONFIG_SYNCED,' + fields or not self.queued or self.rx_transaction is None:
                self.fail('RX synchronization report is missing or differs from target')
            self.synced = True
        if side == 'RX' and text.startswith('CONFIG_STATUS,') and self.status_requested_at is not None:
            if timestamp <= self.status_requested_at or text != 'CONFIG_STATUS,' + fields:
                self.fail('Post-switch STATUS disagrees with target')
            self.post_status = True
        if self.rx_transaction is not None and self.tx_transaction is not None and self.rx_transaction != self.tx_transaction:
            self.fail('RX/TX handshake transaction IDs disagree')
        if text.startswith(('CONFIG_', 'Configuration request received:', 'SF=')):
            self.transitions.append(dict(side=side, timestamp=timestamp, text=text))

    def tick(self, session, now, query_status):
        if self.state != 'VERIFYING':
            return False
        if session.faults:
            self.fail('Serial protocol fault during verification')
        if now >= self.deadline:
            self.fail(f'{self.verify_seconds}-second verification limit expired')
        if not self.queued and now-self.sent_at >= 3:
            self.fail('No exact CONFIG_QUEUED acknowledgment within 3 seconds')
        handshake = self.synced and self.tx_applied and self.rx_transaction == self.tx_transaction and self.rx_transaction is not None
        if handshake and self.status_requested_at is None and not any(session.buffers.values()):
            self.status_requested_at = now
            self.transitions.append(dict(event='POST_SWITCH_STATUS_ATTEMPTED', timestamp=now))
            query_status()
        targets = [a for a in session.tx.attempts[self.target_tx_start:]
                   if a.config_id == self.target and a.timestamp > self.sent_at]
        self.matches = [a.packet_id for a in targets if len(session.rx.get(a.packet_id, [])) == 1
                        and session.rx[a.packet_id][0]['config_id'] == self.target
                        and session.rx[a.packet_id][0]['timestamp'] > self.sent_at]
        if handshake and self.post_status and len(self.matches) >= 3 and not session.tx.pending and not any(session.buffers.values()):
            if session._rx_config_at(now) != self.target or session.tx.attempts[-1].config_id != self.target:
                self.fail('Current TX/RX settings disagree after verification')
            self.state, self.verified_at = 'VERIFIED', now
            self.transitions.append(dict(event='PAIRED_TARGET_VERIFIED', timestamp=now, packet_ids=self.matches[:3]))
            return True
        return False

    def abort(self, reason):
        if self.sent_at is not None:
            self.state, self.reason = 'RECOVERY_REQUIRED', reason

    def snapshot(self):
        return dict(state=self.state, source=self.source, target=self.target, policy=self.policy, requested=self.requested,
                    sent_at=self.sent_at, verified_at=self.verified_at, deadline=self.deadline,
                    queued=self.queued, synced=self.synced, tx_applied=self.tx_applied,
                    post_status=self.post_status, matched_target_ids=list(self.matches),
                    rx_transaction=self.rx_transaction, tx_transaction=self.tx_transaction,
                    reason=self.reason, rf_basis=self.rf_basis, synthetic=self.sample,
                    recovery=self.recovery, firmware_rf_retries_not_host_bounded=not self.candidate,
                    firmware_profile="RF433920_V1" if self.candidate else "ORIGINAL_WIRELESSCONFIG",
                    expected_data_period_seconds=self.data_period_seconds, verification_limit_seconds=self.verify_seconds,
                    control_airtime_proxy_ms=self.control_airtime_proxy_ms,
                    transition_evidence=list(self.transitions))
