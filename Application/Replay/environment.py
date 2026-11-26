"""One recorded run at a time. Segment crossings require explicit acknowledgement."""
from copy import deepcopy
from Application.Environment import OBSERVED, SIMULATED, PHASE2_BUILD, window_size
from Application.Environment.actions import action
from Application.Environment.reward import RewardModel
from Application.Environment.state import StateBuilder


class RecordedReplay:
    def __init__(self, archive, run_id, *, session_id=None, size=10, domain='HISTORICAL', reward=None):
        if domain not in ('HISTORICAL', 'SIMULATED'):
            raise ValueError('Only pinned historical or separately labelled mock evidence')
        self.archive, self.run_id, self.size = archive, run_id, window_size(size)
        self.domain = domain
        self.mode = OBSERVED if domain=='HISTORICAL' else SIMULATED
        runs = [r for r in archive.table('run', domain) if r['source_run_id']==run_id and
                (session_id is None or r['source_session_id']==session_id)]
        if len(runs) != 1:
            raise ValueError('Run/session must identify exactly one run in the selected evidence domain')
        self.run = runs[0]
        self.session_id = self.run['source_session_id']
        self._windows = archive.windows(size, domain, run_id, self.session_id)
        self.reward = reward or RewardModel()
        self._state = StateBuilder(self.mode)
        self.reset()

    def reset(self):
        self.index = 0
        self.segment = self._windows[0]['segment_id'] if self._windows else None
        self._state.reset()
        return self.current_state()

    @property
    def done(self):
        return self.index >= len(self._windows)

    @property
    def boundary_pending(self):
        return not self.done and self._windows[self.index]['segment_id'] != self.segment

    def observed_action(self):
        return None if self.done or self.boundary_pending else action(self._windows[self.index]['config_id'])

    def current_state(self):
        current = self.observed_action()
        return self._state.snapshot(None if current is None else current['catalog_id'])

    def get_window(self):
        """Decision metadata only: never exposes next counts/signals/PDR to a policy."""
        if self.done:
            return None
        w = self._windows[self.index]
        keys = ('window_id', 'segment_id', 'target_attempts', 'source_session_id', 'source_run_id', 'config_id')
        return dict(provenance=self.mode, **{k: w[k] for k in keys})

    def get_provenance(self):
        # Audit metadata, deliberately separate from current_state features.
        relevant = lambda name: [r for r in self.archive.table(name, self.domain)
                                if r['source_session_id']==self.session_id and r['source_run_id'] in (None, self.run_id)]
        return dict(provenance=self.mode, evidence_domain=self.domain, phase2_build_id=PHASE2_BUILD,
                    session_id=self.session_id, run_id=self.run_id, run=deepcopy(self.run),
                    boundaries=relevant('boundary'), quality=relevant('run_quality'),
                    splits=relevant('split_metadata'), formal_evaluation=False,
                    chronology='PHASE2_ENCOUNTER_ORDER_NOT_PACKET_ID_SORT')

    def iter_evidence(self):
        """Audit stream, including pilots and unknown markers; not an algorithm state API."""
        for r in self.archive.table('attempt_evidence', self.domain):
            if r['source_session_id']==self.session_id and r['source_run_id']==self.run_id:
                yield dict(provenance=self.mode, record=r)

    def advance_boundary(self):
        if not self.boundary_pending:
            raise ValueError('No pending segment boundary')
        self.segment = self._windows[self.index]['segment_id']
        self._state.reset()
        return self.current_state()

    def step_observed(self, requested_action=None):
        base = dict(provenance=self.mode, session_id=self.session_id, run_id=self.run_id)
        if self.done:
            return dict(**base, status='END_OF_RUN', outcome=None, reward=None)
        if self.boundary_pending:
            return dict(**base, status='BOUNDARY', outcome=None, reward=None,
                        segment_before=self.segment, segment_after=self._windows[self.index]['segment_id'])
        w = self._windows[self.index]
        if requested_action is not None:
            action(requested_action)  # Strict ID validation, including bool rejection.
            if requested_action != w['config_id']:
                return dict(**base, status='UNSUPPORTED_COUNTERFACTUAL', requested_action=requested_action,
                            observed_action=w['config_id'], outcome=None, reward=None)
        before = self.current_state()
        cost = self.reward.cost(w['config_id'], self.mode)
        reward = self.reward.evaluate(w['pdr_observed'], cost['normalized_cost'], self.mode,
                                      censored=w['censored'], complete=w['complete'],
                                      unknown_intervals=w['unknown_interval_count'])
        rows = self.archive.attempts(w)
        self._state.observe(rows, w['window_id'])
        after = self._state.snapshot(w['config_id'])
        self.index += 1
        return deepcopy(dict(**base, status='OBSERVED_WINDOW', state_before=before, state_after=after,
                             action=action(w['config_id']), outcome=dict(provenance=self.mode, **w),
                             attempts=[dict(provenance=self.mode, **r) for r in rows], cost=cost, reward=reward))


class ObservedReplay(RecordedReplay):
    def __init__(self, archive, run_id, *, session_id=None, size=10, reward=None):
        super().__init__(archive, run_id, session_id=session_id, size=size, domain='HISTORICAL', reward=reward)
