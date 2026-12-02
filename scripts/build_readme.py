"""Write README.md from data/facts.yml so every claim has one source.

Hand-written prose lives in this file; facts (roles, numbers, links) come
from facts.yml. Re-run after editing either: python -m scripts.build_readme
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
F = yaml.safe_load((ROOT / "data/facts.yml").read_text())


def todo(v):
    return not v or str(v).startswith("TODO")


def picture(base, alt, href=None, width="100%"):
    """Theme- and width-aware image. Phones get the tall cut when one exists."""
    tall = (ROOT / f"{base}-dark-portrait.svg").exists()
    src = []
    if tall:
        src += [f'  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="./{base}-dark-portrait.svg">',
                f'  <source media="(max-width: 600px)" srcset="./{base}-light-portrait.svg">']
    src += [f'  <source media="(prefers-color-scheme: dark)" srcset="./{base}-dark.svg">',
            f'  <img alt="{alt}" src="./{base}-light.svg" width="{width}">']
    pic = "<picture>\n" + "\n".join(src) + "\n</picture>"
    return f'<a href="{href}">\n{pic}\n</a>' if href else pic


def links():
    L = F["person"]["links"]
    out = [f'[portfolio]({L["portfolio"]})']
    if not todo(L.get("linkedin")):
        out.append(f'[linkedin]({L["linkedin"]})')
    if not todo(L.get("email")):
        out.append(f'[email](mailto:{L["email"]})')
    return " · ".join(out)


def role_block(r):
    href = None if todo(r.get("link")) else r["link"]
    alt = f'{r["org"]}, {r["title"]}: {r["decision"]}. {r["result"]}.'
    bullets = "\n".join(f"- {d}" for d in r["details"])
    extra = f'\n- Code: [{r["repo"].split("/")[-1]}]({r["repo"]})' if r.get("repo") else ""
    return (f'{picture(f"assets/log/{r["id"]}", alt, href)}\n\n'
            f'<details>\n<summary>More on {r["org"]}</summary>\n\n{bullets}{extra}\n\n</details>\n')


def project_line(p):
    name = f'**[{p["name"]}]({p["repo"]})**' if p.get("repo") else f'**{p["name"]}**'
    status = f' ({p["status"]})' if p.get("status") else ""
    facts = " ".join(p.get("facts", [])[:2])
    return f'- {name}{status}: {p["tagline"]}. {facts}'.rstrip()


def main():
    projects = {p["id"]: p for p in F["projects"]}
    onco = projects["oncovision"]
    others = [projects[k] for k in ("oncopulse", "pitwall", "portfolio", "pmcposthog")]
    hero_alt = ("Lidar-style scene: a self-driving car's scanner finds four objects, each a "
                "project of mine (DMV audit tool, OncoVision, Formula Slug telemetry, XAI "
                "research), with a short reason next to each.")
    sk = F["skills"]
    demo = F["oncovision_demo"]["scenarios"]
    onco_alt = (f'OncoVision, {onco["award"]}: simulated tumour growth over 180 days for one patient '
                f'under two what-if plans. Modelled burden rises {demo["no_further_treatment"]["change"]} '
                f'with no further treatment and {demo["tmz_plus_ttfields"]["change"]} with TMZ + TTFields. '
                'Illustrative research simulation, not a prediction.')

    readme = f"""{picture("assets/hero", hero_alt)}

I'm a CS student at UC Santa Cruz. Right now I build LLM tools the California DMV actually uses, and I research how self-driving cars can explain their decisions.

{F["person"]["why_cs"]}

{links()}

## Decision log

What I worked on, why I made the call I did, and what came of it.

{chr(10).join(role_block(r) for r in F["roles"])}
## OncoVision

{picture("assets/oncovision", onco_alt, onco["repo"])}

{onco["tagline"]}. **{onco["award"]}.** I built it end to end.

- {onco["facts"][1]}
- {onco["facts"][2]}
- {onco["facts"][3]}

<details>
<summary>How it works</summary>

- {onco["facts"][0]}
- {onco["facts"][4]}
- Started as [OncoPulse]({projects["oncopulse"]["repo"]}) on a MacBook Air with 20 hand-picked patients.

It's a {onco["note"].replace(" · ", ", ")}.

</details>

## Other things I've built

{chr(10).join(project_line(p) for p in others)}

## Tools

Mostly {sk["languages"][0]}. Also {", ".join(sk["languages"][1:])}. {", ".join(sk["data"][:6])}, Docker, AWS (S3, Athena), CUDA, and a lot of Linux.

## Telemetry

{picture("generated/telemetry", "Live telemetry strip: my last push, what I'm on this week, public contributions over the last 30 days, and languages by bytes.")}

## Route planner

{picture("generated/planner", "Route planner: my public contribution calendar drawn as an occupancy grid, with an A* planner driving through my busiest days in date order.")}

My contribution calendar as an occupancy grid. Weeks run left to right and weekdays are lanes. An A* planner visits my busiest days in date order, and changing lanes costs more than driving straight. Both panels rebuild every morning from public GitHub data.
"""
    (ROOT / "README.md").write_text(readme)
    print("README.md written,", len(readme.splitlines()), "lines")


if __name__ == "__main__":
    main()
