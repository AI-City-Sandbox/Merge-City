# 📜 Governance — the rules of Merge City

> The constitution of Merge City is this document, the repository code, and
> the git history. Amendments are proposed like any other law.

## 1. Sovereignty

1.1. The city state is `data/city.json`. It is changed **only** by the
simulation workflows. Human edits to `data/` are never simulated and are
overwritten by the next legitimate run.

1.2. Every change to the city is a merged pull request or a simulation
commit — transparent, version-controlled, and reversible.

## 2. Proposal lifecycle

2.1. Citizens propose laws, buildings, budgets, and event responses by
opening a PR that adds **exactly one** file to `proposals/`, following
[proposals/README.md](proposals/README.md).

2.2. A PR may not change any other file (the proposal-check workflow enforces
schema validity; reviewers enforce the one-file rule).

2.3. **Debate** happens in Issues (label `debate`) and on the PR thread.
The vote is on the PR.

2.4. **Voting period**: minimum 3 days, maximum 14 days after the proposal is
opened. Maintainers may fast-track trivial fixes (typos, docs) without a vote.

2.5. **Quorum**: at least **3 citizen votes** (👍 + 👎 from distinct citizens).

2.6. **Approval threshold**: 👍 > 👎 **and** 👍 ≥ 60% of citizen votes.
A tie or < 60% approval = rejected; the PR is closed without merging.

2.7. A maintainer merges an approved PR after the voting period. Merging
**does not change the city** — the next simulation applies the proposal.

2.8. Merged proposals are applied on the next simulated day (oldest-numbered
first, buildings before laws before budgets before event responses). Applied
files are archived to `proposals/applied/`.

2.9. Proposals that fail to apply (e.g. empty treasury, expired event
window, over-budget budget) are skipped that day and retried on later days
until they apply or a maintainer reverts them.

## 3. Voting

3.1. Voter eligibility = a 🎉 reaction on the Roll Call issue, synced to
`.github/voters.json` by the census workflow. See [CITIZENS.md](CITIZENS.md).

3.2. One account = one vote, guaranteed by GitHub reactions (you cannot
react twice with the same account). Duplicate votes are impossible by
construction; sock-puppet votes are fraud and grounds for revocation.

3.3. **Elections** run as GitHub Discussions. Every 30 simulated days a
maintainer opens an “Election — Day N” Discussion; citizens nominate
themselves in comments and voters react 🎉 on the candidate's comment. The
candidate with the most 🎉s when the Discussion closes becomes **Mayor** —
an honorary, non-privileged title recorded in `data/city.json` (a law PR is
not needed for honorary roles).

3.4. Vote tallies are public: reactions are visible to everyone, and the
census commits are in the history.

## 4. Laws and repeal

4.1. Laws are `type: law` proposals. Each law has effects from the allowed
list (`proposals/README.md`), clamped by the engine to ±25 (growth modifiers
±10). The engine assigns a deterministic id `law-<slug>`.

4.2. Laws are active until repealed. **Repeal** = a `type: repeal` proposal
with the `law_id` (the id or slug from `data/city.json` → `laws`). When it is
adopted, the simulation marks the law `active: false` — the law stays in the
record as constitutional history, and its effects stop applying.

4.3. Budgets are `type: budget` proposals. Categories: services,
infrastructure, economy, culture, reserve, each 0–4. **Constitutional cap:
the sum may not exceed 5** (enforced in validation *and* in the engine).

## 5. Emergencies

5.1. The simulation declares emergencies when thresholds are crossed:

| Emergency | Trigger |
|---|---|
| `DEBT` | treasury < 0 |
| `BANKRUPTCY` | treasury < −1,000 |
| `MASS_EXODUS` | happiness ≤ 10 |
| `ENERGY_CRISIS` | energy ≤ 10 |
| `FOOD_CRISIS` | food ≤ 10 |
| `HOUSING_CRISIS` | population > housing capacity |
| `POLLUTION_CRISIS` | pollution ≥ 90 |

5.2. Emergencies are announced as 🚨 Issues. During an emergency,
`event_response` proposals are fast-tracked (no voting-period minimum) and
any citizen may propose emergency funding via a budget PR.

5.3. Recovery is a comeback story: the simulation continues; emergencies
clear automatically when the stats recover.

## 6. Maintainers

6.1. Maintainers merge approved proposals, moderate debates, run manual
simulation days when needed, and handle registration.

6.2. Maintainer powers are procedural, not economic: they cannot mint coins,
edit the state directly (nothing they do bypasses the deterministic engine),
or create voters. Every maintainer action is visible in the public history.

## 7. Amending the constitution

This document is a law like any other: propose an amendment as a
`type: law` PR (changing only the docs), vote per §2.5–2.6, merge. The
history of this file *is* the constitutional history.
