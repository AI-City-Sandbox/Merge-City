"""End-to-end day simulation: event choice + proposals + one simulated day."""

from .apply import apply_proposal
from .event_choice import choose_event
from .events import make_event_record
from .sim import simulate_day
from .util import load_state_copy

_ORDER = {"building": 0, "law": 1, "repeal": 2, "budget": 3, "event_response": 4}


def run_day(day, pre_day_state, config, proposals=None, event_index=None):
    """Run a full city day and return (post_day_state, history_record).

    `pre_day_state` is not modified. Proposals are applied in a stable order
    (buildings, laws, budgets, then event responses); proposals that fail to
    apply are recorded on the history record under `errors` and skipped.

    `event_index` is the mutable events registry (data/events/index.json); the
    day's event is registered there before proposals are applied, so event
    responses can be validated against it.
    """
    proposals = sorted(proposals or [], key=lambda p: _ORDER.get(p.get("type"), 9))
    event_index = event_index if event_index is not None else {}
    event = choose_event(day, pre_day_state, config)

    state = load_state_copy(pre_day_state)
    state["day"] = day

    event_record = None
    if event:
        event_record = make_event_record(event, day)
        event_index[event_record["id"]] = event_record

    proposal_records = []
    for proposal in proposals:
        proposal["_day"] = day
        record, errors = apply_proposal(state, proposal, event_index, config)
        if errors:
            proposal_records.append({"file": proposal.get("_file", "unknown"), "errors": errors})
        elif record is not None:
            record["file"] = proposal.get("_file", "unknown")
            proposal_records.append(record)
        else:
            proposal_records.append({"file": proposal.get("_file", "unknown"), "errors": ["proposal produced no change"]})

    history = simulate_day(state, day, event=event, event_record_arg=event_record)
    history["proposals"] = proposal_records
    history["config"] = {
        "event_chance": config.get("event_chance", 0.45),
        "events_enabled": bool(config.get("events_enabled", True)),
    }
    return state, history
