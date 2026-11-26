"""Offline, non-learning reference controllers. Phase 5 only."""
VERSION = '0.5.0'
FIXED_VERSION = '5.0'
RULE_VERSION = '5.0'
LADDER_VERSION = '5.0'
PROTOCOL_VERSION = '5.0'
METRIC_VERSION = '5.0'
CONFIG_VERSION = '5.0'
PAIRING_VERSION = '5.0'
PHASE4_BUILD = '908ddd4dc0c315fa6734c059'
PROVENANCE = 'SIMULATED'
NOTICE = 'NOT PHYSICAL MEASUREMENT'


def labels():
    return dict(provenance=PROVENANCE, notice=NOTICE, baseline_version=VERSION,
                fixed_version=FIXED_VERSION, rule_version=RULE_VERSION,
                ladder_version=LADDER_VERSION, protocol_version=PROTOCOL_VERSION,
                metric_schema=METRIC_VERSION, configuration_version=CONFIG_VERSION,
                simulator_version='4.0', reward_version='4.0', state_version='4.0',
                action_catalog_version='legacy72-v1')
