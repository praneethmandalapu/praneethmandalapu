"""A small lidar simulator that renders to compact SVG paths.

Rays from a spinning multi-beam sensor are cast against axis-aligned boxes
and the ground plane, so stripes, shadows and occlusion come out the way a
real point cloud looks. Points are grouped into a few color bands and each
band is ONE <path> of zero-length round-capped segments: thousands of points
cost a few dozen DOM nodes and ~10 bytes each.
"""
from dataclasses import dataclass

import numpy as np

from .svg import el, n


@dataclass
class Camera:
    w: float            # canvas width
    h: float            # canvas height
    height: float = 3.2  # camera height above ground (m), a bit above the sensor
    back: float = 6.0    # camera sits this far behind the sensor (m)
    pitch: float = 0.30  # radians, looking down
    focal: float = 900.0
    cx: float | None = None
    cy: float | None = None

    def project(self, p):
        """p: (N,3) world points (x right, y forward, z up) -> (N,2) screen, depth."""
        p = np.atleast_2d(np.asarray(p, float))
        v = p - np.array([0.0, -self.back, self.height])
        cp, sp = np.cos(self.pitch), np.sin(self.pitch)
        depth = v[:, 1] * cp - v[:, 2] * sp
        up = v[:, 1] * sp + v[:, 2] * cp
        cx = self.w / 2 if self.cx is None else self.cx
        cy = self.h * 0.42 if self.cy is None else self.cy
        sx = cx + self.focal * v[:, 0] / depth
        sy = cy - self.focal * up / depth
        return np.stack([sx, sy], 1), depth


@dataclass
class Box:
    """Axis-aligned box: center (x, y), size (w along x, l along y, h up)."""
    x: float
    y: float
    w: float
    l: float
    h: float

    @property
    def lo(self):
        return np.array([self.x - self.w / 2, self.y - self.l / 2, 0.0])

    @property
    def hi(self):
        return np.array([self.x + self.w / 2, self.y + self.l / 2, self.h])

    def corners(self):
        lo, hi = self.lo, self.hi
        return np.array([[x, y, z] for z in (lo[2], hi[2])
                         for x, y in ((lo[0], lo[1]), (hi[0], lo[1]),
                                      (hi[0], hi[1]), (lo[0], hi[1]))])


EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
         (0, 4), (1, 5), (2, 6), (3, 7)]


def scan(parts, sensor_z=1.8, beams=40, elev=(-0.42, 0.06), az_fov=1.9,
         az_steps=260, max_range=60.0, dropout=0.35, obj_dropout=0.15, seed=7):
    """Cast rays. Returns hits (N,3) and which object each hit (-1 = ground).

    `parts` is a list of (Box, object_id). An object made of several boxes
    (a car = body + cabin) gets a believable silhouette with correct occlusion.
    """
    rng = np.random.default_rng(seed)
    e = np.linspace(elev[0], elev[1], beams)
    # beams are denser near the horizon on real sensors
    e = elev[0] + (elev[1] - elev[0]) * np.sqrt((e - elev[0]) / (elev[1] - elev[0]))
    a = np.linspace(-az_fov / 2, az_fov / 2, az_steps)
    E, A = np.meshgrid(e, a, indexing="ij")
    E = E + rng.normal(0, 0.0004, E.shape)
    A = A + rng.normal(0, 0.0008, A.shape)
    d = np.stack([np.cos(E) * np.sin(A), np.cos(E) * np.cos(A), np.sin(E)], -1).reshape(-1, 3)
    o = np.array([0.0, 0.0, sensor_z])

    t_best = np.full(len(d), np.inf)
    who = np.full(len(d), -2)
    with np.errstate(divide="ignore", invalid="ignore"):
        tg = np.where(d[:, 2] < 0, -sensor_z / d[:, 2], np.inf)
    hit = tg < max_range
    t_best[hit], who[hit] = tg[hit], -1

    for b, obj in parts:
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (b.lo - o) / d
            t2 = (b.hi - o) / d
        tmin = np.nanmax(np.minimum(t1, t2), 1)
        tmax = np.nanmin(np.maximum(t1, t2), 1)
        ok = (tmax >= tmin) & (tmin > 0) & (tmin < t_best)
        t_best[ok], who[ok] = tmin[ok], obj

    r = rng.random(len(d))
    keep = (who > -2) & np.where(who >= 0, r > obj_dropout, r > dropout)
    pts = o + d[keep] * t_best[keep, None]
    pts += rng.normal(0, 0.012, pts.shape)
    return pts, who[keep]


