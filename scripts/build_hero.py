"""Hero: a lidar scene whose detections are Praneeth's work, each with a reason.

python -m scripts.build_hero            build assets/hero-*.svg
python -m scripts.build_hero --layout   print object screen boxes (for placing callouts)
"""
import math
import sys
from html import escape
from pathlib import Path

import numpy as np
import yaml

from scripts.kit import tokens
from scripts.kit.glyphs import text_path
from scripts.kit.pointcloud import (Camera, bounds, box_wire, cloud_symbol, cloud_vars, formula_car,
                                    kiosk, person, scan, sedan)
from scripts.kit.svg import doc, el, n, text

ROOT = Path(__file__).resolve().parents[1]
FACTS = yaml.safe_load((ROOT / "data/facts.yml").read_text())
SWEEP = 7.0        # seconds per back-and-forth sweep
SWING = 66         # degrees either side of straight ahead
LOG_STEP = 1.6     # seconds per decision-log line

# Object placement in world metres (x right, y forward). Order matches facts.hero.objects.
WORLD = {
    "dmv": kiosk(-8.0, 9.5),
    "oncovision": sedan(3.6, 11.5),
    "fs": formula_car(7.4, 6.0),
    "xai": person(-2.2, 18.0),
}

LAYOUTS = {
    "landscape": dict(
        W=1200, H=600, cam=dict(focal=470, pitch=0.22, height=5.2, back=6.5, cy=352),
        scan=dict(beams=42, az_steps=520, az_fov=2.45, elev=(-0.6, 0.05), dropout=0.55),
        name=dict(size=60, x=48, y=92, lines=["Praneeth Mandalapu"]),
        tagline=dict(x=50, y=130, size=16),
        cap=14, cap_gap=18,
        # callout: (label x, label y, anchor, leader from: "top" | corner index)
        callouts={"dmv": (40, 250, "start", 7), "xai": (None, 184, "end", "top"),
                  "oncovision": (1160, 240, "end", 6), "fs": (1160, 530, "end", 5)},
        xscale=1.0, short=False,
        log=dict(x=842, y=40, w=318, lines=5, size=13, lh=20),
    ),
    "portrait": dict(
        W=800, H=930, cam=dict(focal=520, pitch=0.24, height=5.4, back=6.0, cy=590),
        scan=dict(beams=46, az_steps=440, az_fov=2.1, elev=(-0.66, 0.05), dropout=0.55),
        name=dict(size=84, x=40, y=118, lines=["Praneeth", "Mandalapu"]),
        tagline=dict(x=44, y=262, size=24, wrap=True),
        cap=22, cap_gap=28,
        # xai: label to the right of its leader; others straight above/below
        callouts={"xai": (412, 360, "start", "elbow"), "dmv": (32, 450, "start", 7),
                  "oncovision": (768, 450, "end", 6), "fs": (768, 806, "end", 5)},
        xscale=0.78, short=True,
        log=None,
    ),
}


def scaled(parts, k):
    """Squeeze the scene sideways (portrait) by moving whole objects, not stretching them."""
    if k == 1.0:
        return parts
    out = []
    for b in parts:
        c = b.__class__(b.x, b.y, b.w, b.l, b.h)
        c.x = b.x * k
        out.append(c)
    return out


def plate(x, y, w, h, t):
    return el("rect", {"x": x, "y": y, "width": w, "height": h, "rx": 3,
                       "fill": t["ground"], "opacity": ".82"})


def text_w(s, size):
    return len(s) * size * 0.6     # monospace advance is ~0.6 em on all stacks


