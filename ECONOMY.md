# 💰 The Merge City economy

Everything below is implemented in `engine/sim.py`, `engine/catalog.py`, and
`engine/apply.py`. The numbers are tuned so a city with active citizens is
comfortable but never boring, and a neglected city slowly drifts toward
crisis.

## The daily tick (one simulated day)

In order:

1. **Resource flows.** Energy, food, and services stocks drift toward
   `supply − demand` (see below).
2. **Treasury.**
   ```
   gross income  = Σ building income × workforce utilization × budget multiplier × income mod
   maintenance   = Σ building upkeep × maintenance mod
   tax revenue   = 0.75 × population × (1 + tax_mod/100)
   public cost   = (0.5 × population + 0.02 × (100 − services) × population)
                   × (1 + services_mod/100)
   reserve       = 0.25 × surplus × reserve-budget-multiplier   (saved, not spent)
   treasury     += gross + taxes − maintenance − public cost − reserve
   ```
   *Workforce utilization* = `min(jobs, population) / jobs`: buildings only
   earn when citizens work them, so a ghost town cannot mint money.
   *Underserved cities cost more*: the further `services` is below 100, the
   higher the public bill — build hospitals, schools, libraries.
3. **Employment.** `jobs` = Σ building jobs; unemployment drifts toward a
   target based on the jobs-per-citizen ratio; employment = 100 − unemployment.
4. **Housing & population.** Housing capacity = Σ house capacity (10 per
   house). Population drifts toward it: people migrate in when there is
   housing, food, jobs, and happiness; they emigrate when overcrowded,
   hungry, jobless, or miserable. Growth is bounded at ±5/day and can never
   exceed housing capacity (the Founding Charter forbids homelessness), so
   **housing is the population cap**.
5. **Happiness.** Blends housing headroom, food, services, pollution,
   unemployment, and law effects; drifts 25% per day toward the blend.
6. **Event** (45% chance) — applies its effects (see EVENTS.md).
7. **Emergencies** are declared if thresholds are crossed (GOVERNANCE.md §5).

## Resource flows

```
per-capita use       = 0.05 + population/200     (energy & food, per citizen/day)
energy net           = 25 (imports) + Σ generation − Σ building use − per-capita × population
food net             = 25 (subsistence) + Σ farm output − per-capita × population
services net         = 25 (baseline) + Σ service buildings − population × (0.5 + population/250)
stocks drift 25%/day toward 60 + 3 × net, clamped 0–100
```

The +25 base is intentional: a new city survives its first days. As the city
grows, demand catches up — energy and food become binding constraints that
citizens must build for.

## Budget multipliers

| Category | Multiplies |
|---|---|
| `services` | public service cost and service effectiveness (+5% each per point) |
| `infrastructure` | building income (+5% per point) |
| `economy` | building income (+5% per point) |
| `culture` | building income (+5% per point) |
| `reserve` | 25% × multiplier of the day's surplus is saved (dampens swings) |

**Constitutional cap: category sum ≤ 5** (a city that funds everything funds
nothing). Set via `type: budget` proposals; the last budget proposal wins
(they replace the whole budget object).

## Buildings

| Building | Cost | Upkeep/day | Effects (per unit) |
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

Construction is capped at **3 units per building per day per proposal**, and
each proposal is charged to the treasury at application time. An unaffordable
proposal is deferred (it retries on later days) rather than rejected.

## Laws

`type: law` proposals add effects from this list, each clamped to ±25
(growth modifiers ±10):

`tax_mod`, `happiness_mod`, `pollution_mod`, `income_mod`, `maintenance_mod`,
`energy_mod`, `food_mod`, `housing_mod`, `population_mod`, `employment_mod`,
`services_mod`.

Modifiers from all active laws stack additively. What each key does:

| Key | Effect |
|---|---|
| `tax_mod` | scales tax revenue (per citizen) |
| `happiness_mod` | direct happiness adjustment |
| `pollution_mod` | scales the pollution equilibrium (negative = cleaner) |
| `income_mod` | scales building income |
| `maintenance_mod` | scales building upkeep |
| `energy_mod` / `food_mod` / `services_mod` | scale the net flow of that resource (efficiency) |
| `housing_mod` | scales housing capacity (zoning) |
| `population_mod` | scales migration pressure |
| `employment_mod` | scales the number of jobs buildings provide |

## Population model in detail

```
pressure   = (housing − population)/10
             + 0.02 × (food − 50)
             + 0.02 × (50 − unemployment)
             + 0.02 × (happiness − 50)
pressure  ×= (1 + population_mod/100)
growth     = clamp(round(pressure), −5, +5)
growth     = min(growth, housing − population)   # never above capacity
if population > housing: growth = min(growth, −1) # steady emigration
```

Event population shocks (flu −3%, immigration +2%, …) are applied after the
drift and respect the same cap.

## Balance targets (what the numbers aim for)

- A fresh city (day 0 state) earns roughly **+₡100/day** at its starting
  population — enough to afford a house every ~2 days.
- A **storm** costs ~₡300 plus a house and a road — about 3 days of surplus,
  and the housing loss costs population until homes are rebuilt.
- An unmanaged city at housing capacity runs **energy ≈ 50** and
  **services ≈ 30–40**; growing further requires investment.
- The **Merge Score** (dashboard) weights happiness, food, energy, services,
  clean air, and employment, with a population-growth multiplier.

## Modifying the economy (forks)

Edit `engine/catalog.py` (buildings, effect keys), `engine/events.py`
(event catalog), `data/config.json` (event chance/seed), and
`engine/sim.py` (formulas). Keep the engine deterministic and run
`python3 -m pytest tests/` — the tests assert the tuning's invariants.
