"""Telemetry strip: last push, this week, 30-day trace, languages by bytes.

Styled like a car's data strip. Everything comes from public GitHub data
except "this week", which is data/now.yml (hand-edited). Built daily by
.github/workflows/live.yml through scripts.build_live.
"""
import re
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

from scripts.kit import tokens
from scripts.kit.glyphs import text_path
from scripts.kit.svg import doc, el, n, text

ROOT = Path(__file__).resolve().parents[1]
PROFILE_REPO = "praneethmandalapu"
STALE_DAYS = 21
# markup and notebooks are bytes of output, not code someone wrote by hand
NOT_CODE = {"HTML", "CSS", "SCSS", "Jupyter Notebook", "TeX"}
DENY = re.compile(r"\b(wip|secret|password|passwd|token|api[_ -]?key|private|nsfw)\b|@\S+\.\w+",
                  re.I)
CHAR = 0.6
TRACE_S = 9          # oscilloscope beam period


def clip(s, k):
    return s if len(s) <= k else s[:k - 1].rstrip() + "…"


def wrap(s, k, lines):
    out, cur = [], ""
    for w in s.split():
        if cur and len(cur) + 1 + len(w) > k:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = clip(out[-1] + " …", k)
    return out


def ago(ts, now):
    d = (now.date() - datetime.fromisoformat(ts.replace("Z", "+00:00")).date()).days
    return "today" if d <= 0 else "yesterday" if d == 1 else f"{d} days ago"


def facts_for(data, days, now):
    repos = [r for r in data["repositories"]["nodes"]
             if not r["isPrivate"] and r["name"] != PROFILE_REPO]
    last = next(r for r in repos if r["defaultBranchRef"])
    head = last["defaultBranchRef"]["target"]["history"]["nodes"][0]
    msg = head["messageHeadline"]
    msg = None if DENY.search(msg) else msg

    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            if e["node"]["name"] not in NOT_CODE:
                langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:4]

    last30 = days[-30:]
    now_yml = yaml.safe_load((ROOT / "data/now.yml").read_text())
    upd = now_yml["updated"]
    upd = upd if isinstance(upd, date) else date.fromisoformat(str(upd))
    fresh = (now.date() - upd).days <= STALE_DAYS
    return {
        "repo": last["name"], "when": ago(head["committedDate"], now), "msg": msg,
        "now": now_yml["items"][:3] if fresh else None,
        "trace": [d["count"] for d in last30], "trace_dates": [d["date"] for d in last30],
        "langs": [(k, v / total) for k, v in top],
        "stamp": now.strftime("%Y-%m-%d"),
    }


def cell_label(x, y, s, t, k):
    return text(x, y, s, fill=t["muted"], font_size=13 * k)


def last_push(f, t, x, y, w, k):
    out = [cell_label(x, y, "last push", t, k)]
    d, _ = text_path(f["repo"], 22 * k, x=x, y=y + 36 * k)
    out.append(el("path", {"d": d, "fill": t["ink"]}))
    out.append(text(x, y + 62 * k, f["when"], fill=t["detect"], font_size=15 * k))
    if f["msg"]:
        per = int((w - 10) / (14 * k * CHAR))
        for j, ln in enumerate(wrap(f["msg"], per, 2)):
            out.append(text(x, y + (90 + j * 20) * k, ln, fill=t["muted"], font_size=14 * k))
    return "".join(out)


def this_week(f, t, x, y, w, k):
    out = [cell_label(x, y, "this week", t, k)]
    if not f["now"]:
        out.append(text(x, y + 36 * k, "nothing new logged", fill=t["muted"], font_size=15 * k))
        return "".join(out)
    per = int((w - 22 * k) / (15 * k * CHAR))
    for j, item in enumerate(f["now"]):
        yy = y + (36 + j * 30) * k
        out.append(el("rect", {"x": x, "y": yy - 9 * k, "width": 7 * k, "height": 7 * k,
                               "fill": t["reason"]}))
        out.append(text(x + 18 * k, yy, clip(str(item), per), fill=t["ink"], font_size=15 * k))
    return "".join(out)