def build(layout, theme, report=False):
    L = LAYOUTS[layout]
    t = tokens.THEMES[theme]
    W, H = L["W"], L["H"]
    cam = Camera(w=W, h=H, **L["cam"])

    ids = [o["id"] for o in FACTS["hero"]["objects"]]
    world = {k: scaled(v, L["xscale"]) for k, v in WORLD.items()}
    parts = [(b, i) for i, k in enumerate(ids) for b in world[k]]
    pts, who = scan(parts, **L["scan"])
    xy, depth = cam.project(pts)
    ok = (depth > 1) & (xy[:, 1] > 0)
    xy, who, pts, depth = xy[ok], who[ok], pts[ok], depth[ok]

    # color bands: 0 far ground, 1 near ground, 2-4 objects by height
    band = np.where(depth > 20, 0, 1)
    zrel = np.clip(pts[:, 2] / 2.2, 0, 0.999)
    band = np.where(who >= 0, 2 + (zrel * 3).astype(int), band)
    widths = [1.7, 2.3, 2.7, 2.7, 2.7]
    clip = (0, 0, W, H)
    cloud, cloud_css = cloud_symbol(xy, band, 5, clip=clip)
    base = el("use", {"href": "#cloud", "style": cloud_vars(t["ramp"], widths)})
    bright = el("use", {"href": "#cloud", "style": cloud_vars(
        t["ramp"][1:2] * 2 + t["ramp"][2:], [w + 1.0 for w in widths])})

    ego, _ = cam.project([[0, 0, 0.0]])
    ex, ey = ego[0]
    if report:
        print(f"{layout}: ego ({ex:.0f},{ey:.0f})")

    # --- sweep ------------------------------------------------------------------
    r, half = W * 1.4, math.radians(8)
    wedge = (f"M{n(ex)} {n(ey)}L{n(ex - r * math.sin(half))} {n(ey - r * math.cos(half))}"
             f"L{n(ex + r * math.sin(half))} {n(ey - r * math.cos(half))}Z")

    def rot():
        return el("animateTransform", {
            "attributeName": "transform", "type": "rotate",
            "values": f"-{SWING} {n(ex)} {n(ey)};{SWING} {n(ex)} {n(ey)};-{SWING} {n(ex)} {n(ey)}",
            "dur": f"{SWEEP}s", "repeatCount": "indefinite", "calcMode": "spline",
            "keyTimes": "0;.5;1", "keySplines": ".45 0 .55 1;.45 0 .55 1"})

    sweep = (el("mask", {"id": "sw"}, el("path", {"d": wedge, "fill": "#fff"}, rot()))
             + el("path", {"d": wedge, "fill": t["detect"], "opacity": ".06", "class": "smil"}, rot())
             + el("g", {"mask": "url(#sw)", "class": "smil"}, bright))

    # --- detections + callouts --------------------------------------------------
    cap, gap = L["cap"], L["cap_gap"]
    det, plates, labels, css = [], [], [], []
    for i, o in enumerate(FACTS["hero"]["objects"]):
        box = bounds(world[o["id"]])
        what = o.get("what_short", o["what"]) if L["short"] else o["what"]
        why = o.get("why_short", o["why"]) if L["short"] else o["why"]
        box.w += 0.3; box.l += 0.3; box.h += 0.15          # a little margin, like a real detector
        wire, cxy = box_wire(cam, box, stroke=t["detect"], stroke_width=1.5,
                             stroke_linejoin="round", class_=f"box k{i}")
        if report:
            print(f"  {o['id']:11} x {cxy[:,0].min():.0f}-{cxy[:,0].max():.0f}"
                  f"  y {cxy[:,1].min():.0f}-{cxy[:,1].max():.0f}")
        topc = cxy[4:].mean(0)
        ang = math.degrees(math.atan2(topc[0] - ex, ey - topc[1]))
        frac = (ang + SWING) / (2 * SWING) * 0.5
        css.append(f".k{i}{{animation:pulse {SWEEP}s {n(-SWEEP + frac * SWEEP)}s infinite}}")

        lx, ly, anchor, src = L["callouts"][o["id"]]
        if src == "elbow":                  # up from the object, then right to the label
            ax, ay = topc[0], cxy[:, 1].min()
            lead = f"M{n(ax)} {n(ay - 4)}V{n(ly + gap / 2)}H{n(lx - 8)}"
        elif src == "top":
            ax, ay = topc[0], cxy[:, 1].min()
            lx = ax - 12 if anchor == "end" else ax + 12
            lead = f"M{n(ax)} {n(ay - 4)}V{n(ly + gap + 6)}"
        elif ly > cxy[:, 1].max():          # label sits below the object
            ax, ay = cxy[src][0], cxy[:, 1].max()
            lead = f"M{n(ax)} {n(ay + 4)}V{n(ly - cap - 6)}H{n(lx)}"
        else:
            ax, ay = cxy[src]
            lead = f"M{n(ax)} {n(ay - 4)}V{n(ly + gap + 6)}H{n(lx)}"
        wmax = max(text_w(what, cap), text_w(why, cap))
        px = lx - 6 if anchor == "start" else lx - wmax - 6
        plates.append(plate(px, ly - cap - 2, wmax + 12, gap + cap + 10, t))
        det.append(wire)
        det.append(el("path", {"d": lead, "stroke": t["detect"], "stroke_width": 1,
                               "fill": "none", "opacity": ".75"}))
        labels.append(text(lx, ly, what, fill=t["detect"], font_size=cap, text_anchor=anchor))
        labels.append(text(lx, ly + gap, why, fill=t["reason"], font_size=cap, text_anchor=anchor))

    # --- ego vehicle (rear view) ------------------------------------------------
    s = 1.0 if layout == "landscape" else 1.3
    ego_mark = el("g", {"transform": f"translate({n(ex)} {n(ey - 4)}) scale({s})"},
                  el("path", {"d": "M-26 4 L-22 -8 Q-20 -12 -15 -12 L15 -12 Q20 -12 22 -8 L26 4 Z"
                                   "M-16 -12 L-11 -22 L11 -22 L16 -12",
                              "fill": t["ground"], "stroke": t["ink"], "stroke_width": 1.6,
                              "stroke_linejoin": "round"}),
                  el("circle", {"r": 2.6, "cy": -26, "fill": t["detect"]}))

    # --- name + tagline -----------------------------------------------------------
    N = L["name"]
    name = ""
    for j, line in enumerate(N["lines"]):
        d, _ = text_path(line, N["size"], tracking=0.005, x=N["x"], y=N["y"] + j * N["size"] * 0.98)
        name += el("path", {"d": d, "fill": t["ink"]})
    T = L["tagline"]
    tl = FACTS["hero"]["tagline"]
    tag_lines = [x if x.endswith(".") else x + "." for x in tl.split(". ")] if T.get("wrap") else [tl]
    tag = "".join(text(T["x"], T["y"] + j * T["size"] * 1.35, ln, fill=t["muted"], font_size=T["size"])
                  for j, ln in enumerate(tag_lines))
    # soft fade so the name reads over the far point cloud
    fade = el("rect", {"width": W, "height": T["y"] + 20 + (len(tag_lines) - 1) * 32, "fill": "url(#fade)"})

    # --- decision log (ticks one line at a time) -----------------------------------
    log, log_css = "", ""
    G = L["log"]
    if G:
        lines = FACTS["hero"]["log"]
        k = len(lines)
        rows = "".join(
            text(G["x"] + 14, G["y"] + 44 + j * G["lh"], ln,
                 fill=(t["reason"] if ln.startswith("why") else t["ink"]), font_size=G["size"])
            for j, ln in enumerate(lines + lines[:G["lines"]]))
        boxh = 44 + (G["lines"] - 1) * G["lh"] + 16
        log = (el("clipPath", {"id": "lc"}, el("rect", {"x": G["x"], "y": G["y"] + 29,
                                                        "width": G["w"], "height": boxh - 29 - 10}))
               + el("rect", {"x": G["x"], "y": G["y"], "width": G["w"], "height": boxh, "rx": 4,
                             "fill": t["panel"], "stroke": t["grid"], "opacity": ".92"})
               + text(G["x"] + 14, G["y"] + 20, "decision log", fill=t["muted"], font_size=12)
               + el("circle", {"cx": G["x"] + G["w"] - 16, "cy": G["y"] + 16, "r": 3.5,
                               "fill": t["reason"], "class": "rec"})
               + el("g", {"clip-path": "url(#lc)"}, el("g", {"class": "log"}, rows)))
        log_css = (f".log{{animation:tick {k * LOG_STEP}s steps({k}) infinite}}"
                   f"@keyframes tick{{to{{transform:translateY(-{k * G['lh']}px)}}}}"
                   ".rec{animation:blink 1.6s steps(2) infinite}"
                   "@keyframes blink{50%{opacity:.25}}")

    defs = el("defs", None, cloud,
              el("linearGradient", {"id": "fade", "x1": 0, "x2": 0, "y1": 0, "y2": 1},
                 el("stop", {"offset": 0, "stop-color": t["ground"], "stop-opacity": ".95"}),
                 el("stop", {"offset": ".75", "stop-color": t["ground"], "stop-opacity": ".7"}),
                 el("stop", {"offset": 1, "stop-color": t["ground"], "stop-opacity": 0})))

    css = ("@keyframes pulse{0%,100%{stroke-width:1.5;opacity:.85}"
           "3%{stroke-width:3;opacity:1}10%{stroke-width:1.5;opacity:.85}}"
           + "".join(css) + log_css + cloud_css)
    body = (defs + el("rect", {"width": W, "height": H, "fill": t["ground"]})
            + el("g", {"opacity": ".8"}, base) + sweep
            + "".join(det) + fade + "".join(plates) + "".join(labels)
            + ego_mark + name + tag + log)
    alt = ("Lidar-style scene: a self-driving car's scanner finds four objects, each one a "
           "project of mine (DMV audit tool, OncoVision, Formula Slug telemetry, XAI research), "
           "with a short reason next to each.")
    return doc(W, H, body, css=css, title=f"{FACTS['person']['name']}", desc=alt)


def main():
    report = "--layout" in sys.argv
    out = ROOT / "assets"
    for layout in LAYOUTS:
        for theme in tokens.THEMES:
            svg = build(layout, theme, report=report and theme == "dark")
            suffix = "" if layout == "landscape" else "-portrait"
            p = out / f"hero-{theme}{suffix}.svg"
            p.write_text(svg)
            if not report:
                print(f"{p.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
