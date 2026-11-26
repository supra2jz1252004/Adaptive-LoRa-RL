"""Past-only state, reset explicitly at every safe segment boundary."""
from copy import deepcopy
from statistics import mean, median
from . import STATE_VERSION, evidence_mode
from .actions import action


def summarize(rows):
    received = [r for r in rows if r['evidence_type'] == 'DIRECT_RECEIVED']
    burst = maximum = 0
    for row in rows:
        burst = 0 if row['evidence_type'] == 'DIRECT_RECEIVED' else burst + 1
        maximum = max(maximum, burst)
    result = dict(attempted_count=len(rows), received_count=len(received),
                  recent_pdr=len(received) / len(rows) if rows else None,
                  recent_loss_fraction=(len(rows)-len(received))/len(rows) if rows else None,
                  window_trailing_loss_burst=burst, recent_maximum_loss_burst=maximum)
    for key, short in [('rssi_dbm', 'rssi'), ('snr_db', 'snr')]:
        values = [r[key] for r in received if r.get(key) is not None]
        result[short] = dict(mean=mean(values) if values else None,
                             median=median(values) if values else None, minimum=min(values) if values else None,
                             count=len(values), missing=not values,
                             missing_fraction=1-len(values)/len(rows) if rows else None)
    return result


class StateBuilder:
    def __init__(self, mode):
        self.mode = evidence_mode(mode)
        self.reset()

    def reset(self):
        self.latest = summarize([])
        self.previous = None
        self.burst = 0
        self.last_rx_s = None
        self.age = None
        self.source_window_id = None

    def observe(self, rows, window_id, *, end_time_s=None):
        # Only the caller's completed step may supply rows here.
        if not rows or any(not r['is_attempt'] or r.get('quarantined', False) for r in rows):
            raise ValueError('State accepts admitted attempts only')
        self.previous = self.latest if self.source_window_id is not None else None
        self.latest = summarize(rows)
        for row in rows:
            if row['evidence_type'] == 'DIRECT_RECEIVED':
                self.burst = 0
                self.last_rx_s = row.get('time_s')
            else:
                if row.get('rssi_dbm') is not None or row.get('snr_db') is not None:
                    raise ValueError('Missed attempts cannot carry signal values')
                self.burst += 1
        self.age = (end_time_s-self.last_rx_s if end_time_s is not None and self.last_rx_s is not None else None)
        self.source_window_id = window_id

    def snapshot(self, current_action):
        trends = {}
        for key in ('recent_pdr', 'recent_loss_fraction'):
            a, b = self.latest[key], None if self.previous is None else self.previous[key]
            trends[key + '_delta'] = None if a is None or b is None else a-b
        for key in ('rssi', 'snr'):
            a, b = self.latest[key]['mean'], None if self.previous is None else self.previous[key]['mean']
            trends[key + '_mean_delta'] = None if a is None or b is None else a-b
        return deepcopy(dict(state_version=STATE_VERSION, provenance=self.mode,
                             source_window_id=self.source_window_id, **self.latest,
                             current_loss_burst=self.burst,
                             previous_pdr=None if self.previous is None else self.previous['recent_pdr'],
                             previous_loss_fraction=None if self.previous is None else self.previous['recent_loss_fraction'],
                             age_since_last_reception_s=self.age,
                             age_status='UNSUPPORTED_OR_NO_RECEPTION' if self.age is None else 'SIMULATED_CLOCK',
                             current_action=action(current_action) if current_action is not None else None,
                             trends=trends, reliability_confidence='NOT_ESTABLISHED'))
