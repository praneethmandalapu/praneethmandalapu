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


def scan(boxes, sensor_z=1.8, beams=40, elev=(-0.42, 0.06), az_fov=1.9,
         az_steps=260, max_range=60.0, dropout=0.35, seed=7, shapes=None):
    """Cast rays. Returns hits (N,3) and which object each hit (-1 = ground).

    `shapes` optionally maps a box index to a function(points)->bool mask that
    carves the box into a rougher silhouette (a car, a person).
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

    for i, b in enumerate(boxes):
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (b.lo - o) / d
            t2 = (b.hi - o) / d
        tmin = np.nanmax(np.minimum(t1, t2), 1)
        tmax = np.nanmin(np.maximum(t1, t2), 1)
        ok = (tmax >= tmin) & (tmin > 0) & (tmin < t_best)
        if shapes and i in shapes:
            p = o + d * tmin[:, None]
            ok &= shapes[i](p)
        t_best[ok], who[ok] = tmin[ok], i

    keep = (who > -2) & (rng.random(len(d)) > dropout)
    pts = o + d[keep] * t_best[keep, None]
    pts += rng.normal(0, 0.012, pts.shape)
    return pts, who[keep]


def band_paths(xy, band, widths, colors, cls="pc", clip=None):
    """Encode points as one path per band."""
    out = []
    for b, color in enumerate(colors):
        sel = xy[band == b]
        if not len(sel):
            continue
        if clip is not None:
            x0, y0, x1, y1 = clip
            m = (sel[:, 0] > x0) & (sel[:, 0] < x1) & (sel[:, 1] > y0) & (sel[:, 1] < y1)
            sel = sel[m]
        d = "".join(f"M{int(round(x))} {int(round(y))}h0" for x, y in sel)
        out.append(el("path", {"d": d, "stroke": color, "stroke_width": widths[b],
                               "stroke_linecap": "round", "class": f"{cls} b{b}"}))
    return "".join(out)


def box_wire(cam, box, **a):
    xy, _ = cam.project(box.corners())
    d = "".join(f"M{n(xy[i][0])} {n(xy[i][1])}L{n(xy[j][0])} {n(xy[j][1])}" for i, j in EDGES)
    return el("path", {"d": d, "fill": "none", **a}), xy
