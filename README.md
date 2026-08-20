# 🏙️ Merge City

**A living, multiplayer city where laws are pull requests, debates are Issues,
elections are Discussions, and GitHub Actions runs the economy.**

Merge City is a persistent virtual city powered *entirely* by GitHub — no
external servers, no databases, no paid services. Citizens register through an
Issue, govern through pull requests, debate in Issues, vote with reactions,
and wake up each day to a new city state committed by a deterministic
simulation engine running in GitHub Actions.

> **Dashboard:** <https://ai-city-sandbox.github.io/Merge-City/>

---

## Table of contents

- [How it works](#how-it-works)
- [Quick start](#quick-start) — become a citizen in 5 minutes
- [One city day, end to end](#one-city-day-end-to-end)
- [City state & files](#city-state--files)
- [Architecture](#architecture)
- [Forking: found your own city](#forking-found-your-own-city)
- [Setup instructions](#setup-instructions) — Pages, Actions, Issues, Discussions
- [Winning, losing & recovery](#winning-losing--recovery)
- [Security model](#security-model)
- [Documentation map](#documentation-map)
- [Contributing](#contributing)

---

## How it works

| GitHub feature | Role in the city |
|---|---|
| **Issues** | Citizen registration, debates, random event announcements, emergencies |
| **Pull requests** | Laws, buildings, budgets, repeals, and event responses — every city change is proposed and merged as a PR |
| **Reactions** | Votes. 🎉 on the Roll Call issue = voter registration; 👍/👎 on a PR = your vote on a proposal |
| **Discussions** | Elections, campaigns, and long-form debate |
| **Actions** | The deterministic simulation engine, event generation, voter census, validation, dashboard rendering |
| **Pages** | The public [city dashboard](https://ai-city-sandbox.github.io/Merge-City/) |
| **Git history** | The database. Every simulation result is a commit; every change is transparent and reversible |

### 1. **Register** — submit a citizen registration Issue (or comment `/join` on the Roll Call issue), get approved, react 🎉. You are now a voter.
2. **Propose** — open a PR adding `proposals/NNNN-<slug>.json` (a law, building, budget, repeal, or event response). Open events show one-click prefill buttons on the dashboard.
3. **Debate & vote** — citizens discuss in Issues and vote 👍/👎 on the PR. Quorum is 3 citizen voters; 60% approval passes.
4. **Simulate** — once a day, GitHub Actions runs the deterministic engine: it applies merged proposals, ticks the economy (population, treasury, happiness, pollution, energy, food, housing, employment, services), rolls for a random event, and commits the new state.
5. **React** — events open Issues citizens can respond to with emergency proposals before a deadline.
6. **Repeat.** The city lives in the git history forever.

Every state change is a commit to `data/city.json`; every day is a row in
`data/history.json`; every event is announced as an Issue. Anyone can audit
exactly why the city looks the way it does: `git log -- data/`.

---

## Quick start

1. **Become a citizen.** Open a
   [Citizen Registration issue](../../issues/new?template=citizen-registration.yml).
2. **Register your vote.** Go to the
   [Roll Call issue](../../issues?q=label%3Aroll-call) and react 🎉.
3. **Propose something.** Copy
   [`proposals/examples/example-building.json`](proposals/examples/example-building.json)
   to `proposals/NNNN-my-first-house.json` and open a pull request.
4. **Watch the city tick.** The simulation runs once a day (UTC 06:00), or a
   maintainer can run it manually. Results appear on the
   [dashboard](https://ai-city-sandbox.github.io/Merge-City/) and in
   [`data/reports/`](data/reports/).

---

## One city day, end to end

Here is exactly what happens on **Day N**:

**06:00 UTC — `simulate.yml` fires.** The simulation workflow checks out the
repo, loads `data/city.json` (the committed state of day N−1), and runs
`python3 scripts/main.py run-day --commit`:

1. **Voter census** — the Roll Call issue's 🎉 reactions are read (via the
   `issues: read` scope of the workflow token) and unioned with
   `.github/voters.json`. Proposals by non-voters are skipped and reported.
2. **Proposals are applied** — every valid file in `proposals/` (buildings
   first, then laws, budgets, event responses) is applied against the
   treasury and city rules. Each is schema-validated; malformed or
   unauthorized proposals are skipped with a warning, never an error.
3. **The day ticks** — the deterministic engine computes income, taxes,
   maintenance, service costs, resource flows, unemployment, population
   drift, and happiness. The RNG seed is derived from the day number and the
   pre-day state, so the day is reproducible from the git history alone.
4. **A random event may strike** (45% chance) — storm, strike, boom, flu
   season, pollution crisis… The event is registered in
   `data/events/index.json` with its effects and response deadline.
5. **Validation** — the post-day state must pass the strict
   `engine/validate.py` invariants (bounds, non-negative buildings, budget
   cap, no duplicate law ids…). If it doesn't, nothing is committed.
6. **Commit & push** — `data/city.json` (day N), `data/history.json` (the
   day's snapshot), `data/events/index.json`, and `data/reports/day-NNNN.md`
   are committed with push-with-retry, so two simultaneous runs can never
   silently overwrite each other.

**Seconds later — `events.yml` fires** (triggered by the `data/events/index.json`
commit): it opens a GitHub Issue announcing the day's event, with its effects
and the deadline to respond, then links the issue number back into the index.

**Seconds later — `validate-render.yml` fires:** it re-validates the committed
state and renders `docs/assets/dashboard.json`, which the Pages site reads.

**During the day — citizens react.** Debates happen in Issues; citizens open
response PRs for events (e.g. `type: event_response` for storm repairs).
When they merge, the file sits in `proposals/` until the next simulation.

**Next simulation** — merged responses are applied (if before the deadline),
applied proposals are archived to `proposals/applied/`, and the city moves to
day N+1.

**Emergencies** — if the day's simulation crosses a threshold (debt,
bankruptcy, mass exodus, energy/food/housing/pollution crisis), the workflow
opens a 🚨 emergency Issue so citizens can propose recovery measures.

---

## City state & files

```
data/
├── city.json             ← THE city state (schema: .github/schemas/city-state.schema.json)
├── config.json           ← simulation tuning (event chance, seeds, history limits)
├── history.json          ← one snapshot per day (charts, timeline, audit trail)
├── citizens.json         ← the citizenship ledger (who joined when)
├── events/index.json     ← event registry (what happened, when, responses)
└── reports/              ← day-by-day Markdown reports
proposals/                ← pending proposals (merged PRs, applied next simulation)
proposals/applied/        ← archive of enacted proposals
proposals/examples/       ← copy these to submit (never simulated)
.github/voters.json       ← the committed voter census (synced from Roll Call 🎉s)
engine/                   ← deterministic simulation engine (pure Python, stdlib only)
scripts/                  ← workflow entry points (simulate, validate, render, census)
docs/                     ← GitHub Pages dashboard
```

The full state schema is documented in
[`.github/schemas/city-state.schema.json`](.github/schemas/city-state.schema.json)
and proposal formats in [`proposals/README.md`](proposals/README.md).

---

## Architecture

```
                   GitHub (repo)
┌────────────────────────────────────────────────────────────┐
│  Citizens ── Issues/Discussions/PRs ── (debate, propose)   │
│     │                                                      │
│  Reactions (🎉 👍 👎) ──→ .github/voters.json (census)      │
│     │                                                      │
│  GitHub Actions (scheduled, 06:00 UTC)                     │
│     ├─ simulate.yml ──→ scripts/main.py run-day            │
│     │       └─ engine/ (deterministic, pure Python)        │
│     ├─ events.yml ────→ event Issues                       │
│     ├─ validate-render.yml ─→ validation + dashboard.json  │
│     ├─ proposal-check.yml ─→ PR guard (schema + voters)    │
│     └─ vote-count.yml ───→ voter census commits            │
│     │                                                      │
│  data/ (JSON, version-controlled = the database)           │
│  docs/ ── GitHub Pages ──→ public dashboard                │
└────────────────────────────────────────────────────────────┘
```

**Determinism.** `engine/` never touches the clock, filesystem, or network.
The event RNG is seeded from the day number + pre-day state hash, so any
citizen can re-run `python3 scripts/main.py run-day --dry-run` at any commit
and reproduce exactly the next day. The only non-deterministic inputs are
*player actions* (merged proposals) and *GitHub timestamps* stored in reports.

**Why this is safe to run in Actions.** The engine is a pure function of the
committed files; workflows use minimal token permissions; every write goes
through validation + commit-with-retry. See [SECURITY.md](SECURITY.md).

---

## Forking: found your own city

Forking the repository creates an alternate city with its own laws, history,
and outcomes. Each fork:

- has its **own issues, voters, proposals, and random events** (the RNG is
  seeded from each fork's own state, so histories diverge immediately);
- can rename the city and rebalance the game by editing `data/city.json`,
  `data/config.json`, and `engine/catalog.py`;
- runs its own simulation on its own schedule.

**To found a city:**

1. Fork this repository (Settings → uncheck nothing; keep everything).
2. In your fork: **Settings → Pages → Source: GitHub Actions**.
3. **Actions → “City initialization” → Run workflow.** This validates the
   fork, applies labels, creates your Roll Call issue, and renders the
   dashboard.
4. Optionally edit `data/city.json` `name` to your city's name, then commit.
5. Enable scheduled workflows if you want a daily tick:
   **Settings → Actions → General → Workflow permissions** (Read and write),
   then **Actions → “City simulation” → Run workflow** to start, and confirm
   scheduled runs are enabled.
6. Share your Roll Call issue and let citizens register.

See [SETUP.md](SETUP.md) for the full walkthrough, including Discussions and
repository settings.

---

## Setup instructions

Full details in [SETUP.md](SETUP.md). The short version:

1. **Create a repo** from this code (template or fork).
2. **Enable Issues** — Settings → General → Features → Issues ✓ (on by default).
3. **Enable Discussions** — Settings → General → Features → Discussions ✓, so
   elections and campaigns have a home.
4. **Enable GitHub Pages** — Settings → Pages → Source: **GitHub Actions**.
5. **Enable Actions** — Actions tab → “I understand my workflows, go ahead and
   enable them”. Set **Workflow permissions → Read and write**.
6. **Run initialization** — Actions → City initialization → Run workflow.
7. **Run the first day** — Actions → City simulation → Run workflow.
8. (Optional, recommended) keep the daily schedule on; it is preconfigured
   (`0 6 * * *` UTC).

---

## Winning, losing & recovery

Merge City is an open-ended, *mostly cooperative* city-builder. The scoreboard
is the **Merge Score** on the dashboard (0–100, computed from happiness, food,
energy, services, pollution, employment, and population growth).

- **Golden age** — Merge Score ≥ 100: the city is a legend. Celebrate, and
  keep it there.
- **Thriving** — score rising and no emergencies.
- **Recovery** — an emergency is active; citizens can propose emergency
  measures (fast-tracked event responses).
- **Bankruptcy** — treasury below ₡−1,000. The city survives (debt is
  fictional — *someone* has to run it), but every law that costs money gets
  scrutinized, happiness suffers, and the recovery playbook is yours to write.
- **Collapse conditions to avoid** — happiness ≤ 10 for a week (mass exodus),
  population 1, or the community votes to archive the city.

There is deliberately no hard “game over”: a good comeback story is better
content than a dead repo. See [GOVERNANCE.md](GOVERNANCE.md#emergencies).

---

## Security model

- **Minimal workflow permissions** — every workflow declares exactly the
  scopes it needs (`contents: write` only for the simulation/census commits,
  `issues: read` for the voter census, `issues: write` only for creating
  event/emergency issues, Pages scopes only for deployment). No PATs, no
  third-party secrets, no external services.
- **Proposal-by-PR only** — city state changes require a merged PR; direct
  edits to `data/` never run the simulation and get overwritten by the
  next legitimate run. PRs that touch `data/` + `proposals/` fail checks.
- **Deterministic engine + strict validation** — a malformed proposal is
  skipped; an invalid simulated state aborts the run before any commit.
- **Race safety** — `concurrency` groups per workflow + commit-with-retry;
  the simulation is a pure function of the committed state, so a retry
  replays cleanly instead of merging two days.
- **Anti-spam** — only registered voters' proposals are applied; account
  age ≥ 7 days to register; per-day construction caps; effect clamps.
- **Reversibility** — everything is version-controlled; a bad law is a
  revert away (`git revert` + PR, or a repealing proposal).

The complete model is documented in [SECURITY.md](SECURITY.md), including
what each workflow can and cannot do and known limits (e.g. GitHub's
rate limits and the trust boundary of any hosted CI).

---

## Documentation map

| File | What it covers |
|---|---|
| [CITIZENS.md](CITIZENS.md) | Registration, approval, voting eligibility, revocation |
| [GOVERNANCE.md](GOVERNANCE.md) | City rules, proposal lifecycle, voting periods, quorum, thresholds, elections, emergencies |
| [ECONOMY.md](ECONOMY.md) | Treasury math, budgets, buildings, resources, population model, balance notes |
| [EVENTS.md](EVENTS.md) | The random event catalog and how to respond |
| [SETUP.md](SETUP.md) | Step-by-step setup: Pages, Actions, Issues, Discussions, forking |
| [SECURITY.md](SECURITY.md) | Workflow permissions, threat model, safeguards |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute (and how contribution = citizenship) |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community standards |
| [docs/README.md](docs/README.md) | Dashboard internals |
| [proposals/README.md](proposals/README.md) | Proposal file formats and templates |

---

## Contributing

Every contribution *is* the game. Fix the engine, improve the dashboard,
translate the docs, or — best of all — govern: propose a law, build a park,
balance the budget. See [CONTRIBUTING.md](CONTRIBUTING.md). All participants
follow the [Code of Conduct](CODE_OF_CONDUCT.md).

---

**License:** MIT — see [LICENSE](LICENSE). Fork it, found a city, and may
your pull requests be approved.
