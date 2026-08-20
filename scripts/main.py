#!/usr/bin/env python3
"""Merge City workflow entry point.

Subcommands
-----------
run-day                 Simulate the next city day, write data files, render
                        data/reports/latest.md, and announce emergencies.
                        (scheduled simulate workflow, and workflow_dispatch)
create-event-issues     Create GitHub Issues for events that don't have one.
                        (events workflow, on pushes to data/events/index.json)
check-proposals         Validate proposals + voter eligibility on a pull request.
count-votes             Rebuild .github/voters.json from Roll Call reactions.
validate-all            Validate city.json, history.json and the events index.

Every write is committed with git so the state stays transparent and
reversible; commits use push-with-retry to stay race-free in busy cities.
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import (
    DATA, EVENTS_INDEX_PATH, HISTORY_PATH, PROPOSALS_DIR, ROOT, VOTERS_PATH,
    fetch_roll_call_voters, gh, gh_available, git, load_data, load_json,
    repo_slug, repo_url, save_json, valid_proposals,
)
from engine import run_day as engine_run_day
from engine import events as events_module
from engine import validate as engine_validate
from engine.util import ENGINE_VERSION

PROPOSAL_SCHEMA = ROOT / ".github" / "schemas" / "proposal.schema.json"
CITY_SCHEMA = ROOT / ".github" / "schemas" / "city-state.schema.json"


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _git_changed():
    result = git("status", "--porcelain", check=False)
    return bool(result.stdout.strip())


def commit_and_push(paths, message):
    """Commit the given paths and push with retry (races are replayed, not merged)."""
    git("add", "--", *paths)
    if not _git_changed():
        return False
    git("config", "user.name", "Merge City Bot")
    git("config", "user.email", "merge-city-bot@users.noreply.github.com")
    git("commit", "-m", message)
    for attempt in range(5):
        result = git("push", "origin", "HEAD", check=False)
        if result.returncode == 0:
            return True
        git("pull", "--rebase", "--autostash", check=False)
        time.sleep(2)
    raise SystemExit("push failed after 5 attempts")


def _delta(history, prior_record, key):
    try:
        current = history["snapshot"]["stats"][key]
        prior = prior_record["snapshot"]["stats"][key]
    except (KeyError, TypeError):
        return "—"
    change = round(current - prior, 1)
    return f"{change:+g}"


def compose_report(day, history, prior_record, invalid_proposals, state, treasury_delta):
    """Markdown day report (committed to data/reports/latest.md)."""
    stats = state["stats"]
    lines = [
        f"# 📊 Merge City — Day {day}",
        "",
        f"*Simulated {utcnow()} by Merge City Bot (engine v{ENGINE_VERSION}).*",
        "",
        "## City status",
        "",
        f"| Statistic | Value | Change |",
        f"|---|---|---|",
        f"| Population | {stats['population']} | {_delta(history, prior_record, 'population')} |",
        f"| Treasury | ₡{stats['treasury']} | ₡{treasury_delta:+d} |",
        f"| Happiness | {round(stats['happiness'])} | {_delta(history, prior_record, 'happiness')} |",
        f"| Pollution | {round(stats['pollution'])} | {_delta(history, prior_record, 'pollution')} |",
        f"| Employment | {round(stats['employment'])}% | — |",
        f"| Unemployment | {round(stats['unemployment'])}% | — |",
        "",
        "| Resource | Level |",
        "|---|---|",
        f"| ⚡ Energy | {round(stats['energy'])} |",
        f"| 🌾 Food | {round(stats['food'])} |",
        f"| 🏠 Housing | {stats['housing']} capacity |",
        f"| 🏥 Services | {round(stats['services'])} |",
        f"| 💼 Jobs | {stats['jobs']} |",
        "",
        "## Today's event",
        "",
    ]
    event = history.get("event")
    if event:
        issue = f" ([issue #{event['issue']}]({repo_url()}/issues/{event['issue']}))" if event.get("issue") else ""
        lines += [
            f"### {event['title']}{issue}",
            "",
            event["flavor"],
            "",
            f"**Effects:** {events_module.render_effects(event.get('effects'))}",
        ]
    else:
        lines.append("A quiet day — no event.")
    lines.append("")
    lines.append("## Proposals enacted")
    lines.append("")
    if history.get("proposals"):
        for record in history["proposals"]:
            if "errors" in record:
                continue
            lines.append(f"- **{record.get('type')}**: {json.dumps(record, sort_keys=True)}")
    else:
        lines.append("None.")
    if invalid_proposals:
        lines.append("")
        lines.append("## ⚠️ Rejected proposals (not simulated)")
        lines.append("")
        for item in invalid_proposals:
            lines.append(f"- `{item['file']}`: {'; '.join(item['errors'])}")
    if history.get("emergencies"):
        lines.append("")
        lines.append("## 🚨 Emergencies")
        lines.append("")
        for emergency in history["emergencies"]:
            lines.append(f"- {emergency}")
    return "\n".join(lines) + "\n"


def announce_emergencies(day, emergencies):
    """Create a GitHub Issue for emergencies (when gh + token are available)."""
    if not emergencies or not gh_available() or not os.environ.get("GITHUB_TOKEN"):
        return
    body = (
        f"# 🚨 Emergency — Day {day}\n\n"
        + "\n".join(f"- **{name}**" for name in emergencies)
        + "\n\nCitizens may propose emergency measures through pull requests. "
          "See GOVERNANCE.md#emergencies."
    )
    result = gh("issue", "create", "--repo", repo_slug(),
                "--title", f"🚨 Emergency — Day {day}",
                "--label", "emergency", "--body", body, check=False)
    print(result.stdout or result.stderr)


def cmd_run_day(args):
    data = load_data()
    state, config, history, events_index, citizens = (
        data["state"], data["config"], data["history"], data["events_index"], data["citizens"],
    )
    voters, used_api = fetch_roll_call_voters()
    valid, invalid = valid_proposals(PROPOSALS_DIR, voters=voters)
    day = state["day"] + 1

    post_day, record = engine_run_day.run_day(day, state, config, proposals=valid, event_index=events_index)

    errors = engine_validate.validate_state(post_day)
    if errors:
        raise SystemExit("simulation produced an invalid state:\n" + "\n".join(errors))

    post_day["day"] = day
    post_day["last_simulated"] = utcnow()
    post_day["version"] = ENGINE_VERSION

    prior_record = history[-1] if history else None
    history.append(record)
    history = history[-int(config.get("max_history_days", 120)):]
    if len(events_index) > int(config.get("max_events", 90)):
        trimmed = sorted(events_index.values(), key=lambda r: r.get("day", 0))[-int(config.get("max_events", 90)):]
        events_index = {r["id"]: r for r in trimmed}

    treasury_delta = record.get("treasury_delta", 0)
    report = compose_report(day, record, prior_record, invalid, post_day, treasury_delta)

    if args.dry_run:
        print(report)
        print(f"[dry-run] would write city.json (day {day}), history.json, events/index.json, reports/latest.md")
        return 0

    save_json(DATA / "city.json", post_day)
    save_json(HISTORY_PATH, history)
    save_json(EVENTS_INDEX_PATH, events_index)
    (DATA / "reports").mkdir(parents=True, exist_ok=True)
    (DATA / "reports" / "latest.md").write_text(report, encoding="utf-8")
    (DATA / "reports" / f"day-{day:04d}.md").write_text(report, encoding="utf-8")

    # Archive applied proposals so they cannot be re-applied tomorrow.
    applied = (PROPOSALS_DIR / "applied")
    applied.mkdir(parents=True, exist_ok=True)
    moved = []
    for item in record.get("proposals", []):
        if "errors" in item or "file" not in item:
            continue
        source = PROPOSALS_DIR / item["file"]
        if source.exists():
            os.replace(source, applied / item["file"])
            moved.append(item["file"])
    if moved:
        print(f"archived applied proposals: {', '.join(moved)}")

    if args.commit:
        commit_and_push(
            ["data/"],
            f"[simulate] Day {day}: {record['event']['title'] if record.get('event') else 'quiet day'}",
        )
    print(report)
    if record.get("emergencies"):
        announce_emergencies(day, record["emergencies"])
    if not used_api:
        print("⚠️ Roll Call voters could not be refreshed from the API; using the last snapshot.")
    return 0


def cmd_create_event_issues(args):
    data = load_data()
    state, events_index = data["state"], data["events_index"]
    today = state.get("day", 0)
    created = 0
    for record in events_index.values():
        if record.get("issue") or record.get("day") != today:
            continue
        body = events_module.render_event_body(record, state, repo_url())
        if args.dry_run:
            print(f"[dry-run] would create issue: {record['title']} (day {today})")
            continue
        if not gh_available():
            raise SystemExit("gh is required to create event issues")
        labels = "event" if not record.get("major") else "event,major-event"
        result = gh("issue", "create", "--repo", repo_slug(),
                    "--title", f"🎲 {record['title']} — Day {today}",
                    "--label", labels, "--body", body)
        number = None
        match = re.search(r"/issues/(\d+)\s*$", (result.stdout or "").strip())
        if match:
            number = int(match.group(1))
        if not number:
            raise SystemExit(f"could not create issue: {result.stdout}\n{result.stderr}")
        record["issue"] = number
        created += 1
    if created and not args.dry_run:
        save_json(EVENTS_INDEX_PATH, events_index)
        commit_and_push(["data/events/index.json"], f"[events] link issue #{record.get('issue')} for day {today}")
    print(f"created {created} event issue(s)")
    return 0


def cmd_check_proposals(args):
    voters, used_api = fetch_roll_call_voters()
    from scripts import schemas
    schema = load_json(PROPOSAL_SCHEMA)
    changed = git("diff", "--name-only", "origin/main...HEAD", check=False).stdout.split()
    proposals = [name for name in changed
                 if re.match(r"^proposals/\d{4}-[a-z0-9-]+\.json$", name)]
    failures = []
    for path in proposals:
        data = load_json(ROOT / path)
        if data is None:
            failures.append(f"{path}: not valid JSON")
            continue
        try:
            schemas.validate(data, schema)
        except schemas.SchemaError as error:
            failures.append(f"{path}: {error}")
            continue
        author = data.get("proposed_by")
        if not author:
            failures.append(f"{path}: proposed_by is required")
        elif author not in voters:
            failures.append(
                f"{path}: {author} is not a registered voter. Comment on the Roll Call issue to register "
                f"(see CITIZENS.md) and make sure proposed_by is your GitHub login."
            )
    if failures:
        print("## ❌ Proposal checks failed")
        for failure in failures:
            print(f"- {failure}")
        raise SystemExit(1)
    print(f"✅ {len(proposals)} proposal file(s) valid; voters refreshed: {used_api}")
    return 0


def cmd_count_votes(args):
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if event_path and os.path.exists(event_path):
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        labels = [label.get("name") for label in (event.get("issue") or {}).get("labels", [])]
        if event.get("issue") and "roll-call" not in labels:
            print("comment is not on the Roll Call issue; nothing to count")
            return 0
    voters, used_api = fetch_roll_call_voters()
    snapshot = {"updated": utcnow(), "voters": voters}
    if args.dry_run:
        print(json.dumps(snapshot, indent=2))
        return 0
    save_json(VOTERS_PATH, snapshot)
    if args.commit:
        commit_and_push([str(VOTERS_PATH)], f"[census] {len(voters)} registered voter(s)")
    print(f"voters.json updated: {len(voters)} voter(s) (api={used_api})")
    return 0


def cmd_validate_all(args):
    from scripts import schemas
    failures = []
    state = load_json(DATA / "city.json")
    schema = load_json(CITY_SCHEMA)
    if state is not None:
        try:
            schemas.validate(state, schema)
        except schemas.SchemaError as error:
            failures.append(f"data/city.json: {error}")
        failures.extend(engine_validate.validate_state(state))
    else:
        failures.append("data/city.json: missing")
    history = load_json(HISTORY_PATH, [])
    failures.extend(engine_validate.validate_history(history))
    events_index = load_json(EVENTS_INDEX_PATH, {})
    failures.extend(engine_validate.validate_events_index(events_index))
    valid, invalid = valid_proposals(PROPOSALS_DIR)
    failures.extend(f"{item['file']}: {'; '.join(item['errors'])}" for item in invalid)
    if failures:
        print("## ❌ Validation failed")
        for failure in failures:
            print(f"- {failure}")
        raise SystemExit(1)
    print("✅ city.json, history.json, events/index.json and proposals/ are valid")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name, handler in (
        ("run-day", cmd_run_day), ("create-event-issues", cmd_create_event_issues),
        ("check-proposals", cmd_check_proposals), ("count-votes", cmd_count_votes),
        ("validate-all", cmd_validate_all),
    ):
        sub = subparsers.add_parser(name)
        sub.add_argument("--dry-run", action="store_true", help="print what would happen without writing")
        if name == "run-day":
            sub.add_argument("--commit", action="store_true", help="commit and push the new data")
        if name == "count-votes":
            sub.add_argument("--commit", action="store_true", help="commit and push voters.json")
        sub.set_defaults(handler=handler)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
