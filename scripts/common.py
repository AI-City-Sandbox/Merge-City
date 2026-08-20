"""Shared helpers for Merge City's workflow scripts.

These are plain functions (no side effects on import) so tests can import and
reuse them. All GitHub interaction goes through `gh` (the GitHub CLI
preinstalled on Actions runners) and is a no-op when it is unavailable, which
keeps local runs and tests hermetic.
"""

import json
import os
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CITY_PATH = DATA / "city.json"
CONFIG_PATH = DATA / "config.json"
HISTORY_PATH = DATA / "history.json"
EVENTS_INDEX_PATH = DATA / "events" / "index.json"
CITIZENS_PATH = DATA / "citizens.json"
VOTERS_PATH = ROOT / ".github" / "voters.json"
PROPOSALS_DIR = ROOT / "proposals"
ROLL_CALL_LABEL = "roll-call"


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp, path)


def load_state():
    state = load_json(CITY_PATH)
    if state is None:
        raise SystemExit(f"missing {CITY_PATH}; run the init workflow first")
    return state


def load_data():
    """Load every data file the simulation needs."""
    return {
        "state": load_state(),
        "config": load_json(CONFIG_PATH, {}),
        "history": load_json(HISTORY_PATH, []),
        "events_index": load_json(EVENTS_INDEX_PATH, {}),
        "citizens": load_json(CITIZENS_PATH, {}),
    }


def git(*args, check=True):
    return subprocess.run(
        ["git", "-C", str(ROOT)] + list(args),
        check=check, capture_output=True, text=True,
    )


def repo_slug():
    slug = os.environ.get("GITHUB_REPOSITORY")
    if slug:
        return slug
    remote = git("remote", "get-url", "origin", check=False).stdout.strip()
    if remote.startswith("git@github.com:"):
        remote = remote[len("git@github.com:"):]
    elif remote.startswith("https://github.com/"):
        remote = remote[len("https://github.com/"):]
    if remote.endswith(".git"):
        remote = remote[:-4]
    return remote or "unknown/unknown"


def repo_url():
    return f"https://github.com/{repo_slug()}"


def gh_available():
    return subprocess.run(["gh", "--version"], capture_output=True).returncode == 0


def gh(*args, input_text=None, check=True, env=None):
    """Run `gh`. Returns the CompletedProcess."""
    run_env = dict(os.environ)
    if env:
        run_env.update(env)
    return subprocess.run(
        ["gh"] + list(args),
        input=input_text, capture_output=True, text=True, check=check, env=run_env,
    )


def api_get(path):
    """GET a GitHub REST API path with the workflow token. Returns (status, json)."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None, None
    request = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "merge-city",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, None
    except Exception:
        return None, None


def roll_call_issue_number():
    """Find the Roll Call issue (labeled `roll-call`) via the GitHub API."""
    if not gh_available():
        return None
    result = gh("issue", "list", "--repo", repo_slug(), "--label", ROLL_CALL_LABEL,
                "--state", "all", "--json", "number", check=False)
    if result.returncode != 0:
        return None
    try:
        numbers = [item["number"] for item in json.loads(result.stdout)]
    except (json.JSONDecodeError, KeyError):
        return None
    return min(numbers) if numbers else None


def fetch_roll_call_voters():
    """Voters = citizens with a 🎉 reaction on the Roll Call issue.

    Returns (voters, used_api). When the API is unreachable (e.g. local runs)
    the last committed snapshot in .github/voters.json is used.
    """
    issue_number = roll_call_issue_number()
    voters = set()
    used_api = False
    if issue_number is not None:
        page = 1
        while page <= 10:
            status, data = api_get(
                f"/repos/{repo_slug()}/issues/{issue_number}/reactions?per_page=100&page={page}"
            )
            if status != 200 or not data:
                break
            used_api = True
            for reaction in data:
                if reaction.get("content") == "hooray" and reaction.get("user", {}).get("login"):
                    voters.add(reaction["user"]["login"])
            if len(data) < 100:
                break
            page += 1
    snapshot = set(load_json(VOTERS_PATH, {}).get("voters", []))
    # Citizenship is never revoked by a recount: union with the snapshot.
    return sorted(voters | snapshot), used_api


def valid_proposals(directory=PROPOSALS_DIR, voters=None):
    """Load all proposals/*.json, returning (valid, invalid).

    Invalid files (bad JSON, schema violations, or authors who are not
    voters) are skipped by the simulation and reported so the day's report
    can warn citizens — but the simulation itself only runs valid files.
    """
    valid, invalid = [], []
    if not os.path.isdir(directory):
        return valid, invalid
    for path in sorted(os.listdir(directory)):
        if not path.endswith(".json"):
            continue
        full = os.path.join(directory, path)
        try:
            with open(full, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (json.JSONDecodeError, OSError) as error:
            invalid.append({"file": path, "errors": [f"could not read JSON: {error}"]})
            continue
        data["_file"] = path
        try:
            from scripts import schemas
            schemas.validate(data, load_json(ROOT / ".github" / "schemas" / "proposal.schema.json"))
        except schemas.SchemaError as error:
            invalid.append({"file": path, "errors": [error.message if hasattr(error, "message") else str(error)]})
            continue
        author = data.get("proposed_by")
        if not author:
            invalid.append({"file": path, "errors": ["proposed_by is required"]})
            continue
        if voters is not None and author not in voters:
            invalid.append({
                "file": path,
                "errors": [f"{author} is not a registered voter — join via the Roll Call issue "
                           "(see CITIZENS.md) and add \"proposed_by\" as your GitHub login"],
            })
            continue
        valid.append(data)
    return valid, invalid
