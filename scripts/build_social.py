"""Social preview cards (1280x640 PNG) for the profile and project repos.

GitHub has no API for these: upload each PNG in the repo's
Settings -> General -> Social preview.

    python -m scripts.build_social

Each card: B612 title, one plain line, the repo path, and a motif cropped
from an asset that already exists (hero point cloud or OncoVision contours),
rendered with reduced motion so it is the finished frame.
"""
import asyncio
import tempfile
from html import escape
from pathlib import Path

from playwright.async_api import async_playwright

from scripts.kit import tokens
from scripts.kit.glyphs import text_path
from scripts.kit.svg import el

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "social"
W, H = 1280, 640
T = tokens.THEMES["dark"]

# motif: (svg, its width, crop x, y, w, h) in that svg's own units
HERO = ("assets/hero-dark.svg", 1200)
CARDS = [
    {"repo": "praneethmandalapu", "title": "Praneeth Mandalapu",
     "line": "CS student at UC Santa Cruz. LLM tools at the California DMV, explainable AI for self-driving cars.",
     "motif": (*HERO, 290, 285, 690, 225)},
    {"repo": "praneethmandalapu.github.io", "title": "Portfolio",
     "line": "Praneeth Mandalapu's portfolio site.",
     "motif": (*HERO, 290, 285, 690, 225)},
    {"repo": "QBIHack", "title": "OncoPulse",
     "line": "Breast and brain tumor growth simulation with a 3D viewer. The first version of OncoVision.",
     "motif": ("assets/oncovision-dark.svg", 1200, 20, 60, 590, 330)},
    {"repo": "pmcposthog", "title": "Crew",
     "line": "Student prototype of a PostHog feature: plain-English answers that show what they measured.",
     "motif": None},
    {"repo": "praneethmandalapu-onboarding-fs25", "title": "Formula Slug onboarding",
     "line": "Autonomous, data and simulations projects from fall 2025.",
     "motif": (*HERO, 640, 330, 340, 175)},
]


def crew_motif(x, y, w, h):
    """Abstract chart: weekly bars that step down after a launch line. No numbers."""
    bars, n = [], 12
    vals = [.86, .9, .84, .88, .86, .9, .7, .68, .72, .66, .69, .67]
    bw = w / n * .56
    for i, v in enumerate(vals):
        bx = x + i * w / n + (w / n - bw) / 2
        bars.append(el("rect", {"x": round(bx, 1), "y": round(y + h * (1 - v), 1), "width": round(bw, 1),
                                "height": round(h * v, 1), "rx": 3,
                                "fill": T["detect"] if i >= 6 else T["grid"]}))
    lx = x + 6 * w / n
    bars.append(el("path", {"d": f"M{lx} {y - 20}V{y + h}", "stroke": T["reason"],
                            "stroke_width": 2, "stroke_dasharray": "6 6"}))
    return "".join(bars)


def card_html(c):
    title_size = 64 if len(c["title"]) < 16 else 52
    d, _ = text_path(c["title"], title_size, x=72, y=150)
    art = ""
    if c["motif"]:
        src, sw, mx, my, mw, mh = c["motif"]
        box_w, box_h = 560, 560 * mh / mw
        scale = box_w / mw
        art = (f'<div class="m" style="width:{box_w}px;height:{box_h:.0f}px;'
               f'top:{max(200, (H - box_h) / 2 + 40):.0f}px">'
               f'<img src="{(ROOT / src).as_uri()}" style="width:{sw * scale:.1f}px;'
               f'left:{-mx * scale:.1f}px;top:{-my * scale:.1f}px"></div>')
    crew = crew_motif(700, 250, 500, 260) if not c["motif"] else ""
    svg = (f'<svg width="{W}" height="{H}" xmlns="http://www.w3.org/2000/svg">'
           f'<path d="{d}" fill="{T["ink"]}"/>{crew}</svg>')
    return f"""<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;background:{T["ground"]}}}
.c{{position:relative;width:{W}px;height:{H}px;overflow:hidden;background:{T["ground"]}}}
.c>svg{{position:absolute;inset:0}}
.m{{position:absolute;right:56px;overflow:hidden;border-radius:10px}}
.m img{{position:absolute}}
p{{position:absolute;left:72px;margin:0;font:28px/1.4 {tokens.SANS};color:{T["ink"]};
  width:{560 if c["motif"] or crew else 1100}px}}
.r{{bottom:56px;font:20px {tokens.MONO};color:{T["muted"]};white-space:nowrap;width:auto}}
</style><div class="c">{svg}{art}
<p style="top:196px">{escape(c["line"])}</p>
<p class="r">github.com/praneethmandalapu/{escape(c["repo"])}</p></div>"""


async def render():
    OUT.mkdir(exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="social-"))
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": W, "height": H}, reduced_motion="reduce")
        pg = await ctx.new_page()
        for c in CARDS:
            host = tmp / f"{c['repo']}.html"
            host.write_text(card_html(c))
            await pg.goto(host.as_uri())
            await pg.wait_for_timeout(400)
            out = OUT / f"{c['repo']}.png"
            await pg.locator(".c").screenshot(path=out)
            kb = out.stat().st_size / 1024
            assert kb < 1000, f"{out.name} is {kb:.0f} KB; GitHub's limit is 1 MB"
            print(f"{out.relative_to(ROOT)}  {kb:.0f} KB")
        await b.close()


if __name__ == "__main__":
    asyncio.run(render())
