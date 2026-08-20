"""Shared helpers for the simulation engine."""

import hashlib
import json
import random
from copy import deepcopy

ENGINE_VERSION = "1.0.0"


def clamp(value, low=0, high=100):
    """Clamp a number into [low, high]."""
    return max(low, min(high, value))


def drift(current, target, rate):
    """Move `current` toward `target` by `rate` fraction of the gap."""
    return current + (target - current) * rate


# Volatile fields that must not influence the RNG: timestamps and metadata.
_VOLATILE_KEYS = {"last_simulated", "created", "version", "name", "founded"}


def _canonical(state):
    return {key: value for key, value in state.items() if key not in _VOLATILE_KEYS}


def seed_for(day, state, salt):
    """Derive a deterministic RNG seed from a day, the pre-day state, and a salt.

    Volatile metadata (timestamps, names) is excluded so the event draw
    depends only on gameplay state.
    """
    digest = json.dumps(_canonical(state), sort_keys=True).encode("utf-8")
    token = f"{day}:{digest}:{salt}".encode("utf-8")
    return int(hashlib.sha256(token).hexdigest()[:16], 16)


def rng_for(day, state, salt):
    """A seeded `random.Random` for a given day and pre-day state."""
    return random.Random(seed_for(day, state, salt))


def strip_transient(state):
    """Remove transient (`_`-prefixed) fields the engine uses mid-simulation.

    These fields exist only inside a simulation run (e.g. cached production
    figures) and must never be committed to data/city.json.
    """
    state["stats"] = {k: v for k, v in state["stats"].items() if not k.startswith("_")}
    return state


def load_state_copy(state):
    return deepcopy(state)
