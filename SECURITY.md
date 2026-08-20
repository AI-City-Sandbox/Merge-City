# 🔐 Security & trust model

Merge City runs entirely on GitHub with no external services, no database,
and no secrets beyond the built-in `GITHUB_TOKEN`. This document explains
what the automation can do, what it cannot, and the safeguards.

## Workflow permissions (principle of least privilege)

| Workflow | Triggers | Permissions | Why |
|---|---|---|---|
| `init.yml` | manual | `contents: write`, `issues: write` | labels + Roll Call issue + one dashboard commit |
| `simulate.yml` | schedule, manual | `contents: write`, `issues: write` | commit the new day; read 🎉 census; open emergency issues |
| `events.yml` | push to `data/events/index.json` | `contents: write`, `issues: write` | create event issues, link them back |
| `validate-render.yml` | push to data/proposals/engine paths | `contents: write` | validate + commit `dashboard.json` |
| `proposal-check.yml` | PR touching `proposals/` | `contents: read`, `issues: read` | schema + voter eligibility checks (no writes) |
| `vote-count.yml` | comments, schedule | `contents: write`, `issues: read` | sync `.github/voters.json` |
| `pages.yml` | push to `docs/` | `contents: read` + `pages: write`, `id-token: write` (github-pages env) | standard Pages deployment |

No workflow uses `pull-requests: write`, `actions: write`, `deployments`,
org/admin scopes, or any PAT. The event/emergency issues are created with the
same scoped token; nothing else calls the API except census reads (issues
read) and issue creation (issues write).

## Threat model & safeguards

### Malicious or sloppy PRs
- PRs are **never applied at merge time**. Only the simulation applies
  `proposals/*.json`, and only for files that pass schema validation and whose
  `proposed_by` is a registered voter matching the PR author.
- PRs that also touch `data/` cannot change the city: the simulation ignores
  human edits and overwrites `data/` with its own computed state.
- Effect values are clamped (±25; growth modifiers ±10); construction is
  capped at 3 units/building/day; budget sums are capped at 5. A merged PR
  can only produce a bounded, reviewable change.
- The proposal-check workflow fails PRs from non-voters, catching bad actors
  before humans even look.

### Race conditions
- The simulation is a **pure function of committed files**; a lost push is
  replayed via pull-rebase-retry (`scripts/common.py::commit_and_push`), so
  concurrent runs cannot merge two different days.
- Per-workflow `concurrency` groups prevent two simulations or two censuses
  from interleaving; `cancel-in-progress: false` on the simulation so a day
  is never half-applied.
- Applied proposals are moved to `proposals/applied/` in the same commit, so
  a proposal can never be applied twice.

### Invalid state
- `engine/validate.py` enforces invariants (stat bounds, non-negative
  integer buildings, budget cap, unique law ids, day integrity, history
  uniqueness). The simulation aborts **before committing** if the post-day
  state fails validation; the `validate-render` workflow re-validates after
  every data push.
- The deterministic engine (fixed RNG seeds, no clock/network access) makes
  every state transition reproducible: `python3 scripts/main.py run-day
  --dry-run` at any commit replays the next day.

### Spam & sybils
- Registration requires a ≥ 7-day-old account and maintainer approval.
- One account = one vote (GitHub reactions are unique per account), and
  only the Roll Call 🎉 census counts — sock-puppet reactions are visible
  and revocable (CITIZENS.md).
- Repeated invalid proposals are skipped and *reported*, never applied, and
  GitHub's own abuse limits backstop the automation.

### Trust boundaries (be honest about them)
- A malicious **maintainer** could edit `.github/voters.json` or merge bad
  PRs. Maintainers are procedural stewards; the audit trail (git history)
  makes abuse visible and reversible. Treat maintainer status like any
  open-source project's commit bit.
- A malicious **workflow change** to `main` could escalate permissions. This
  is inherent to Actions-based systems; mitigate with branch protection
  (require PRs + reviews for `main`), CODEOWNERS on `.github/workflows/`, and
  keeping the `contents` scope (GitHub recommends *not* granting
  `pull-requests: write` to untrusted PRs — Merge City never does).
- **Rate limits**: the census and issue creation make a handful of API calls
  per day, far below GitHub's limits. The dashboard reads only committed
  JSON, so the site itself is rate-limit-immune.
- Forks run their own automation against their own repos; nothing in a fork
  can touch the upstream city.

## Recommended repository settings

- Branch protection on `main`: require a PR, require status checks
  (`Proposal checks`), and (optional) require 1 review.
- CODEOWNERS: `/.github/workflows/ @your-maintainers`.
- Actions → General: workflows need **read/write** permission (for the
  simulation's commits); “Allow GitHub Actions to create and approve PRs”
  optional.
- Keep scheduled workflows enabled only if you want the daily tick.
