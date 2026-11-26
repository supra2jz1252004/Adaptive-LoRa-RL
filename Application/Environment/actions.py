"""Canonical identity comes from the unchanged legacy catalog."""
from dataclasses import asdict
from Application.Configuration_Control.catalog import (
    by_id, CATALOG, PROVISIONAL_CORE_IDS, PROVISIONAL_CONTRAST_IDS)
from . import ACTION_VERSION

SUBSETS = {
    'full72': tuple(c.config_id for c in CATALOG),
    'provisional_original24': PROVISIONAL_CORE_IDS + PROVISIONAL_CONTRAST_IDS,
    'provisional_bw_cr24': PROVISIONAL_CORE_IDS + (6, 9, 30, 33, 54, 57),
}


def action(identifier):
    config = by_id(identifier)
    return dict(catalog_version=ACTION_VERSION, catalog_id=config.config_id,
                coding_rate=f'4/{config.coding_rate_denominator}', **asdict(config))


def action_set(name='full72'):
    return dict(name=name, status='CANONICAL' if name == 'full72' else 'PROVISIONAL',
                final_rl_selection=False, actions=[action(i) for i in SUBSETS[name]])
