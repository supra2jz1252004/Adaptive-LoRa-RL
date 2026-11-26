"""Seeded Bernoulli link scenarios with successful-packet-only Gaussian signals."""
from dataclasses import dataclass, asdict
import random
from Application.Configuration_Control.catalog import by_id
from Application.Environment import SIMULATED, window_size
from Application.Environment.actions import action
from Application.Environment.reward import RewardModel, number
from Application.Environment.state import StateBuilder, summarize
from . import SIMULATOR_VERSION

# (baseline success probability, successful-packet RSSI mean dBm, SNR mean dB).
# Analyst-selected examples, NOT calibrated against any project/external data.
REGIMES = dict(STRONG=(.98, -65, 10), MODERATE=(.75, -98, 4),
               WEAK=(.40, -117, -5), VERY_WEAK=(.10, -126, -12),
               OUTAGE=(0.0, -140, -20), RECOVERY=(.90, -85, 7))
DEFAULT_SCHEDULE = tuple(name for name in REGIMES for _ in range(3))


@dataclass(frozen=True)
class SimAssumptions:
    sf_gain: float = .035
    power_db_gain: float = .006
    cr_denominator_gain: float = .02
    bw250_penalty: float = .04
    rssi_sigma_db: float = 3.0
    snr_sigma_db: float = 1.5
    minimum_attempt_interval_s: float = 2.0
    control_listen_s: float = .450

    def __post_init__(self):
        for key, value in asdict(self).items():
            number(value, 0, 100, key)


class SimulatedEnvironment:
    def __init__(self, *, seed=42, size=10, schedule=DEFAULT_SCHEDULE, assumptions=None, reward=None):
        if type(seed) is not int:
            raise ValueError('Seed must be an integer')
        if not schedule or any(name not in REGIMES for name in schedule):
            raise ValueError('Named nonempty scenario schedule required')
        self.seed, self.size, self.schedule = seed, window_size(size), tuple(schedule)
        self.assumptions = assumptions or SimAssumptions()
        self.reward = reward or RewardModel()
        self._state = StateBuilder(SIMULATED)
        self.reset()

    def reset(self):
        self.rng = random.Random(self.seed)
        self.index = self.packet_id = 0
        self.time_s = 0.0
        self.current_action = 1
        self._state.reset()
        return self.current_state()

    def current_state(self):
        return self._state.snapshot(self.current_action)

    def metadata(self):
        return dict(provenance=SIMULATED, simulator_version=SIMULATOR_VERSION, seed=self.seed,
                    window_size=self.size, schedule=self.schedule, regimes=REGIMES,
                    assumptions=asdict(self.assumptions), fitted=False, training_sessions=[],
                    success_rule='OUTAGE=0; otherwise clip(base + sf_gain*(SF-7) + power_db_gain*(dBm-10) + cr_denominator_gain*(CRden-5) - bw250_penalty*(BW==250), .01, .995)',
                    signal_rule='Successful only: independent Gaussian RSSI(mean + power-10, sigma), SNR(mean, sigma); clipped to parser ranges.',
                    interpretation='SIMULATED - NOT PHYSICAL MEASUREMENT; heuristic action response, no calibrated validity')

    def step(self, identifier):
        cfg = by_id(identifier)
        if self.index >= len(self.schedule):
            return dict(provenance=SIMULATED, status='END_OF_SCENARIO', outcome=None, reward=None)
        before = self.current_state()
        regime = self.schedule[self.index]
        base_p, rssi_mean, snr_mean = REGIMES[regime]
        a = self.assumptions
        probability = (0.0 if regime=='OUTAGE' else min(.995, max(.01,
                       base_p + a.sf_gain*(cfg.sf-7) + a.power_db_gain*(cfg.tx_power_dbm-10)
                       + a.cr_denominator_gain*(cfg.coding_rate_denominator-5)
                       - a.bw250_penalty*(cfg.bandwidth_khz==250))))
        cost = self.reward.cost(identifier, SIMULATED)
        period = max(a.minimum_attempt_interval_s, cost['airtime']['airtime_ms']/1000 + a.control_listen_s)
        rows = []
        for _ in range(self.size):
            self.packet_id += 1
            self.time_s += period
            received = self.rng.random() < probability
            rows.append(dict(provenance=SIMULATED, evidence_domain=SIMULATED,
                             record_id=f'sim_{self.seed}_{self.packet_id}', packet_id=self.packet_id,
                             config_id=identifier, time_s=self.time_s,
                             evidence_type='DIRECT_RECEIVED' if received else 'EXPLICIT_ATTEMPT_MISSED',
                             is_attempt=True, quarantined=False, regime=regime,
                             rssi_dbm=min(91., max(-164., self.rng.gauss(rssi_mean+cfg.tx_power_dbm-10, a.rssi_sigma_db))) if received else None,
                             snr_db=min(31.75, max(-32., self.rng.gauss(snr_mean, a.snr_sigma_db))) if received else None))
        stats = summarize(rows)
        window_id = f'sim_{self.seed}_window_{self.index+1}'
        outcome = dict(provenance=SIMULATED, window_id=window_id, target_attempts=self.size,
                       attempts=self.size, received=stats['received_count'], pdr_observed=stats['recent_pdr'],
                       mean_rssi=stats['rssi']['mean'], mean_snr=stats['snr']['mean'],
                       complete=True, censored=False, unknown_interval_count=0,
                       evidence_quality='SYNTHETIC_DEFINED_ATTEMPTS', regime=regime,
                       success_probability_assumption=probability)
        reward = self.reward.evaluate(stats['recent_pdr'], cost['normalized_cost'], SIMULATED,
                                      censored=False, complete=True)
        self._state.observe(rows, window_id, end_time_s=self.time_s)
        self.current_action = identifier
        self.index += 1
        return dict(provenance=SIMULATED, status='SIMULATED_WINDOW', state_before=before,
                    state_after=self.current_state(), action=action(identifier),
                    outcome=outcome, attempts=rows, cost=cost, reward=reward)
