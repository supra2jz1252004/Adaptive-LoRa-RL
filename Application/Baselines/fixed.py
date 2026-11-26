"""Frozen fixed action. Selection protocol lives outside the controller."""
from dataclasses import dataclass
from Application.Configuration_Control.catalog import by_id
from . import FIXED_VERSION


@dataclass(frozen=True)
class Decision:
    previous_action: int
    next_action: int
    reason: str
    bad_streak: int = 0
    good_streak: int = 0
    dwell_completed: int = 0
    good_attempts: int = 0

    @property
    def changed(self):
        return self.previous_action != self.next_action


@dataclass(frozen=True)
class FixedController:
    action_id: int
    name: str = ''
    version: str = FIXED_VERSION

    def __post_init__(self):
        by_id(self.action_id)
        if not self.name:
            object.__setattr__(self, 'name', f'FIXED_ID_{self.action_id}')

    def reset(self):
        return self.action_id

    def choose(self):
        return self.action_id

    def observe(self, closed):
        return Decision(self.action_id, self.action_id, 'FIXED')
