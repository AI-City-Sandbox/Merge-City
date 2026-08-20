"""Deterministic generation of the day's random event from a seed."""

import json

from . import events as events_module
from .util import rng_for


def choose_event(day, pre_day_state, config, _json=json):
    """Choose the event for `day` from the pre-day state.

    `config` is the parsed data/config.json; `_json` is injectable so tests
    can pin the JSON encoding behavior. Returns an event dict or None.
    """
    if not config.get("events_enabled", True):
        return None
    rng = rng_for(day, pre_day_state, config.get("event_seed_salt", "merge-city-events"))
    if rng.random() >= config.get("event_chance", 0.45):
        return None
    return events_module.draw_event(rng, pre_day_state)
