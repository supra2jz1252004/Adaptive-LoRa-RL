from dataclasses import dataclass


@dataclass(frozen=True)
class RadioConfig:
    sf: int
    bandwidth_khz: int
    coding_rate_denominator: int
    tx_power_dbm: int

    def __post_init__(self):
        if any(type(v) is not int for v in self.as_tuple()):
            raise ValueError('Radio parameters must be integers')
        if not (7 <= self.sf <= 12 and self.bandwidth_khz in (125, 250)
                and self.coding_rate_denominator in (5, 7) and self.tx_power_dbm in (10, 14, 17)):
            raise ValueError('Tuple is outside the 72 legacy configurations')

    def as_tuple(self):
        return (self.sf, self.bandwidth_khz, self.coding_rate_denominator, self.tx_power_dbm)

    @property
    def config_id(self):
        return (1 + 12 * (self.sf - 7) + 6 * (self.bandwidth_khz == 250)
                + 3 * (self.coding_rate_denominator == 7) + (10, 14, 17).index(self.tx_power_dbm))

    @property
    def ldro_review_required(self):
        return (self.sf, self.bandwidth_khz) in {(11, 125), (12, 250)}


CATALOG = tuple(RadioConfig(sf, bw, cr, power) for sf in range(7, 13)
                for bw in (125, 250) for cr in (5, 7) for power in (10, 14, 17))
PROVISIONAL_CORE_IDS = tuple(c.config_id for c in CATALOG if c.bandwidth_khz == 125 and c.coding_rate_denominator == 5)
PROVISIONAL_CONTRAST_IDS = (9, 18, 33, 42, 66, 69)
ACTION_SPACE_STATUS = 'PROVISIONAL_REQUIRES_EXPERIMENTAL_PARETO_REVIEW'


def by_id(index):
    if type(index) is not int or not 1 <= index <= 72:
        raise ValueError('Configuration ID must be an integer in 1..72')
    return CATALOG[index - 1]
