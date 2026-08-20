# Dashboard (`docs/`)

The Merge City dashboard is a dependency-free static site served by GitHub
Pages.

- `index.html` — the whole frontend (vanilla JS + CSS, no build step).
- `assets/dashboard.json` — the only data file the page reads; re-rendered
  from the committed city data by `scripts/render.py` in the
  `validate-render` and `pages` workflows.

## How it works

The page never calls the GitHub API (so it is immune to rate limits and needs
no token): workflows project the state of the repository into
`dashboard.json`, and Pages serves both files. The page builds itself from
that JSON — stats cards, resource gauges, charts (canvas, hand-rolled), the
building and budget tables, laws, citizens, achievements, recent events,
active proposals, and the day-by-day timeline.

Open events also show **one-click response buttons** that prefill a
`proposals/NNNN-<slug>.json` file in GitHub's web editor via its
`/new/<branch>?filename=…&value=…` URL — the citizen only has to fill in
their own `proposed_by` and open the pull request. `404.html` redirects
unknown paths back to the city square.

`scripts/render.py` is deterministic: the dashboard is a pure function of
`data/city.json`, `data/history.json`, `data/events/index.json`,
`data/citizens.json`, `.github/voters.json`, and `proposals/`.

## Customizing for your fork

- Fork metadata (links, city name) comes from the committed data and the
  page URL — the footer links default to the page's own repository, so a
  fork's dashboard links back to the fork automatically.
- To change colors/layout, edit the CSS at the top of `index.html`.
- To change the charts/metrics, edit `STAT_DEFS` in `scripts/render.py` and
  the corresponding render code in `index.html`.

## Local preview

```bash
python3 scripts/render.py        # build docs/assets/dashboard.json
python3 -m http.server 8000 --directory docs
# open http://localhost:8000
```
