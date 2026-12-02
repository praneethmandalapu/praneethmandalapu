"""Public GitHub data for the live panels, via one GraphQL call.

Token: GITHUB_TOKEN (Actions) or GH_TOKEN, else `gh auth token` locally.
Only public, owned, non-fork repos are read. Set LIVE_CACHE=/path.json to
reuse a saved response while iterating on the drawings.
"""
import json
import os
import subprocess
from pathlib import Path

import requests

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name isPrivate pushedAt
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
        defaultBranchRef { target { ... on Commit {
          history(first: 1) { nodes { messageHeadline committedDate } }
        } } }
      }
    }
  }
}"""


def token():
    for k in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True,
                          check=True).stdout.strip()


def fetch(login):
    cache = os.environ.get("LIVE_CACHE")
    if cache and Path(cache).exists():
        return json.loads(Path(cache).read_text())
    r = requests.post("https://api.github.com/graphql", timeout=30,
                      headers={"Authorization": f"bearer {token()}"},
                      json={"query": QUERY, "variables": {"login": login}})
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    data = body["data"]["user"]
    if cache:
        Path(cache).write_text(json.dumps(data))
    return data


def days(data):
    """Flat list of calendar days, oldest first, with week (column) index."""
    out = []
    weeks = data["contributionsCollection"]["contributionCalendar"]["weeks"]
    for c, w in enumerate(weeks):
        for d in w["contributionDays"]:
            out.append({"date": d["date"], "col": c, "row": d["weekday"],
                        "count": d["contributionCount"], "level": d["contributionLevel"]})
    return out
