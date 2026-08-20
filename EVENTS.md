# 🎲 Random events

Every simulated day, the city rolls for an event (45% base chance,
configurable in `data/config.json`). Events are drawn deterministically from
a seed derived from the day number and the pre-day state, so a day's event
can always be reproduced from the git history.

## The catalog

| Event | Weight | Major | Conditions | Effects |
|---|---|---|---|---|
| Clear Skies | 10 | — | — | happiness +2 |
| Tourists Arrive | 6 | — | — | +₡250, happiness +2, pollution +2 |
| Economic Boom | 5 | — | — | +₡600, happiness +3 |
| Recession | 5 | — | — | −₡400, happiness −4 |
| 🌩️ Storm | 7 | ✅ | — | −₡300, happiness −4, **destroys 1 road + 1 house** |
| Heat Wave | 5 | — | — | −₡100, happiness −3, pollution +5, energy −10 |
| Infrastructure Failure | 4 | ✅ | — | −₡250, happiness −5, pollution +4, energy −20 |
| General Strike | 5 | — | — | income −50% for the day, happiness −3 |
| Housing Shortage | 6 | — | housing gap ≤ 2 | happiness −6, population −5 |
| Pollution Crisis | 6 | ✅ | pollution > 60 | pollution +8, happiness −6 |
| Flu Season | 4 | ✅ | population > 60 | population −3%, happiness −5 |
| Immigration Wave | 5 | — | housing gap > 15 | population +2%, −₡50, happiness −2 |
| City Festival | 5 | — | — | −₡150, happiness +5 |
| Tech Breakthrough | 3 | — | — | +₡150, happiness +4, pollution −3 |
| Drought | 5 | — | — | −₡150, happiness −3, pollution +2, food −15 |
| Election Season | 3 | — | population > 50 | −₡50, happiness +2 — candidates campaign in Discussions, voters react 🎉 (GOVERNANCE.md §3.3) |
| Volunteer Day | 4 | — | — | −₡100, happiness +3, pollution −4, services +4 |
| 🔥 Refinery Fire | 3 | ✅ | pollution > 40 | −₡300, happiness −5, pollution +14 |

Weights are relative; conditioned events only enter the pool when their
condition holds. If the city has no roads or houses left when a storm hits,
it pays ₡400 in emergency costs instead of losing buildings.

## Responding to events

Major events carry a **response window of 2 days**. When the simulation
records the event, the `events.yml` workflow opens an Issue announcing it,
its effects, and the deadline.

To respond, a citizen opens a PR adding `proposals/NNNN-<slug>.json`:

```json
{
  "type": "event_response",
  "title": "Emergency repairs after the storm",
  "slug": "storm-emergency-repairs",
  "proposed_by": "your-login",
  "event_id": "day-12-storm",
  "response": "repair",
  "cost": 250
}
```

Available responses per event:

| Event | Response | Cost | Outcome |
|---|---|---|---|
| Storm | `repair` | ₡250 | restores the lost house and road, happiness +2 |
| Pollution Crisis | `clean_up` | ₡400 | pollution −10, happiness +2 |
| Flu Season | `clinics` | ₡300 | happiness +3 |
| Refinery Fire | `extinguish` | ₡350 | pollution −8, happiness +2 |

The next simulation applies the response (validating the event id, the
deadline, and the treasury). The event is then marked `resolved` in
`data/events/index.json` and its Issue shows the outcome. If no response is
adopted before the deadline, the city simply endures the aftermath.

> Responses are the city's panic button — but the permanent answer to storms
> is housing stock, to pollution it's parks and recycling, and to flu it's
> hospitals. Buildings fix the *causes*; responses fix the *day*.

## Adding your own events (forks)

Add entries to `EVENTS` in `engine/events.py`. Fields: `id`, `title`,
`flavor`, `weight`, optional `major`, optional `conditions` (`["lt"/"lte"/"gt"/"gte", value]`
on any stat — including `_housing_gap`), `effects` (keys from
`EVENT_EFFECT_KEYS` in `engine/catalog.py`), and optional `responses`
(`id`, `title`, `cost`, effects, optional `repair: true` to rebuild damaged
buildings). Run the tests; they enumerate the catalog and assert effect keys.
