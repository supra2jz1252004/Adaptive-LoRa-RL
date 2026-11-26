"""Explicit modeled cost and conservative reward admission; no measured-energy claim."""
from dataclasses import dataclass, asdict
import math
from Application.Configuration_Control.catalog import CATALOG, by_id
from Application.PHY.airtime import Phy, calculate
from Application.PHY.cost import nominal_current, transmit_energy, rf_output_mw
from . import REWARD_VERSION, evidence_mode


def number(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Invalid ' + name)


@dataclass(frozen=True)
class RewardConfig:
    target: float = .90
    shortfall_multiplier: float = 4.0
    payload_bytes: int = 32
    airtime_weight: float = 1.0
    energy_weight: float = 0.0
    switching_weight: float = 0.0

    def __post_init__(self):
        number(self.target, 1e-12, 1, 'target')
        number(self.shortfall_multiplier, 0, 1000, 'shortfall multiplier')
        for name in ('airtime_weight', 'energy_weight', 'switching_weight'):
            number(getattr(self, name), 0, 1, name)
        if not math.isclose(self.airtime_weight + self.energy_weight + self.switching_weight, 1, abs_tol=1e-12):
            raise ValueError('Cost weights must sum to one')
        calculate(Phy.catalog(CATALOG[0]), self.payload_bytes)


class RewardModel:
    def __init__(self, config=None):
        self.config = config or RewardConfig()
        # Frozen physics/catalog bounds, never fitted to historical or held-out rows.
        self.airtime_max_s = max(float(calculate(Phy.catalog(c), self.config.payload_bytes).total_s) for c in CATALOG)
        self.energy_max_j = self.airtime_max_s * 3.3 * .090

    def metadata(self):
        return dict(reward_version=REWARD_VERSION, **asdict(self.config),
                    normalization=dict(airtime_max_s=self.airtime_max_s, energy_max_j=self.energy_max_j,
                                       switching='EXPLICIT_NORMALIZED_INPUT_OR_UNKNOWN',
                                       source='FIXED_72_CATALOG_PHASE3_MODEL_NOT_DATA_FITTED'),
                    payload_assumption='FIXED_BYTES_SCENARIO_NOT_CAPTURED_HISTORICAL_PAYLOAD',
                    admission='COMPLETE_UNCENSORED_DEFINED_OUTCOMES_ONLY',
                    reliability_confidence='NOT_ESTABLISHED_BY_SCALAR_REWARD')

    def cost(self, identifier, mode, *, switching_normalized=None):
        evidence_mode(mode)
        if switching_normalized is not None:
            number(switching_normalized, 0, 1, 'switching cost')
        cfg = by_id(identifier)
        airtime = calculate(Phy.catalog(cfg), self.config.payload_bytes)
        current = nominal_current(cfg)
        energy = transmit_energy(airtime.total_s, current)
        components = dict(airtime=float(airtime.total_s) / self.airtime_max_s,
                          energy=None if energy is None else energy / self.energy_max_j,
                          switching=switching_normalized)
        weights = dict(airtime=self.config.airtime_weight, energy=self.config.energy_weight,
                       switching=self.config.switching_weight)
        unknown = [key for key in components if weights[key] > 0 and components[key] is None]
        total = None if unknown else sum(weights[k] * (components[k] or 0) for k in components)
        if total is not None:
            total = min(1.0, max(0.0, total))
        return dict(provenance=mode, catalog_id=identifier, payload_bytes=self.config.payload_bytes,
                    airtime=airtime.as_dict(), configured_rf_output_mw=rf_output_mw(cfg.tx_power_dbm),
                    estimated_radio_tx_energy_j=energy,
                    current_assumption=None if current is None else asdict(current),
                    energy_classification='UNKNOWN' if current is None else current.classification,
                    switching_classification='UNKNOWN' if switching_normalized is None else 'EXPLICIT_HYPOTHETICAL_INPUT',
                    components=components, weights=weights, normalized_cost=total,
                    unknown_required_components=unknown, configuration=self.metadata())

    def evaluate(self, pdr, cost, mode, *, censored, complete, unknown_intervals=0):
        evidence_mode(mode)
        if type(censored) is not bool or type(complete) is not bool:
            raise ValueError('Censoring and completeness must be explicit booleans')
        if type(unknown_intervals) is not int or unknown_intervals < 0:
            raise ValueError('Invalid unknown interval count')
        if pdr is not None:
            number(pdr, 0, 1, 'PDR')
        if cost is not None:
            number(cost, 0, 1, 'cost')
        reason = ('CENSORED_OR_UNKNOWN' if censored or unknown_intervals or pdr is None else
                  'PARTIAL_WINDOW' if not complete else 'UNKNOWN_COST' if cost is None else 'DEFINED')
        value = None
        if reason == 'DEFINED':
            value = (1 - cost if pdr >= self.config.target else
                     -1 - self.config.shortfall_multiplier * ((self.config.target - pdr) / self.config.target) - cost)
        return dict(provenance=mode, reward_version=REWARD_VERSION, value=value, status=reason,
                    pdr_input=pdr, cost_input=cost, censored=censored, complete=complete,
                    unknown_interval_count=unknown_intervals, target=self.config.target,
                    reliability_confidence='NOT_ESTABLISHED')
