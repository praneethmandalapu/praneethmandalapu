"""P0 style tile: palette, type, and one detection with its explanation.

This is the go/no-go sample for the visual system. It is not shipped in the
README; it lives at checks/ and assets/tile-*.svg for review only.
"""
import math
from html import escape
from pathlib import Path

import numpy as np

from scripts.kit import tokens
from scripts.kit.glyphs import text_path
from scripts.kit.pointcloud import Box, Camera, band_paths, box_wire, scan
from scripts.kit.svg import doc, el, n, text

ROOT = Path(__file__).resolve().parents[1]
W, H = 1200, 760
SX, SY, SW, SH = 40, 150, 700, 470          # scene viewport on the tile
SWEEP = 6.0                                  # seconds per sweep cycle


def car_shape(box):
    """Carve a box into a low car silhouette: cabin set back, hood and trunk lower."""
    def f(p):
        rel = (p[:, 1] - box.lo[1]) / box.l          # 0 rear .. 1 front
        roof = np.where((rel > 0.28) & (rel < 0.72), box.h, box.h * 0.55)
        return p[:, 2] <= roof + 0.05
    return f


def person_shape(box):
    def f(p):
        cx = box.x
        z = p[:, 2] / box.h
        half = np.where(z > 0.82, 0.13, np.where(z > 0.45, 0.24, 0.16))
        return np.abs(p[:, 0] - cx) <= half
    return f


def scene(t, cam):
    boxes = [
        Box(x=-3.2, y=8.5, w=2.0, l=2.2, h=2.6),    # tall: the DMV audit tool
        Box(x=2.6, y=11.5, w=1.9, l=4.4, h=1.55),    # car: OncoVision
        Box(x=-0.1, y=20.0, w=0.7, l=0.6, h=1.75),   # person, far
    ]
    shapes = {1: car_shape(boxes[1]), 2: person_shape(boxes[2])}
    pts, who = scan(boxes, shapes=shapes, beams=36, az_steps=420, dropout=0.5, elev=(-0.62, 0.05))
    xy, depth = cam.project(pts)
    ok = depth > 1
    xy, who, pts, depth = xy[ok], who[ok], pts[ok], depth[ok]

    # bands: 0 far ground, 1 near ground, 2-4 objects by height
    band = np.where(who < 0, np.where(depth > 22, 0, 1), 0)
    zrel = np.clip(pts[:, 2] / 2.6, 0, 1)
    band = np.where(who >= 0, 2 + np.minimum((zrel * 3).astype(int), 2), band)
    widths = [1.6, 2.2, 2.6, 2.6, 2.6]
    clip = (0, 0, SW, SH)
    base = band_paths(xy, band, widths, t["ramp"], clip=clip)

    # ego sensor position on screen (sensor at origin, ground level)
    ego, _ = cam.project([[0, 0, 0.0]])
    ex, ey = ego[0]

    # sweep: bright copy of the cloud revealed through a rotating wedge
    r = 900
    half = math.radians(9)
    wedge = (f"M{n(ex)} {n(ey)}L{n(ex + r * math.sin(-half))} {n(ey - r * math.cos(half))}"
             f"L{n(ex + r * math.sin(half))} {n(ey - r * math.cos(half))}Z")
    sweep = (
        el("mask", {"id": "sweep"},
           el("path", {"d": wedge, "fill": "#fff"},
              el("animateTransform", {"attributeName": "transform", "type": "rotate",
                                      "values": f"-62 {n(ex)} {n(ey)};62 {n(ex)} {n(ey)};-62 {n(ex)} {n(ey)}",
                                      "dur": f"{SWEEP}s", "repeatCount": "indefinite",
                                      "calcMode": "spline", "keyTimes": "0;.5;1",
                                      "keySplines": ".45 0 .55 1;.45 0 .55 1"})))
        + el("g", {"mask": "url(#sweep)", "class": "smil"},
             band_paths(xy, band, [w + 0.9 for w in widths],
                        t["ramp"][1:2] * 2 + t["ramp"][2:], clip=clip, cls="hi"))
    )
    beam = el("path", {"d": wedge, "fill": t["detect"], "opacity": ".07", "class": "smil"},
              el("animateTransform", {"attributeName": "transform", "type": "rotate",
                                      "values": f"-62 {n(ex)} {n(ey)};62 {n(ex)} {n(ey)};-62 {n(ex)} {n(ey)}",
                                      "dur": f"{SWEEP}s", "repeatCount": "indefinite",
                                      "calcMode": "spline", "keyTimes": "0;.5;1",
                                      "keySplines": ".45 0 .55 1;.45 0 .55 1"}))

    # detections: hand-placed callouts (this is a composed scene, not a layout engine)
    # (detection, reason, label x, label y, anchor, which box corner the leader starts from)
    labels = [
        ("llm_audit_tool · CA DMV · deployed", "why: PII stripped by rules before any model call",
         24, 112, "start", 7),
        ("oncovision · 4th of 300+", "why: forecasts glioma growth on-device",
         SW - 24, 142, "end", 6),
        ("xai_for_avs · UCSC XAI Lab", "why: cars should explain their decisions",
         362, 40, "start", None),
    ]
    det, css = [], []
    for i, (b, (l1, l2, lx, ly, anchor, corner)) in enumerate(zip(boxes, labels)):
        wire, cxy = box_wire(cam, b, stroke=t["detect"], stroke_width=1.4,
                             stroke_linejoin="round", class_=f"box k{i}")
        top = cxy[4:].mean(0)
        # when does the wedge cross this box? angle from ego, mapped onto the eased sweep
        ang = math.degrees(math.atan2(top[0] - ex, ey - top[1]))
        frac = (ang + 62) / 124 * 0.5
        css.append(f".k{i}{{animation:pulse {SWEEP}s {n(-SWEEP + frac * SWEEP)}s infinite}}")
        ax, ay = (top if corner is None else cxy[corner])
        if corner is None:          # straight up into the sky band
            lead = f"M{n(ax)} {n(ay - 3)}V{n(ly + 22)}"
            lx = ax + 10
        else:                       # up, then across to the label
            lead = f"M{n(ax)} {n(ay - 3)}V{n(ly + 22)}H{n(lx)}"
        det.append(wire)
        det.append(el("path", {"d": lead, "stroke": t["detect"], "stroke_width": 1,
                               "fill": "none", "opacity": ".7"}))
        det.append(text(lx, ly, l1, fill=t["detect"], font_size=13, text_anchor=anchor))
        det.append(text(lx, ly + 16, l2, fill=t["reason"], font_size=13, text_anchor=anchor))

    # ego vehicle marker
    ego_mark = el("g", {"transform": f"translate({n(ex)} {n(ey)})"},
                  el("path", {"d": "M-16 10 L0 -14 L16 10 Z", "fill": t["ground"],
                              "stroke": t["ink"], "stroke_width": 1.6, "stroke_linejoin": "round"}),
                  el("circle", {"r": 2.4, "fill": t["detect"], "cy": 2}))

    body = el("g", {"transform": f"translate({SX} {SY})"},
              el("defs", None, el("clipPath", {"id": "vp"},
                                  el("rect", {"width": SW, "height": SH, "rx": 6}))),
              el("rect", {"width": SW, "height": SH, "rx": 6, "fill": t["ground"],
                          "stroke": t["grid"]}),
              el("g", {"clip-path": "url(#vp)"},
                 el("g", {"opacity": ".78"}, base), beam, sweep, *det, ego_mark))
    return body, "".join(css)


