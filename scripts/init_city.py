#!/usr/bin/env python3
"""One-time city initialization helpers (used by the init workflow).

  python3 scripts/init_city.py apply-labels       # create missing labels
  python3 scripts/init_city.py create-roll-call   # create/find the Roll Call issue
"""

import json
import os
import subprocess
import sys

from common import gh, load_json, repo_slug, repo_url

ROLL_CALL_TITLE = "🗳️ Roll Call — Citizen Registration & Voting"


def apply_labels():
    repo = repo_slug()
    labels = load_json(".github/labels.json", [])
    existing = gh("label", "list", "--repo", repo, "--json", "name")
    have = {item["name"] for item in json.loads(existing.stdout)}
    created = 0
    for label in labels:
        if label["name"] in have:
            continue
        gh("label", "create", label["name"], "--repo", repo,
           "--description", label.get("description", ""),
           "--color", label["color"])
        created += 1
        print(f"created label {label['name']}")
    print(f"{len(have)} label(s) already present; {created} created")


def create_roll_call():
    repo = repo_slug()
    result = gh("issue", "list", "--repo", repo, "--label", "roll-call",
                "--state", "all", "--json", "number", check=False)
    numbers = []
    if result.returncode == 0:
        numbers = [item["number"] for item in json.loads(result.stdout or "[]")]
    if numbers:
        number = min(numbers)
        print(f"Roll Call issue already exists: #{number}")
        return number

    base = f"{repo_url()}/blob/main"
    body = "\n".join([
        "Welcome to **Merge City**!",
        "",
        "Comment `/join` on this issue to register as a citizen. After a maintainer",
        "approves your comment, react with 🎉 to this issue to register your vote.",
        "",
        f"- Citizenship rules: [CITIZENS.md]({base}/CITIZENS.md)",
        f"- Voting rules: [GOVERNANCE.md]({base}/GOVERNANCE.md#voting)",
        f"- City rules: [GOVERNANCE.md]({base}/GOVERNANCE.md)",
        "",
        "> Merge City Bot keeps this issue's 🎉 reactions synced to `.github/voters.json`,",
        "> which is how voting eligibility is verified in workflows.",
    ])
    gh("issue", "create", "--repo", repo, "--title", ROLL_CALL_TITLE,
       "--label", "roll-call,voting", "--body", body)
    # find the number of the issue we just created
    result = gh("issue", "list", "--repo", repo, "--label", "roll-call",
                "--state", "all", "--json", "number")
    numbers = [item["number"] for item in json.loads(result.stdout)]
    print(f"created Roll Call issue #{min(numbers)}")
    return min(numbers)


def main(argv=None):
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    if args[0] == "apply-labels":
        apply_labels()
    elif args[0] == "create-roll-call":
        create_roll_call()
    else:
        raise SystemExit(f"unknown command {args[0]!r}")


if __name__ == "__main__":
    main()
