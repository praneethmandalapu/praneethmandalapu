"""OncoVision card from the repo's real simulator output.

Reads bmvinesh/oncovision's viewer fixtures (read-only; never pushed to) and
draws tumour density contours over 180 simulated days for two what-if
scenarios, side by side, plus the modelled burden curves.

    ONCO_REPO=/path/to/oncovision python -m scripts.build_oncovision

Without ONCO_REPO it does a sparse, read-only clone into a temp dir.
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import yaml
from scipy import ndimage
from skimage import measure

from scripts.kit import tokens
from scripts.kit.glyphs import text_path
from scripts.kit.svg import doc, el, n, text

ROOT = Path(__file__).resolve().parents[1]
FACTS = yaml.safe_load((ROOT / "data/facts.yml").read_text())
DEMO = FACTS["oncovision_demo"]
ONCO = next(p for p in FACTS["projects"] if p["id"] == "oncovision")

FRAME_S = 0.38          # seconds per simulated frame
HOLD = 8                # extra frames to hold the final state
LEVELS = (0.12, 0.3, 0.55)   # density iso-levels (fraction of 255)
UP = 5                  # upsample factor for smooth contours


def repo_path():
    p = os.environ.get("ONCO_REPO")
    if p:
        return Path(p)
    d = Path(tempfile.mkdtemp(prefix="oncovision-"))
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse",
                    "https://github.com/bmvinesh/oncovision.git", str(d)], check=True)
    subprocess.run(["git", "-C", str(d), "sparse-checkout", "set", "web/data-fixture"], check=True)
    return d


def load(repo):
    cases = json.loads((repo / "web/data-fixture/whatif_cases.json").read_text())
    case = next(c for c in cases["cases"] if c["uid"].endswith(DEMO["patient"]))
    out = {}
    for key in DEMO["scenarios"]:
        sc = case["scenarios"][key]
        vol = np.fromfile(repo / f"web/data-fixture/whatif/{DEMO['patient']}/{key}.u8",
                          np.uint8).reshape(-1, 32, 32, 32)
        b = np.array(sc["burden_mm3"], float)
        days = np.array(sc["day"], float)
        change = f"+{round(100 * (b[-1] / b[0] - 1))}%"
        want = DEMO["scenarios"][key]["change"]
        assert change == want, f"{key}: data says {change}, facts.yml says {want}"
        assert round(days[-1] - days[0]) == DEMO["horizon_days"]
        out[key] = dict(vol=vol, days=days - days[0], burden=b / b[0])
    return out


def contours(img, scale, ox, oy):
    """Iso-contours of one 2D density image as SVG path data per level."""
    big = ndimage.zoom(img.astype(float), UP, order=3)
    big = ndimage.gaussian_filter(big, 1.2)
    paths = []
    for lv in LEVELS:
        d = ""
        for c in measure.find_contours(big, lv * 255):
            c = measure.approximate_polygon(c, tolerance=0.6)
            if len(c) < 4:
                continue
            pts = [(ox + x * scale / UP, oy + y * scale / UP) for y, x in c]
            d += "M" + "L".join(f"{n(x)} {n(y)}" for x, y in pts) + "Z"
        paths.append(d)
    return paths


def panel(vol, t, x0, y0, size, idx_prefix, crop):
    """Animated stack of contour frames inside a scanner-style field of view."""
    z0, z1, y_0, y_1, x_0, x_1 = crop
    proj = vol[:, z0:z1, y_0:y_1, x_0:x_1].max(axis=1)        # axial max projection
    scale = size / proj.shape[1]
    parts = [el("circle", {"cx": x0 + size / 2, "cy": y0 + size / 2, "r": size / 2,
                           "fill": "none", "stroke": t["grid"], "stroke_width": 1.2}),
             el("path", {"d": f"M{n(x0 + size / 2)} {n(y0 + 8)}V{n(y0 + size - 8)}"
                              f"M{n(x0 + 8)} {n(y0 + size / 2)}H{n(x0 + size - 8)}",
                         "stroke": t["grid"], "stroke_width": 1, "stroke_dasharray": "2 6"})]
    fills = [t["ramp"][1], t["ramp"][3], t["ramp"][4]]
    frames = len(proj)
    for i in range(frames):
        levels = contours(proj[i], scale, x0, y0)
        g = "".join(
            el("path", {"d": d, "fill": fills[k], "fill_opacity": (.16, .28, .55)[k],
                        "stroke": fills[k], "stroke_width": (1.2, 1.4, 1.6)[k],
                        "stroke_linejoin": "round"})
            for k, d in enumerate(levels) if d)
        parts.append(el("g", {"class": f"{idx_prefix} f{i}" + (" last" if i == frames - 1 else "")}, g))
    return "".join(parts)


def frame_css(frames):
    """Frame i is visible for one slot; the cycle opens on a held final frame.

    t=0 shows the finished state (day 180), which is also the static fallback.
    """
    slots = frames + HOLD
    D = slots * FRAME_S
    one = 100 / slots
    css = [f".fr{{opacity:0}}.fr.last{{opacity:1}}"
           f"@keyframes show{{0%,{n(one - .01)}%{{opacity:1}}{n(one)}%,100%{{opacity:0}}}}"
           f"@keyframes hold{{0%,{n(one * (HOLD + 1) - .01)}%{{opacity:1}}"
           f"{n(one * (HOLD + 1))}%,100%{{opacity:0}}}}"]
    for i in range(frames):
        if i == frames - 1:
            css.append(f".f{i}{{animation:hold {n(D)}s infinite}}")
        else:
            start = (HOLD + 1 + i) * FRAME_S          # slots after the held final frame
            css.append(f".f{i}{{animation:show {n(D)}s {n(start - D)}s infinite}}")
    return "".join(css), D


def chart(data, t, x0, y0, w, h, D, frames, fs=13):
    ymax = max(d["burden"].max() for d in data.values()) * 1.05
    parts = [el("path", {"d": f"M{x0} {y0}V{y0 + h}H{x0 + w}", "stroke": t["grid"],
                         "stroke_width": 1.2, "fill": "none"})]
    colors = [t["ramp"][4], t["detect"]]
    for (key, d), color in zip(data.items(), colors):
        xs = x0 + d["days"] / d["days"][-1] * w
        ys = y0 + h - (d["burden"] - 1) / (ymax - 1) * h
        parts.append(el("path", {"d": "M" + "L".join(f"{n(x)} {n(y)}" for x, y in zip(xs, ys)),
                                 "stroke": color, "stroke_width": 2.2, "fill": "none",
                                 "stroke_linejoin": "round"}))
        sc = DEMO["scenarios"][key]
        parts.append(text(xs[-1] + 10, ys[-1] + 5, sc["change"], fill=color, font_size=fs + 2))
    parts.append(text(x0, y0 + h + fs + 9, "last scan", fill=t["muted"], font_size=fs))
    parts.append(text(x0 + w, y0 + h + fs + 9, f"day {DEMO['horizon_days']}", fill=t["muted"],
                      font_size=fs, text_anchor="end"))
    parts.append(text(x0, y0 - fs, "modelled tumour burden", fill=t["muted"], font_size=fs))
    # playhead synced to the contour frames (parks at day 180 during the hold)
    slots = frames + HOLD
    hold_pct = 100 * (HOLD + 1) / slots
    css = (f"@keyframes play{{0%,{n(hold_pct - .01)}%{{transform:translateX({w}px)}}"
           f"{n(hold_pct)}%{{transform:translateX(0)}}100%{{transform:translateX({n(w * (frames - 1) / frames)}px)}}}}"
           f".ph{{animation:play {n(D)}s linear infinite}}")
    parts.append(el("g", {"class": "ph", "transform": None},
                    el("path", {"d": f"M{x0} {y0}V{y0 + h}", "stroke": t["ink"],
                                "stroke_width": 1, "stroke_dasharray": "3 3", "opacity": ".7"})))
    return "".join(parts), css


def card(data, theme, layout):
    t = tokens.THEMES[theme]
    nt = data["no_further_treatment"]["vol"]
    # crop around the tumour's final extent so contours fill the panel
    final = nt[-1] > LEVELS[0] * 255
    zz, yy, xx = np.nonzero(final)
    c_y, c_x = (yy.min() + yy.max()) // 2, (xx.min() + xx.max()) // 2
    half = max(yy.max() - yy.min(), xx.max() - xx.min()) // 2 + 3
    crop = (0, 32, max(c_y - half, 0), min(c_y + half, 32), max(c_x - half, 0), min(c_x + half, 32))
    frames = nt.shape[0]
    fcss, D = frame_css(frames)

    if layout == "wide":
        W, H, size = 1200, 440, 250
        px = [(48, 120), (330, 120)]
        tx, cy0 = 660, 214
    else:
        W, H, size = 800, 1060, 330
        px = [(40, 290), (430, 290)]
        tx, cy0 = 40, 720

    body = [el("rect", {"x": 1, "y": 1, "width": W - 2, "height": H - 2, "rx": 10,
                        "fill": t["panel"], "stroke": t["grid"], "stroke_width": 1.5})]
    for (key, d), (x, y) in zip(data.items(), px):
        body.append(text(x, y - 18, DEMO["scenarios"][key]["label"],
                         fill=t["ramp"][4] if key == "no_further_treatment" else t["detect"],
                         font_size=16 if layout == "wide" else 24))
        body.append(panel(d["vol"], t, x, y, size, "fr", crop))

    # copy
    title_y = 70 if layout == "wide" else 88
    d_, _ = text_path(ONCO["name"], 40 if layout == "wide" else 56,
                      x=tx if layout == "wide" else 40, y=title_y)
    body.append(el("path", {"d": d_, "fill": t["ink"]}))
    fs = 16 if layout == "wide" else 24
    lx = tx if layout == "wide" else 40
    body.append(text(lx, title_y + 34, ONCO["award"], fill=t["detect"], font_size=fs))
    lines = ["Simulated glioma growth over 180 days for one",
             "patient, under two what-if treatment plans."] if layout == "wide" else \
            ["Simulated glioma growth over 180 days", "for one patient, two what-if plans."]
    for j, ln in enumerate(lines):
        body.append(el("text", {"x": lx, "y": title_y + 74 + j * (fs + 8), "class": "sans",
                                "fill": t["ink"], "font_size": fs + 1}, ln))
    chart_svg, ccss = chart(data, t, tx if layout == "wide" else 60, cy0,
                            420 if layout == "wide" else 620, 100 if layout == "wide" else 140,
                            D, frames, fs=13 if layout == "wide" else 21)
    body.append(chart_svg)
    nfs = 12 if layout == "wide" else 20
    note = [DEMO["note"]] if layout == "wide" else DEMO["note"].split(" · ")
    note.append(f"data: {DEMO['dataset']}")
    for j, ln in enumerate(note):
        body.append(text(lx if layout == "wide" else 40, H - 28 - (len(note) - 1 - j) * (nfs + 8), ln,
                         fill=t["muted"], font_size=nfs))
    alt = (f"OncoVision ({ONCO['award']}): simulated tumour growth over 180 days for one patient "
           f"under two what-if plans; modelled burden rises "
           f"{DEMO['scenarios']['no_further_treatment']['change']} with no further treatment and "
           f"{DEMO['scenarios']['tmz_plus_ttfields']['change']} with TMZ + TTFields. Illustrative "
           "research simulation, not a prediction.")
    return doc(W, H, "".join(body), css=fcss + ccss, title="OncoVision", desc=alt)


def main():
    data = load(repo_path())
    out = ROOT / "assets"
    for theme in tokens.THEMES:
        for layout, suffix in (("wide", ""), ("tall", "-portrait")):
            p = out / f"oncovision-{theme}{suffix}.svg"
            svg = card(data, theme, layout)
            p.write_text(svg)
            print(f"{p.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
