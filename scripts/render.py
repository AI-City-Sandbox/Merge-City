#!/usr/bin/env python3
"""Render data/dashboard.json from the committed data files.

The dashboard frontend (docs/index.html) only ever reads this JSON file, so
the site needs no backend at all: GitHub Pages serves static assets and
workflows keep the JSON fresh after every commit. This keeps the dashboard
immune to rate limits and lets the page work from any fork untouched.

Outputs:
  docs/assets/dashboard.json   everything the frontend needs
  data/reports/index.json      per-day summaries (for the timeline)
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import (
    DATA, EVENTS_INDEX_PATH, HISTORY_PATH, PROPOSALS_DIR, ROOT,
    load_json, save_json,
)

OUT_PATH = ROOT / "docs" / "assets" / "dashboard.json"
REPORTS_INDEX = DATA / "reports" / "index.json"

STAT_DEFS = [
    ("population", "Population", "👥", "people"),
    ("treasury", "Treasury", "💰", "₡"),
    ("happiness", "Happiness", "😊", "/100"),
    ("pollution", "Pollution", "🏭", "/100"),
    ("energy", "Energy", "⚡", "/100"),
    ("food", "Food", "🌾", "/100"),
    ("housing", "Housing", "🏠", "capacity"),
    ("employment", "Employment", "💼", "%"),
    ("services", "Public services", "🏥", "/100"),
]

BUILDING_META = {
    "house": ("House", "🏠"), "farm": ("Farm", "🌾"), "solar_plant": ("Solar Plant", "☀️"),
    "wind_turbine": ("Wind Turbine", "🌬️"), "factory": ("Factory", "🏭"), "shop": ("Shop", "🛒"),
    "park": ("Park", "🌳"), "hospital": ("Hospital", "🏥"), "school": ("School", "🎓"),
    "police_station": ("Police Station", "🚓"), "library": ("Library", "📚"),
    "road": ("Road", "🛣️"), "recycling_center": ("Recycling Center", "♻️"),
}


def series(history, key, days):
    values = []
    index = {record["day"]: record for record in history}
    for day in range(max(0, days - 89), days + 1):
        record = index.get(day)
        values.append({"day": day, "value": record["snapshot"]["stats"][key] if record else None})
    return values


def trend(history, key):
    values = [record["snapshot"]["stats"][key] for record in history if key in record.get("snapshot", {}).get("stats", {})]
    if len(values) < 2:
        return "flat"
    change = values[-1] - values[-2]
    if change > 0.5:
        return "up"
    if change < -0.5:
        return "down"
    return "flat"


def score(state):
    """The Merge Score: 0-120; 100+ = golden age.

    A weighted blend of happiness, food, energy, services, clean air, and
    employment (0-100), multiplied by a population-growth bonus.
    """
    stats = state["stats"]
    if stats["treasury"] < 0:
        return 0
    parts = (
        0.25 * stats["happiness"] +
        0.2 * stats["food"] +
        0.2 * stats["energy"] +
        0.15 * stats["services"] +
        0.1 * (100 - stats["pollution"]) +
        0.1 * stats["employment"]
    )
    growth = 1 + min(50, stats["population"]) / 250
    return min(120, round(parts * growth))


def achievements(state, events_index, score_value):
    """City achievements, computed from the committed data (display only)."""
    stats = state["stats"]
    earned = [{"id": "founding", "emoji": "🏛️", "label": "Founding Charter",
               "desc": "The city is founded"}]
    candidates = [
        ("metropolis", "🏙️", "Metropolis", "population ≥ 100", stats["population"] >= 100),
        ("fort_knox", "💰", "Fort Knox", "treasury ≥ ₡10,000", stats["treasury"] >= 10000),
        ("green_city", "🌿", "Green City", "pollution ≤ 10 with ≥ 30 citizens",
         stats["pollution"] <= 10 and stats["population"] >= 30),
        ("well_served", "🏥", "Well Served", "public services ≥ 90", stats["services"] >= 90),
        ("powered_up", "⚡", "Powered Up", "energy ≥ 90", stats["energy"] >= 90),
        ("happy_town", "😊", "Happy Town", "happiness ≥ 80", stats["happiness"] >= 80),
        ("eventful", "🎲", "Eventful", "5+ random events recorded", len(events_index) >= 5),
        ("golden_age", "🏆", "Golden Age", "Merge Score ≥ 100", score_value >= 100),
    ]
    for ident, emoji, label, desc, condition in candidates:
        if condition:
            earned.append({"id": ident, "emoji": emoji, "label": label, "desc": desc})
    return earned


def next_proposal_number(proposals_dir):
    """The next available proposals/NNNN- number."""
    highest = 0
    try:
        for entry in proposals_dir.iterdir():
            match = re.match(r"^(\d{4})-", entry.name)
            if match:
                highest = max(highest, int(match.group(1)))
    except OSError:
        pass
    return highest + 1


def render():
    state = load_json(DATA / "city.json", {})
    config = load_json(DATA / "config.json", {})
    history = load_json(HISTORY_PATH, [])
    events_index = load_json(EVENTS_INDEX_PATH, {})
    citizens = load_json(DATA / "citizens.json", {})
    voters = load_json(ROOT / ".github" / "voters.json", {})
    stats = state.get("stats", {})
    days = state.get("day", 0)
    merge_score = score(state)

    events = sorted(events_index.values(), key=lambda record: record.get("day", 0), reverse=True)[:20]
    timeline = sorted(history, key=lambda record: record.get("day", 0))[-60:]
    emergencies = history[-1].get("emergencies", []) if history else []

    building_rows = []
    for building, count in sorted((state.get("buildings") or {}).items()):
        name, emoji = BUILDING_META.get(building, (building, "🏗️"))
        building_rows.append({"key": building, "name": name, "emoji": emoji, "count": count})

    citizen_rows = [
        {"login": login, "joined_day": entry.get("joined_day"), "status": entry.get("status", "citizen")}
        for login, entry in sorted((citizens or {}).items(), key=lambda item: item[1].get("joined_day", 0))
    ]

    proposals_out = []
    try:
        proposal_paths = [path for path in PROPOSALS_DIR.iterdir() if path.suffix == ".json"]
    except OSError:
        proposal_paths = []
    for path in sorted(proposal_paths, key=lambda p: p.name):
        data = load_json(path, {})
        if data:
            data["file"] = path.name
            proposals_out.append(data)

    dashboard = {
        "rendered_at": _utcnow(),
        "meta": {
            "name": state.get("name", "Merge City"),
            "day": days,
            "citizens": len(citizens),
            "voters": len(voters.get("voters", [])),
            "merge_score": merge_score,
            "last_simulated": state.get("last_simulated"),
            "engine_version": state.get("version"),
            "config": config,
            "emergencies": emergencies,
            "achievements": achievements(state, events_index, merge_score),
            "next_proposal_number": next_proposal_number(PROPOSALS_DIR),
        },
        "stats": [
            {"key": key, "label": label, "emoji": emoji, "unit": unit, "value": stats.get(key, 0),
             "trend": trend(history, key) if key != "treasury" else "flat"}
            for key, label, emoji, unit in STAT_DEFS
        ],
        "resources": {
            "energy": {"value": stats.get("energy", 0), "trend": trend(history, "energy")},
            "food": {"value": stats.get("food", 0), "trend": trend(history, "food")},
            "housing": {"value": stats.get("housing", 0), "trend": trend(history, "housing")},
            "services": {"value": stats.get("services", 0), "trend": trend(history, "services")},
        },
        "buildings": building_rows,
        "budget": stats.get("budget", {}),
        "laws": state.get("laws", []),
        "citizens": citizen_rows,
        "events": [{
            "id": record.get("id"), "day": record.get("day"), "title": record.get("title"),
            "flavor": record.get("flavor"), "major": record.get("major"),
            "issue": record.get("issue"), "resolved": record.get("resolved"),
            "effects": record.get("effects", {}), "damage": record.get("damage", {}),
            "responses": record.get("responses"),
            "respond_by_day": record.get("respond_by_day"),
        } for record in events],
        "proposals": proposals_out,
        "history": {
            "population": series(history, "population", days),
            "treasury": series(history, "treasury", days),
            "happiness": series(history, "happiness", days),
            "pollution": series(history, "pollution", days),
            "energy": series(history, "energy", days),
            "food": series(history, "food", days),
        },
        "timeline": [{
            "day": record.get("day"),
            "treasury": record.get("snapshot", {}).get("stats", {}).get("treasury"),
            "population": record.get("snapshot", {}).get("stats", {}).get("population"),
            "happiness": record.get("snapshot", {}).get("stats", {}).get("happiness"),
            "event": record.get("event", {}).get("title") if record.get("event") else None,
            "emergencies": record.get("emergencies", []),
            "treasury_delta": record.get("treasury_delta"),
        } for record in timeline],
    }
    return dashboard


def _utcnow():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")



def main(argv=None):
    args = argv or sys.argv[1:]
    dashboard = render()
    if args and args[0] == "--dry-run":
        print(json.dumps(dashboard, indent=2))
        return 0
    save_json(OUT_PATH, dashboard)

    # Per-day summaries keep a browsable timeline even as history.json rotates.
    history = load_json(HISTORY_PATH, [])
    summaries = load_json(REPORTS_INDEX, [])
    known = {item["day"] for item in summaries}
    for record in history:
        if record["day"] in known:
            continue
        summaries.append({
            "day": record["day"],
            "event": record["event"]["title"] if record.get("event") else None,
            "emergencies": record.get("emergencies", []),
            "treasury": record.get("snapshot", {}).get("stats", {}).get("treasury"),
            "population": record.get("snapshot", {}).get("stats", {}).get("population"),
        })
    save_json(REPORTS_INDEX, sorted(summaries, key=lambda item: item["day"]))
    print(f"rendered {OUT_PATH} and {REPORTS_INDEX} (day {dashboard['meta']['day']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
