# Contributing to Merge City

In Merge City, contributing *is* playing. There are two ways to contribute:

## 1. As a citizen (gameplay)

- **Register** (see [CITIZENS.md](CITIZENS.md)) and vote 🎉 on the Roll Call.
- **Propose** laws, buildings, budgets, and event responses via PRs
  ([proposals/README.md](proposals/README.md)).
- **Debate** in Issues, **campaign** in Discussions, **respond** to events.

## 2. As a builder (the code)

- **Engine**: `engine/` is pure, deterministic, stdlib-only Python. Keep it
  that way — no network, no clock, no filesystem, no third-party imports.
- **Scripts**: `scripts/` is the glue between the engine and GitHub (the
  `gh` CLI + REST). Keep local runs possible without GitHub credentials.
- **Dashboard**: `docs/` is a static site that reads
  `docs/assets/dashboard.json`. Keep it dependency-free; the JSON is
  rendered by `scripts/render.py`.
- **Workflows**: `.github/workflows/` — keep permissions minimal and read
  [SECURITY.md](SECURITY.md) first. Workflow changes are sensitive: open a
  debate issue for anything beyond a bug fix.

## Ground rules

1. **Never commit files under `data/` by hand.** The simulation owns them.
   (Exceptions: `data/citizens.json` ledger updates via PR, and fork
   founders customizing their initial `data/city.json`.)
2. **One proposal per PR**, one file per proposal.
3. **Determinism is sacred.** If you touch the engine, make sure the same
   inputs still produce the same outputs, and add tests.
4. **Tests first for balance changes.** The test suite
   (`python3 -m pytest tests/`) asserts the economic invariants. If you
   rebalance, update the tests deliberately, not by deleting them.
5. **Be kind.** See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Development loop

```bash
python3 -m pytest tests/                        # fast, no network
python3 scripts/main.py run-day --dry-run       # preview the next day
python3 scripts/main.py validate-all            # validate all data files
python3 -m http.server 8000 --directory docs    # preview the dashboard
```

Submit a PR with a clear description. For gameplay changes, remember the
proposal checklist in the PR template; for code changes, CI validation plus
maintainer review applies.
