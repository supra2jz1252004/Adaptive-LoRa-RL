"""Bounded run bookkeeping, not the Phase 2 cleaning/window/training pipeline.

Legacy IDs cannot prove a boot or every transmitted attempt. Ambiguity is kept
in metadata; observed packets are never silently erased to preserve an anchor.
"""
from collections import deque
from dataclasses import asdict, dataclass
import math

from Application.Communication.parser import UINT32_MAX
from Application.Utilities.errors import AccountingError
from Application.Utilities.models import BootMetadata, RunMetadata, new_id, utc_now


@dataclass(frozen=True)
class Anchor:
    packet_id: int
    config: object
    at: float


@dataclass(frozen=True)
class AttemptBoundary:
    epoch_id: str
    config_id: int
    last_attempted_id: int
    evidence: str  # Only MOCK_GROUND_TRUTH is currently implementable.


class RunTracker:
    def __init__(self, session_id, settings, evidence='SIMULATED'):
        if evidence not in {'SIMULATED', 'LIVE_EXPLORATORY'}:
            raise AccountingError('Unsupported evidence class')
        self.session_id, self.settings, self.evidence = session_id, settings, evidence
        self.epoch = BootMetadata(new_id('epoch'), 'tx', 'UNKNOWN_AT_SESSION_START', 0)
        self.boots = [self.epoch]
        self.anchor = None
        self.seen, self.seen_order = set(), deque()
        self.run = None
        self.previous = self.run_config = self.expected_first = self.start_anchor = None
        self.last_time = -math.inf
        self.connected = True
        self.counts = {}

    def _time(self, at):
        if type(at) not in (float, int) or not math.isfinite(at) or at < self.last_time:
            raise AccountingError('Observation time must be finite and nondecreasing')
        self.last_time = at

    def _remember(self, pid):
        if len(self.seen_order) >= 4096:
            self.seen.discard(self.seen_order.popleft())
        self.seen.add(pid)
        self.seen_order.append(pid)

    def boundary(self, reason, at, *, node='tx', confirmed=False):
        self._time(at)
        # This is a host observation epoch. Only explicit simulator events can
        # confirm a physical boot in Phase 1, never a sequence-number heuristic.
        if confirmed and self.evidence != 'SIMULATED':
            raise AccountingError('Physical boot confirmation is unavailable in the legacy protocol')
        self.epoch = BootMetadata(new_id('epoch'), node, reason, at, confirmed)
        self.boots.append(self.epoch)
        self.anchor = self.previous = self.run_config = self.expected_first = self.start_anchor = None
        self.seen.clear()
        self.seen_order.clear()
        if self.run:
            self.run.flags.add(reason)
        return asdict(self.epoch)

    def connection(self, connected, at):
        self.connected = connected
        return self.boundary('SERIAL_RECONNECTED_BOOT_UNKNOWN' if connected else 'SERIAL_OBSERVATION_GAP', at)

    def start(self, at, config, *, floor='', place=''):
        self._time(at)
        if self.run:
            raise AccountingError('A run is already active')
        if not self.connected:
            raise AccountingError('Cannot start while serial is disconnected')
        self.run = RunMetadata(new_id('run'), self.session_id, utc_now(), at, self.evidence, floor, place)
        self.counts = dict(received=0, inferred_lost=0, leading_lost=0, internal_gap_lost=0, trailing_lost=0, duplicates=0, prestart_ignored=0)
        self.previous = self.expected_first = self.start_anchor = None
        self.run_config = config
        a = self.anchor
        if a and a.config == config and at - a.at <= self.settings.max_anchor_age_seconds and (config.sf, config.bandwidth_khz) == (7, 125):
            first = a.packet_id + math.floor((at - a.at) / self.settings.legacy_interval_seconds) + 1
            if first <= UINT32_MAX:
                self.expected_first, self.previous, self.start_anchor = first, first - 1, a
                self.run.flags.add('LEADING_NOMINAL_INTERVAL_ASSUMPTION')
            else:
                self.run.flags.add('LEADING_UNKNOWN_WRAP_BOUNDARY')
        else:
            self.run.flags.add('LEADING_UNKNOWN_NO_FRESH_MATCHING_SF7_ANCHOR')
        return asdict(self.run)

    def accept(self, packet, at):
        self._time(at)
        if not self.connected:
            raise AccountingError('Cannot accept DATA while disconnected')
        pid = packet.packet_id
        if self.run and self.counts['received'] == 0 and self.expected_first is not None and pid < self.expected_first:
            if pid >= self.start_anchor.packet_id:
                self.counts['prestart_ignored'] += 1
                return {'disposition': 'PRESTART', 'packet_id': pid, 'expected_first': self.expected_first}
            self.boundary('POSSIBLE_TX_RESET_BEFORE_FIRST_RECEPTION', at)
        if pid in self.seen:
            if self.run:
                self.counts['duplicates'] += 1
            return {'disposition': 'DUPLICATE', 'packet_id': pid}
        reference = self.previous if self.run else (self.anchor.packet_id if self.anchor else None)
        if reference is not None and pid < reference:
            self.boundary('AMBIGUOUS_ID_DECREASE_RESET_REORDER_OR_WRAP', at)
        if self.run and self.run_config is not None and packet.config != self.run_config:
            self.boundary('DATA_CONFIGURATION_CHANGED', at)
        gap = 0
        if self.run:
            if self.previous is not None:
                gap = max(0, pid - self.previous - 1)
                if gap > self.settings.max_inferred_gap:
                    self.run.flags.add('GAP_TOO_LARGE_DENOMINATOR_UNKNOWN')
                    gap = 0
                bucket = 'leading_lost' if self.counts['received'] == 0 else 'internal_gap_lost'
                self.counts[bucket] += gap
                self.counts['inferred_lost'] += gap
            elif self.counts['received']:
                self.run.flags.add('GAP_ACROSS_OBSERVATION_BOUNDARY_UNKNOWN')
            self.counts['received'] += 1
            self.previous, self.run_config = pid, packet.config
        self.anchor = Anchor(pid, packet.config, at)
        self._remember(pid)
        return {'disposition': 'ACCEPTED', 'packet_id': pid, 'inferred_gap': gap,
                'gap_evidence': 'SEQUENCE_OR_NOMINAL_LEADING_INFERENCE', 'epoch_id': self.epoch.epoch_id}

    def stop(self, at, boundary=None):
        self._time(at)
        if not self.run:
            raise AccountingError('No active run to stop')
        trailing_status = 'UNKNOWN_CENSORED'
        if boundary is not None:
            if (not isinstance(boundary, AttemptBoundary) or self.evidence != 'SIMULATED'
                    or boundary.evidence != 'MOCK_GROUND_TRUTH' or boundary.epoch_id != self.epoch.epoch_id
                    or not self.connected or self.run_config is None or boundary.config_id != self.run_config.config_id
                    or type(boundary.last_attempted_id) is not int or not 0 <= boundary.last_attempted_id <= UINT32_MAX):
                raise AccountingError('Stop boundary lacks matching trusted simulator/epoch/configuration evidence')
            if self.previous is not None:
                gap = boundary.last_attempted_id - self.previous
                if not 0 <= gap <= self.settings.max_inferred_gap:
                    raise AccountingError('Stop boundary precedes reception or exceeds inference limit')
                self.counts['trailing_lost'] += gap
                self.counts['inferred_lost'] += gap
                trailing_status = 'FINALIZED_FROM_EXPLICIT_MOCK_ATTEMPTS'
        if trailing_status == 'UNKNOWN_CENSORED':
            self.run.flags.add('TRAILING_UNKNOWN_NO_VERIFIED_ATTEMPT_BOUNDARY')
        self.run.ended_monotonic = at
        total = self.counts['received'] + self.counts['inferred_lost']
        result = {
            'metadata': asdict(self.run), 'counts': self.counts.copy(),
            'recorded_attempt_pdr': self.counts['received'] / total if total else None,
            'trailing_status': trailing_status, 'denominator_complete': False,
            'formal_evaluation_eligible': False, 'boot_history': [asdict(b) for b in self.boots],
            'note': 'Observed plus inferred counts only. Phase 1 cannot certify a legacy all-transmission denominator.',
        }
        self.run = None
        self.previous = self.run_config = self.expected_first = self.start_anchor = None
        return result
