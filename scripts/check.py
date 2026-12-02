"""Render + budget + honesty checks for every generated SVG.

usage: python -m scripts.check [glob ...]   (default: assets/*.svg assets/log/*.svg generated/*.svg)

For each SVG:
  * static checks: size budget, no external references, numbers vs facts.yml
  * renders in Chromium, Firefox and WebKit at t = 0, 1.5, 5 s (document mode,
    animations seeked deterministically), plus a reduced-motion frame
  * renders inside an <img> on a GitHub-like column at 830 px and 390 px
  * writes checks/<name>/*.png and a contact sheet checks/contact-<name>.png
"""
import asyncio
import tempfile
import re
import sys
from html import unescape
from pathlib import Path

import yaml
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "checks"
BUDGET_KB = 300
# throwaway host pages live outside the repo; only PNGs land in checks/
TMP = Path(tempfile.mkdtemp(prefix="profile-check-"))
TIMES = [0, 1.5, 5]
ENGINES = ["chromium", "firefox", "webkit"]

SEEK_JS = """(t) => {
  const svg = document.querySelector('svg');
  if (svg.pauseAnimations) { svg.pauseAnimations(); svg.setCurrentTime(t); }
  for (const a of document.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
}"""


def static_checks(path, facts):
    s = path.read_text()
    errs = []
    kb = len(s.encode()) / 1024
    if kb > BUDGET_KB:
        errs.append(f"size {kb:.0f} KB > {BUDGET_KB} KB")
    for m in re.finditer(r'(?:href|src)="([^"#][^"]*)"|url\((?!#)([^)]*)\)', s):
        ref = m.group(1) or m.group(2)
        if not ref.startswith("data:"):
            errs.append(f"external reference: {ref[:60]}")
    if "<title>" not in s:
        errs.append("missing <title> (accessible name)")
    if "prefers-reduced-motion" not in s:
        errs.append("missing reduced-motion block")
    # honesty: every number in visible text must come from facts.yml.
    # generated/ is drawn from live GitHub data, so it is exempt.
    if "generated" in path.parts:
        return kb, sorted(set(errs))
    allowed = set(facts.get("allowed_numbers", []))
    seen = " ".join(unescape(t) for t in re.findall(r"<text[^>]*>(.*?)</text>", s))
    seen = re.sub(r"#[0-9A-Fa-f]{6}\b", "", seen)  # color swatch labels
    for tok in re.findall(r"\b\d[\d.,]*[+x%BM]*(?:th)?", seen):
        if re.fullmatch(r"(19|20)\d\d", tok) or tok.startswith("#"):
            continue  # years are fine
        if tok not in allowed:
            errs.append(f"number not in facts.yml: {tok}")
    return kb, sorted(set(errs))


async def render(path):
    name = path.stem
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    shots = []
    url = path.resolve().as_uri()
    async with async_playwright() as p:
        for eng in ENGINES:
            try:
                browser = await getattr(p, eng).launch()
            except Exception as e:  # e.g. Firefox blocked by a local sandbox
                print(f"        ! {eng} did not launch: {str(e).splitlines()[0][:90]}")
                continue
            page = await browser.new_page(device_scale_factor=1)
            await page.goto(url)
            await page.wait_for_timeout(300)
            for t in TIMES:
                await page.evaluate(SEEK_JS, t)
                await page.wait_for_timeout(120)
                f = d / f"{eng}-t{t}.png"
                await page.locator("svg").first.screenshot(path=f)
                shots.append((f"{eng} t={t}s", f))
            await page.close()

            if eng == "chromium":
                ctx = await browser.new_context(reduced_motion="reduce")
                page = await ctx.new_page()
                await page.goto(url)
                await page.wait_for_timeout(1500)
                f = d / "chromium-reduced.png"
                await page.locator("svg").first.screenshot(path=f)
                shots.append(("reduced motion", f))
                await ctx.close()
                # inside <img>, GitHub-ish column widths
                for width in (830, 390):
                    page = await browser.new_page(viewport={"width": width + 32, "height": 900})
                    host = TMP / f"{name}-img-{width}.html"
                    host.write_text(
                        f'<body style="margin:16px;background:#888">'
                        f'<img src="{url}" style="width:{width}px;display:block"></body>')
                    await page.goto(host.as_uri())
                    await page.wait_for_timeout(800)
                    f = d / f"img-{width}.png"
                    await page.locator("img").screenshot(path=f)
                    shots.append((f"<img> {width}px", f))
                    await page.close()
            await browser.close()

        # contact sheet
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1800, "height": 800})
        cells = "".join(
            f'<figure><img src="{f.as_uri()}"><figcaption>{label}</figcaption></figure>'
            for label, f in shots)
        sheet_html = TMP / f"contact-{name}.html"
        sheet_html.write_text(
            "<style>body{margin:12px;background:#555;font:13px system-ui;color:#fff;"
            "display:grid;grid-template-columns:repeat(3,1fr);gap:10px}"
            "figure{margin:0}img{width:100%;display:block}</style>" + cells)
        await page.goto(sheet_html.as_uri())
        await page.wait_for_timeout(500)
        sheet = OUT / f"contact-{name}.png"
        await page.screenshot(path=sheet, full_page=True)
        await browser.close()
    return sheet


def main(globs):
    facts = yaml.safe_load((ROOT / "data/facts.yml").read_text())
    paths = sorted({p for g in globs for p in ROOT.glob(g)})
    failed = False
    for path in paths:
        kb, errs = static_checks(path, facts)
        status = "FAIL" if errs else "ok"
        print(f"[{status}] {path.relative_to(ROOT)}  {kb:.1f} KB")
        for e in errs:
            print(f"        - {e}")
        failed |= bool(errs)
        sheet = asyncio.run(render(path))
        print(f"        contact sheet: {sheet.relative_to(ROOT)}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(sys.argv[1:] or ["assets/*.svg", "assets/log/*.svg", "generated/*.svg"])
