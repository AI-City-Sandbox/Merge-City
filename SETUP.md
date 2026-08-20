# 🛠️ Setup instructions

Deploying Merge City = creating a GitHub repository, enabling four GitHub
features, and running one workflow. No external servers, databases, or paid
services; no secrets to configure.

## 1. Create the repository

**Option A — fork this repo** (recommended): fork
[`AI-City-Sandbox/Merge-City`](https://github.com/AI-City-Sandbox/Merge-City).
Your fork becomes an alternate city with its own laws, history, and outcomes.

**Option B — template or push**: use “Use this template” (you lose nothing;
the game needs no git history of the original), or `git clone` + `git push`
to a fresh repository.

## 2. Enable the GitHub features

Repository → **Settings**:

| Feature | Where | Setting |
|---|---|---|
| Issues | General → Features | ✅ Issues (default on) |
| Discussions | General → Features | ✅ Discussions — home of elections and campaigns |
| GitHub Pages | Pages | **Source: GitHub Actions** (default branch `main`) |
| Actions | Actions tab | Enable workflows (“I understand my workflows…”) |
| Workflow permissions | Actions → General → Workflow permissions | **Read and write permissions** + allow Actions to create PRs |
| Scheduled workflows (forks) | Actions → General | (Forks disable schedules by default; the *City simulation* workflow is scheduled at 06:00 UTC.) |

> ⚠️ Fork nuance: on a **fork**, scheduled workflows are paused until you
> enable them (Settings → Actions → General → “Disable workflows” must be
> off). `workflow_dispatch` runs work immediately either way.

## 3. Run the initialization workflow

1. Go to the **Actions** tab.
2. Select **City initialization** → **Run workflow** → **Run workflow**.
3. Watch the run: it validates the repository data, applies the city's
   labels (`.github/labels.json`), creates the 🗳️ **Roll Call** issue, renders
   the dashboard, and commits the artifacts.

## 4. Run the first city day

1. Actions → **City simulation** → **Run workflow**.
2. The run simulates day 1, commits `data/city.json`, `data/history.json`,
   `data/events/index.json`, and the day report.
3. The **Event issues** workflow (triggered automatically) opens an Issue if
   day 1 had an event; **Validate & render** refreshes the dashboard.
4. Open the Pages URL (Actions → Deploy GitHub Pages → run → “pages build and
   deployment” → URL, or the `github-pages` environment link) — the dashboard
   shows day 1.

The daily schedule (06:00 UTC) takes it from there.

## 5. First citizens

1. Share the Roll Call issue link.
2. New citizens comment `/join` (or open a registration Issue); a maintainer
   approves and adds them to `data/citizens.json` via PR.
3. The citizen reacts 🎉 on the Roll Call issue → the census workflow commits
   `.github/voters.json` → they can propose and vote.

## 6. Optional customization (your fork, your city)

- **Rename the city**: edit `name` in `data/city.json` and the `REPO_URL`
  comment in `docs/index.html` (the pages workflow rebuilds the data file;
  the HTML has a fallback derived from the page location).
- **Rebalance the game**: `engine/catalog.py` (buildings), `engine/events.py`
  (events), `data/config.json` (event chance, history limits),
  `engine/sim.py` (formulas). Run `python3 -m pytest tests/` after changes.
- **Change the day schedule**: edit `cron` in
  `.github/workflows/simulate.yml` (UTC).
- **Discussions setup**: create the categories `🏛️ City Hall` (elections),
  `💬 Debates`, and `📣 Announcements` so the Discussion-based elections have
  a home.

## 7. Local development

```bash
git clone <your-repo> && cd <your-repo>
python3 -m pytest tests/                        # run the engine test suite
python3 scripts/main.py validate-all            # validate committed data
python3 scripts/main.py run-day --dry-run       # preview the next day without writing
python3 scripts/render.py --dry-run             # preview the dashboard payload
python3 -m http.server 8000 --directory docs    # preview the dashboard locally
```

The engine is stdlib-only — no `pip install` required.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Pages deploy fails: “not enabled” | Settings → Pages → Source: **GitHub Actions** |
| Simulation can't push | Settings → Actions → General → Workflow permissions → **Read and write** |
| No scheduled runs on a fork | Enable workflows + schedules in the fork's Actions settings |
| `validate-all` fails after manual edits | Read the error list — the validator prints the exact invariant broken |
| Event issues not appearing | They are created by the **Event issues** workflow after each simulation; check its run |

You now have a living city. Long may it merge.