def trace(f, t, x, y, w, k):
    vals = f["trace"]
    peak = max(vals)
    top = max(peak, 4)
    gx, gy, gw, gh = x, y + 18 * k, w - 10, 78 * k
    out = [cell_label(x, y, "contributions, last 30 days", t, k)]
    # graticule
    grid = "".join(f"M{n(gx + gw * i / 6)} {n(gy)}V{n(gy + gh)}" for i in range(7))
    grid += "".join(f"M{n(gx)} {n(gy + gh * i / 3)}H{n(gx + gw)}" for i in range(4))
    out.append(el("path", {"d": grid, "stroke": t["grid"], "stroke_width": 1}))
    # sample-and-hold trace
    step = gw / len(vals)
    pts = []
    for i, v in enumerate(vals):
        yy = gy + gh - v / top * (gh - 4)
        pts += [(gx + i * step, yy), (gx + (i + 1) * step, yy)]
    d = "M" + "L".join(f"{n(a)} {n(b)}" for a, b in pts)
    out.append(el("path", {"d": d + f"L{n(gx + gw)} {n(gy + gh)}L{n(gx)} {n(gy + gh)}Z",
                           "fill": t["detect"], "opacity": ".12"}))
    out.append(el("path", {"d": d, "stroke": t["detect"], "stroke_width": 1.8 * k,
                           "fill": "none", "stroke_linejoin": "round"}))
    # beam: a bright dot running along the trace (SMIL, hidden on reduced motion)
    out.append(el("circle", {"r": 3.2 * k, "fill": t["ink"], "class": "smil",
                             "cx": n(pts[0][0]), "cy": n(pts[0][1])},
                  el("animateMotion", {"path": f"M0 0" + "".join(
                      f"L{n(a - pts[0][0])} {n(b - pts[0][1])}" for a, b in pts[1:]),
                      "dur": f"{TRACE_S}s", "repeatCount": "indefinite",
                      "keyPoints": "0;1;1", "keyTimes": "0;.7;1", "calcMode": "linear"})))
    total = sum(vals)
    if peak:
        i = max(range(len(vals)), key=lambda j: (vals[j], j))
        when = datetime.fromisoformat(f["trace_dates"][i]).strftime("%b %-d")
        note = f"peak {peak} on {when} · {total} total"
    else:
        note = "quiet month"
    out.append(text(x, gy + gh + 24 * k, note, fill=t["ink"], font_size=14 * k))
    return "".join(out)


def languages(f, t, x, y, w, k):
    out = [cell_label(x, y, "languages by bytes", t, k)]
    bar_x, bar_w = x + 118 * k, w - 118 * k - 58 * k
    for j, (name, share) in enumerate(f["langs"]):
        yy = y + (34 + j * 24) * k
        out.append(text(x, yy, clip(name, 11), fill=t["ink"], font_size=14 * k))
        out.append(el("rect", {"x": n(bar_x), "y": n(yy - 10 * k), "width": n(bar_w),
                               "height": n(9 * k), "rx": 1.5, "fill": t["grid"]}))
        out.append(el("rect", {"x": n(bar_x), "y": n(yy - 10 * k),
                               "width": n(max(2, bar_w * share)), "height": n(9 * k), "rx": 1.5,
                               "fill": t["detect"]}))
        pct = f"{share * 100:.0f}%" if share >= .01 else "<1%"
        out.append(text(x + w - 10, yy, pct, fill=t["muted"], font_size=14 * k,
                        text_anchor="end"))
    out.append(text(x, y + 140 * k, "markup and notebooks left out", fill=t["muted"],
                    font_size=12 * k))
    return "".join(out)


CELLS = (last_push, this_week, trace, languages)


def strip(f, theme, layout):
    t = tokens.THEMES[theme]
    if layout == "wide":
        W, H, k, pad = 1200, 214, 1, 26
        widths = [260, 310, 320, 310]
        boxes, x = [], 0
        for wd in widths:
            boxes.append((x, 0, wd, H - 30))
            x += wd
    else:
        W, k, pad = 800, 1.55, 30
        ch = 300
        H = 2 * ch + 46
        boxes = [(0, 0, 400, ch), (400, 0, 400, ch), (0, ch, 400, ch), (400, ch, 400, ch)]
    body = [el("rect", {"x": 1, "y": 1, "width": W - 2, "height": H - 2, "rx": 10,
                        "fill": t["panel"], "stroke": t["grid"], "stroke_width": 1.5})]
    seps = ""
    for bx, by, bw, bh in boxes:
        if bx > 0:
            seps += f"M{bx} {by + 18}V{by + bh - 6}"
        if by > 0:
            seps += f"M{bx + 18} {by}H{bx + bw - 18}"
    body.append(el("path", {"d": seps, "stroke": t["grid"], "stroke_width": 1.2}))
    for fn, (bx, by, bw, bh) in zip(CELLS, boxes):
        body.append(fn(f, t, bx + pad, by + pad + 12 * k, bw - 2 * pad + 10, k))
    body.append(text(pad, H - 16 * (1 if layout == "wide" else 1.4),
                     f"public repos only · rebuilt {f['stamp']}",
                     fill=t["muted"], font_size=12 * (1 if layout == "wide" else 1.5)))
    alt = (f"Live telemetry. Last push: {f['repo']}, {f['when']}. "
           + (f"This week: {'; '.join(map(str, f['now']))}. " if f["now"] else "")
           + f"{sum(f['trace'])} public contributions in the last 30 days. Languages by bytes: "
           + ", ".join(f"{a} {b * 100:.0f}%" for a, b in f["langs"]) + ".")
    return doc(W, H, "".join(body), title="Telemetry", desc=alt), alt


def build(data, days, out, now=None):
    now = now or datetime.now(timezone.utc)
    f = facts_for(data, days, now)
    for theme in tokens.THEMES:
        for layout, suffix in (("wide", ""), ("tall", "-portrait")):
            svg, alt = strip(f, theme, layout)
            p = out / f"telemetry-{theme}{suffix}.svg"
            p.write_text(svg)
            print(f"{p.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")
    return alt
