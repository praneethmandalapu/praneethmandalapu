"""Rebuild the live panels in generated/ from public GitHub data.

    python -m scripts.build_live

Runs daily in .github/workflows/live.yml. Locally it uses `gh auth token`.
"""
from pathlib import Path

import yaml

from scripts import build_planner, build_telemetry
from scripts.kit import github

ROOT = Path(__file__).resolve().parents[1]


def main():
    facts = yaml.safe_load((ROOT / "data/facts.yml").read_text())
    login = facts["person"]["links"]["github"].rstrip("/").split("/")[-1]
    data = github.fetch(login)
    days = github.days(data)
    out = ROOT / "generated"
    out.mkdir(exist_ok=True)
    build_telemetry.build(data, days, out)
    build_planner.build(days, out)


if __name__ == "__main__":
    main()
