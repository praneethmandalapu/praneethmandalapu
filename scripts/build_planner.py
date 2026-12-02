"""Route planner: the contribution calendar as an occupancy grid.

Columns are weeks (time only moves right), rows are weekdays (lanes). The
busiest days become waypoints, visited in date order; A* connects each pair.
Changing lanes costs more than driving straight. The heuristic is the
empty-road cost to the goal, so the search only fans out where several
routes tie: those expanded cells get a faint wash. Captions are generated from the real calendar.
"""
import heapq
from datetime import datetime
from pathlib import Path

from scripts.kit import tokens
from scripts.kit.svg import doc, el, n, text

ROOT = Path(__file__).resolve().parents[1]
K = 8                      # waypoints
STRAIGHT, LANE = 1.0, 1.5  # step costs
SPEED = 150                # px per second while driving
DWELL = 0.6                # s parked at each waypoint
END_HOLD = 3.0             # s parked at today before the loop restarts
LEVELS = {"NONE": None, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def astar(valid, a, b):
    """A* on (col,row) cells; returns (path, expanded set)."""
    def h(c):
        dc, dr = b[0] - c[0], abs(b[1] - c[1])
        return dc * STRAIGHT + min(dr, dc) * (LANE - STRAIGHT) + max(0, dr - dc) * LANE
    openq = [(h(a), 0.0, a)]
    came, g, closed = {a: None}, {a: 0.0}, set()
    while openq:
        _, gc, c = heapq.heappop(openq)
        gc = -gc
        if c in closed:
            continue
        closed.add(c)
        if c == b:
            break
        for dc, dr, cost in ((1, 0, STRAIGHT), (1, -1, LANE), (1, 1, LANE),
                             (0, -1, LANE), (0, 1, LANE)):
            nb = (c[0] + dc, c[1] + dr)
            if nb not in valid or nb[0] > b[0]:
                continue
            ng = gc + cost
            if ng < g.get(nb, 1e9):
                g[nb], came[nb] = ng, c
                heapq.heappush(openq, (ng + h(nb), -ng, nb))
    path, c = [], b
    while c is not None:
        path.append(c)
        c = came[c]
    return path[::-1], closed


def plan(days):
    valid = {(d["col"], d["row"]) for d in days}
    busy = sorted((d for d in days if d["count"]), key=lambda d: (-d["count"], d["date"]))[:K]
    stops = sorted(busy, key=lambda d: d["date"])
    start = (days[0]["col"], 6 if (days[0]["col"], 6) in valid else days[0]["row"])
    goal = (days[-1]["col"], days[-1]["row"])
    seq = [start] + [(d["col"], d["row"]) for d in stops]
    if seq[-1] != goal:
        seq.append(goal)
    route, expanded, marks = [start], set(), [0]
    for a, b in zip(seq, seq[1:]):
        p, ex = astar(valid, a, b)
        route += p[1:]
        expanded |= ex
        marks.append(len(route) - 1)
    return route, expanded - set(route), stops, marks


def timeline(pts, marks, nstops):
    """(seconds, fraction-of-length) keyframes with a dwell at each waypoint."""
    seg = [((x1 - x0) ** 2 + (y1 - y0) ** 2) ** .5 for (x0, y0), (x1, y1) in zip(pts, pts[1:])]
    cum = [0.0]
    for s in seg:
        cum.append(cum[-1] + s)
    L = cum[-1] or 1
    keys, t, arrive = [(0.0, 0.0)], 0.0, []
    for i, m in enumerate(marks[1:], 1):
        f = cum[m] / L
        t += (cum[m] - cum[marks[i - 1]]) / SPEED
        keys.append((t, f))
        arrive.append(t)
        if i <= nstops:
            t += DWELL
            keys.append((t, f))
    D = t + END_HOLD
    keys.append((D, 1.0))
    return keys, arrive, D


def pct(t, D):
    return f"{max(0, min(100, 100 * t / D)):.3f}".rstrip("0").rstrip(".")


def plural(k):
    return f"{k} contribution" + ("" if k == 1 else "s")


def card(days, theme, layout, total):
    t = tokens.THEMES[theme]
    if layout == "tall":
        days = [d for d in days if d["col"] >= days[-1]["col"] - 25]
        c0 = days[0]["col"]
        days = [{**d, "col": d["col"] - c0} for d in days]
    route, expanded, stops, marks = plan(days)
    ncols = days[-1]["col"] + 1
    if layout == "wide":
        W, pitch, cell, k = 1200, 20, 14, 1
    else:
        W, pitch, cell, k = 800, 28, 20, 1.6
    x0 = (W - ncols * pitch) / 2
    gy = 96 * k if layout == "tall" else 84
    H = gy + 7 * pitch + 92 * k

    def cx(c):
        return x0 + c[0] * pitch + pitch / 2

    def cy(c):
        return gy + c[1] * pitch + pitch / 2

    body = [el("rect", {"x": 1, "y": 1, "width": W - 2, "height": H - 2, "rx": 10,
                        "fill": t["panel"], "stroke": t["grid"], "stroke_width": 1.5})]
    span = "last 6 months" if layout == "tall" else "last 12 months"
    head = (f"Public contributions, {span}, as an occupancy grid." if layout == "wide"
            else f"My {span} of public contributions.")
    body.append(text(x0, 34 * k, head, fill=t["ink"], font_size=15 * k))
    body.append(text(x0, 34 * k + 22 * k, f"A* drives through the {len(stops)} busiest days.",
                     fill=t["muted"], font_size=15 * k) if layout == "tall" else
                text(W - x0, 34, f"A* through the {len(stops)} busiest days · lane changes cost more",
                     fill=t["muted"], font_size=13, text_anchor="end"))

    # month ticks
    seen = set()
    for d in days:
        m = d["date"][:7]
        if d["row"] == 0 and m not in seen and d["date"][8:] <= "07":
            seen.add(m)
            body.append(text(x0 + d["col"] * pitch + 2, gy - 10 * k,
                             datetime.fromisoformat(d["date"]).strftime("%b"),
                             fill=t["muted"], font_size=12 * k))

    # cells: free space as outlines, busy days filled on the ramp, expanded as a wash
    off = (pitch - cell) / 2
    runs = {lv: "" for lv in (None, 1, 2, 3, 4)}
    for d in days:
        x, y = x0 + d["col"] * pitch + off, gy + d["row"] * pitch + off
        runs[LEVELS[d["level"]] if d["count"] else None] += f"M{n(x)} {n(y)}h{cell}v{cell}h-{cell}Z"
    wash = "".join(f"M{n(x0 + c * pitch + off)} {n(gy + r * pitch + off)}h{cell}v{cell}h-{cell}Z"
                   for c, r in expanded)
    body.append(el("path", {"d": runs[None], "fill": "none", "stroke": t["grid"],
                            "stroke_width": 1.2}))
    body.append(el("path", {"d": wash, "fill": t["detect"], "opacity": ".16"}))
    for lv in (1, 2, 3, 4):
        if runs[lv]:
            body.append(el("path", {"d": runs[lv], "fill": t["ramp"][lv]}))

    # route
    pts = [(cx(c), cy(c)) for c in route]
    d = "M" + "L".join(f"{n(a)} {n(b)}" for a, b in pts)
    keys, arrive, D = timeline(pts, marks, len(stops))
    body.append(el("path", {"d": d, "fill": "none", "stroke": t["detect"], "stroke_width": 1.6 * k,
                            "stroke_dasharray": f"{n(3 * k)} {n(5 * k)}", "opacity": ".75",
                            "stroke_linejoin": "round"}))
    # keyframe offsets need more precision than n() gives on a 0..1 range
    css = ["@keyframes drive{" + "".join(f"{pct(s, D)}%{{stroke-dashoffset:{1 - f:.4f}}}"
                                         for s, f in keys) + "}",
           f".drv{{stroke-dasharray:1 1;stroke-dashoffset:1;animation:drive {n(D)}s linear infinite}}"]
    body.append(el("path", {"d": d, "fill": "none", "stroke": t["detect"], "stroke_width": 2.6 * k,
                            "stroke_linejoin": "round", "stroke_linecap": "round",
                            "pathLength": 1, "class": "drv smil"}))

    # waypoints: ring at rest, filled from the moment the car arrives
    for i, s in enumerate(stops):
        c = (s["col"], s["row"])
        a = arrive[i]
        css.append(f"@keyframes w{i}{{0%,{pct(a - .01, D)}%{{opacity:0}}{pct(a, D)}%,"
                   f"{pct(D - .3, D)}%{{opacity:1}}100%{{opacity:0}}}}"
                   f".w{i}{{opacity:0;animation:w{i} {n(D)}s linear infinite}}")
        body.append(el("circle", {"cx": n(cx(c)), "cy": n(cy(c)), "r": n(pitch * .52),
                                  "fill": "none", "stroke": t["reason"], "stroke_width": 1.6 * k}))
        body.append(el("circle", {"cx": n(cx(c)), "cy": n(cy(c)), "r": n(pitch * .52),
                                  "fill": t["reason"], "fill_opacity": ".35", "class": f"w{i}"}))
    gx, gyy = pts[-1]
    body.append(text(gx + pitch * .7, gyy + 5 * k, "today", fill=t["muted"],
                     font_size=12 * k) if layout == "wide" else "")

    # car: top-down, follows the route (SMIL); a parked twin shows on reduced motion
    car = (el("rect", {"x": n(-9 * k), "y": n(-5 * k), "width": n(18 * k), "height": n(10 * k),
                       "rx": n(2.5 * k), "fill": t["ink"]})
           + el("rect", {"x": n(1.5 * k), "y": n(-3.5 * k), "width": n(4 * k), "height": n(7 * k),
                         "rx": 1, "fill": t["panel"]}))
    kp = ";".join(f"{f:.4f}" for _, f in keys)
    kt = ";".join(f"{s / D:.4f}" for s, _ in keys)
    body.append(el("g", {"class": "smil"}, car,
                   el("animateMotion", {"path": d, "dur": f"{n(D)}s", "repeatCount": "indefinite",
                                        "rotate": "auto", "keyPoints": kp, "keyTimes": kt,
                                        "calcMode": "linear"})))
    sx, sy = pts[0]
    body.append(el("g", {"class": "still", "transform": f"translate({n(sx)} {n(sy)})"}, car))
    css.append(".still{display:none}@media (prefers-reduced-motion: reduce){.still{display:inline}}")

    # captions: a summary at rest, then one line per waypoint as the car reaches it
    capy = gy + 7 * pitch + 44 * k
    fs = 15 * k
    summary = f"{plural(total)} in the {span}."
    caps = [summary] + [f"waypoint {i + 1} of {len(stops)} · {plural(s['count'])} · {s['date']}"
                        for i, s in enumerate(stops)]
    ends = arrive[1:] + [D]                 # a caption holds until the next arrival
    windows = [None] + [(arrive[i], ends[i]) for i in range(len(stops))]
    for i, (cap, win) in enumerate(zip(caps, windows)):
        color = t["muted"] if i == 0 else t["reason"]
        if win is None:
            first = arrive[0]
            kf = f"0%,{pct(first - .01, D)}%{{opacity:1}}{pct(first, D)}%"
            if len(arrive) > len(stops):    # today is not a waypoint: summary returns there
                back = arrive[-1]
                kf += f",{pct(back - .01, D)}%{{opacity:0}}{pct(back, D)}%,100%{{opacity:1}}"
            else:
                kf += ",100%{opacity:0}"
            cls = "c0"
            css.append(f"@keyframes {cls}{{{kf}}}.{cls}{{animation:{cls} {n(D)}s linear infinite}}")
        else:
            a, b = win
            kf = (f"0%,{pct(a - .01, D)}%{{opacity:0}}{pct(a, D)}%,"
                  f"{pct(b - .01, D)}%{{opacity:1}}{pct(b, D)}%,100%{{opacity:0}}")
            cls = f"c{i}"
            css.append(f"@keyframes {cls}{{{kf}}}.{cls}{{opacity:0;animation:{cls} {n(D)}s linear infinite}}")
        body.append(text(x0, capy, cap, fill=color, font_size=fs, class_=cls))
    alt = (f"Route planner over my public contribution calendar ({span}): {total} contributions. "
           f"An A* planner drives through the {len(stops)} busiest days in date order: "
           + "; ".join(f"{s['date']} ({plural(s['count'])})" for s in stops) + ".")
    return doc(W, H, "".join(body), css="".join(css), title="Route planner", desc=alt), alt


def build(days, out):
    alt = None
    for theme in tokens.THEMES:
        for layout, suffix in (("wide", ""), ("tall", "-portrait")):
            window = days if layout == "wide" else [d for d in days if d["col"] >= days[-1]["col"] - 25]
            total = sum(d["count"] for d in window)
            svg, a = card(days, theme, layout, total)
            alt = alt or a
            p = out / f"planner-{theme}{suffix}.svg"
            p.write_text(svg)
            print(f"{p.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")
    return alt
