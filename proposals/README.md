# Proposals

Laws, buildings, budgets, and event responses are proposed as **pull requests**
that add one JSON file to this directory. Merging a proposal never changes the
city directly — the next city simulation applies every valid, merged proposal
and commits the new state.

```
proposals/
├── README.md               ← this file
├── 0001-two-more-houses.json
├── 0002-carbon-tax.json
└── examples/               ← reference files (never simulated, never scanned)
    ├── example-building.json
    ├── example-law.json
    ├── example-repeal.json
    ├── example-budget.json
    └── example-event-response.json
```

## Submitting a proposal

1. Pick the next available number: `0001`, `0002`, `0003`, … (check the highest
   numbered file already here).
2. Copy the right file from [`examples/`](examples/) and rename it
   `NNNN-<slug>.json` (slug: lowercase letters, digits, dashes).
3. Fill in `title`, `slug`, `proposed_by` (your GitHub login — **you must be a
   registered voter**, see [CITIZENS.md](../CITIZENS.md)).
4. Open a pull request that changes **only** the new proposal file. Link a
   debate issue if the proposal is contentious.
5. Citizens vote 👍 / 👎 on the PR. **Quorum: 3 citizen voters; adopted when
   👍 > 👎 and ≥ 60% of citizen votes are 👍** (see
   [GOVERNANCE.md](../GOVERNANCE.md#voting)).
6. Merge the PR. The next simulated day applies the proposal and moves the file
   to [`applied/`](applied/), keeping a permanent, auditable record.

## Proposal types

| `type` | Changes | One-time or lasting? |
|---|---|---|
| `building` | Build `units` (1–3) of a building, charged to the treasury | One-time (up to 3 units/day) |
| `law` | Adds a law/policy with effect modifiers (see below) | Lasting — active until repealed |
| `repeal` | Repeals a law by `law_id` (the id or slug from `data/city.json` → `laws`) | Lasting — the law stays in the record as `active: false` |
| `budget` | Sets the complete budget: all 5 categories, each 0–4, sum ≤ 5 | Lasting — the next budget proposal replaces it wholesale |
| `event_response` | Responds to a random event before its deadline | One-time — resolves the event |

### Effect modifiers (laws)

`tax_mod`, `happiness_mod`, `pollution_mod`, `income_mod`, `maintenance_mod`,
`energy_mod`, `food_mod`, `housing_mod`, `population_mod`, `employment_mod`,
`services_mod`. Values are clamped to ±25 (growth modifiers to ±10) by the
engine; explain the law in the PR description.

### Building catalog

| Building | Cost | Daily upkeep | Provides |
|---|---|---|---|
| 🏠 House | ₡200 | 2 | +10 housing, −1 energy |
| 🌾 Farm | ₡150 | 3 | +25 food, −2 energy, +2 jobs, +1 pollution |
| ☀️ Solar Plant | ₡500 | 4 | +30 energy, −2 pollution, +2 jobs |
| 🌬️ Wind Turbine | ₡350 | 3 | +20 energy, −1 pollution, +1 job |
| 🏭 Factory | ₡400 | 8 | +₡90 income, +8 jobs, +5 pollution, −6 energy |
| 🛒 Shop | ₡100 | 2 | +₡35 income, +3 jobs, −1 energy |
| 🌳 Park | ₡80 | 1 | −3 pollution, +4 happiness, +1 job |
| 🏥 Hospital | ₡600 | 10 | +10 services, +6 jobs |
| 🎓 School | ₡450 | 8 | +8 services, +5 jobs |
| 🚓 Police Station | ₡350 | 6 | +6 services, +4 jobs |
| 📚 Library | ₡250 | 3 | +5 services, +5 happiness |
| 🛣️ Road | ₡60 | 1 | +₡12 income, +2 pollution, +1 job |
| ♻️ Recycling Center | ₡300 | 5 | −6 pollution, +3 jobs |

Full economics in [ECONOMY.md](../ECONOMY.md).

## The fast path: prefill buttons on the dashboard

Open event cards on the [dashboard](https://ai-city-sandbox.github.io/Merge-City/)
show **one-click response buttons** while the response window is open. They
open GitHub's web editor with a complete `event_response` file pre-filled —
just set `proposed_by` to your login, commit on a branch, and open the PR.

## Automated checks

## Automated checks

The **Proposal checks** workflow validates the JSON schema and verifies that
`proposed_by` is in the voter census (Roll Call 🎉). The simulation itself
re-validates every file and simply skips invalid ones — a malformed proposal
can never corrupt the city.