def tile(theme):
    t = tokens.THEMES[theme]
    cam = Camera(w=SW, h=SH, focal=500, pitch=0.22, height=5.2, back=6.5, cy=200)
    scene_svg, scene_css = scene(t, cam)

    name_d, name_w = text_path("Praneeth Mandalapu", 56, tracking=0.01, x=40, y=96)
    name = el("path", {"d": name_d, "fill": t["ink"]})
    sub = text(42, 126, f"style tile · {theme} · not shipped, review only", fill=t["muted"], font_size=14)

    # right column
    rx = 780
    parts = [text(rx, 168, "palette", fill=t["muted"], font_size=13)]
    y = 186
    for key in ("ground", "panel", "ink", "muted", "grid", "detect", "reason"):
        parts.append(el("rect", {"x": rx, "y": y, "width": 28, "height": 22, "rx": 3,
                                 "fill": t[key], "stroke": t["grid"]}))
        parts.append(text(rx + 40, y + 16, key, fill=t["ink"], font_size=13))
        parts.append(text(rx + 120, y + 16, t[key], fill=t["muted"], font_size=13))
        y += 30
    parts.append(text(rx, y + 16, "ramp · point height", fill=t["muted"], font_size=13))
    for i, c in enumerate(t["ramp"]):
        parts.append(el("rect", {"x": rx + i * 76, "y": y + 26, "width": 74, "height": 14, "fill": c}))
    y += 76

    parts.append(text(rx, y, "type", fill=t["muted"], font_size=13))
    d, _ = text_path("Decision log", 28, x=rx, y=y + 34)
    parts.append(el("path", {"d": d, "fill": t["ink"]}))
    parts.append(text(rx + 210, y + 30, "B612 outlines", fill=t["muted"], font_size=12))
    parts.append(el("text", {"x": rx, "y": y + 62, "class": "sans", "fill": t["ink"], "font_size": 17},
                    escape("I build LLM tools people actually use.")))
    parts.append(text(rx, y + 86, "system sans for prose · system mono for data", fill=t["muted"], font_size=12))
    y += 116

    # sample decision card fragment
    parts.append(el("rect", {"x": rx, "y": y, "width": 380, "height": 132, "rx": 6,
                             "fill": t["panel"], "stroke": t["grid"]}))
    d, _ = text_path("CA DMV", 18, x=rx + 18, y=y + 30)
    parts.append(el("path", {"d": d, "fill": t["ink"]}))
    parts.append(text(rx + 362, y + 28, "2026 → now", fill=t["muted"], font_size=12, text_anchor="end"))
    rows = [("decision", "ship an LLM audit tool", t["ink"]),
            ("because", "PII stripped by rules first", t["reason"]),
            ("result", "750+ auditor hrs/yr", t["ink"])]
    for i, (k, v, c) in enumerate(rows):
        yy = y + 62 + i * 22
        parts.append(text(rx + 18, yy, k, fill=t["detect"], font_size=13))
        parts.append(text(rx + 100, yy, v, fill=c, font_size=13))

    css = (
        "@keyframes pulse{0%,100%{stroke-width:1.4;opacity:.9}"
        "4%{stroke-width:2.6;opacity:1}12%{stroke-width:1.4;opacity:.9}}"
        + scene_css
    )
    body = (el("rect", {"width": W, "height": H, "fill": t["ground"]})
            + name + sub + scene_svg + "".join(parts)
            + text(SX, SY + SH + 30, "blue = what the car sees · amber = why",
                   fill=t["muted"], font_size=13))
    return doc(W, H, body, css=css, title="Style tile",
               desc="Palette, type and a sample lidar detection for the profile redesign.")


def main():
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    for theme in tokens.THEMES:
        svg = tile(theme)
        p = out / f"tile-{theme}.svg"
        p.write_text(svg)
        print(f"{p.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