def bounds(boxes):
    """Axis-aligned box enclosing several part boxes (the detection box)."""
    lo = np.min([b.lo for b in boxes], 0)
    hi = np.max([b.hi for b in boxes], 0)
    return Box(x=(lo[0] + hi[0]) / 2, y=(lo[1] + hi[1]) / 2,
               w=hi[0] - lo[0], l=hi[1] - lo[1], h=hi[2])


# --- object kits: each returns part boxes around a ground position -------------

def lift(b, z0):
    """A box whose bottom sits at z0 instead of the ground."""
    class Lifted(Box):
        @property
        def lo(self):
            return np.array([self.x - self.w / 2, self.y - self.l / 2, z0])

        @property
        def hi(self):
            return np.array([self.x + self.w / 2, self.y + self.l / 2, z0 + self.h])
    return Lifted(b.x, b.y, b.w, b.l, b.h)


def sedan(x, y):
    return [Box(x, y, 1.85, 4.5, 0.85),
            lift(Box(x, y - 0.25, 1.6, 2.3, 0.6), 0.85)]


def formula_car(x, y):
    parts = [lift(Box(x, y, 0.8, 3.2, 0.45), 0.08),            # tub
             lift(Box(x, y - 1.75, 1.5, 0.35, 0.12), 0.85),     # rear wing
             lift(Box(x, y + 1.75, 1.5, 0.3, 0.08), 0.1),       # front wing
             lift(Box(x, y - 0.1, 0.4, 0.5, 0.35), 0.5)]        # driver/halo
    for dx in (-0.75, 0.75):
        for dy in (-1.2, 1.15):
            parts.append(Box(x + dx, y + dy, 0.35, 0.6, 0.6))  # wheels
    return parts


def person(x, y):
    return [Box(x - 0.1, y, 0.16, 0.25, 0.85), Box(x + 0.1, y, 0.16, 0.25, 0.85),
            lift(Box(x, y, 0.45, 0.28, 0.6), 0.85),
            lift(Box(x, y, 0.22, 0.22, 0.25), 1.48)]


def kiosk(x, y):
    """Tall terminal-like block for the DMV tool, with a screen ledge."""
    return [Box(x, y, 1.4, 1.2, 2.2), lift(Box(x, y + 0.45, 1.4, 0.6, 0.12), 1.3)]


def band_paths(xy, band, widths, colors, cls="pc", clip=None):
    """Encode points as one path per band (absolute colors; simple, no reuse)."""
    out = []
    for b, color in enumerate(colors):
        d = _encode(xy[band == b], clip)
        if d:
            out.append(el("path", {"d": d, "stroke": color, "stroke_width": widths[b],
                                   "stroke_linecap": "round", "class": f"{cls} b{b}"}))
    return "".join(out)


def cloud_symbol(xy, band, nbands, clip=None, id_="cloud"):
    """One reusable <g id> of band paths styled only by CSS variables.

    Draw it with <use href="#cloud" style="--c0:..;--w0:.."> as many times as
    needed (base layer, sweep highlight) without repeating the point data.
    """
    paths = []
    for b in range(nbands):
        d = _encode(xy[band == b], clip)
        if d:
            paths.append(el("path", {"d": d, "class": f"b{b}"}))
    css = "".join(f".b{b}{{stroke:var(--c{b});stroke-width:var(--w{b})}}" for b in range(nbands))
    css += f"#{id_} path{{fill:none;stroke-linecap:round}}"
    return el("g", {"id": id_}, *paths), css


def cloud_vars(colors, widths):
    return ";".join(f"--c{b}:{c};--w{b}:{n(w)}" for b, (c, w) in enumerate(zip(colors, widths)))


def _encode(sel, clip):
    """Zero-length segments with relative moves, sorted so deltas stay short."""
    if clip is not None and len(sel):
        x0, y0, x1, y1 = clip
        m = (sel[:, 0] > x0) & (sel[:, 0] < x1) & (sel[:, 1] > y0) & (sel[:, 1] < y1)
        sel = sel[m]
    if not len(sel):
        return ""
    q = np.round(sel).astype(int)
    q = q[np.lexsort((q[:, 0], q[:, 1] // 6))]       # scanline-ish order
    q = np.unique(q, axis=0) if len(q) < 3 else q
    out = [f"M{q[0][0]} {q[0][1]}h0"]
    for (px, py), (x, y) in zip(q[:-1], q[1:]):
        out.append(f"m{x - px} {y - py}h0".replace(" -", "-"))
    return "".join(out)


def box_wire(cam, box, **a):
    xy, _ = cam.project(box.corners())
    d = "".join(f"M{n(xy[i][0])} {n(xy[i][1])}L{n(xy[j][0])} {n(xy[j][1])}" for i, j in EDGES)
    return el("path", {"d": d, "fill": "none", **a}), xy
