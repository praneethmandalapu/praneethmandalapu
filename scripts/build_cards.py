"""Decision-log cards: one per role, decision / because / result.

Wide cards (1200 units) for desktop, tall cards (800 units) for phones.
"""
from pathlib import Path

import yaml

from scripts.kit import tokens
from scripts.kit.glyphs import text_path
from scripts.kit.svg import doc, el, text

ROOT = Path(__file__).resolve().parents[1]
FACTS = yaml.safe_load((ROOT / "data/facts.yml").read_text())
CHAR = 0.6   # monospace advance in em


def wrap(s, size, width):
    """Greedy word wrap for monospace text."""
    per = max(8, int(width / (size * CHAR)))
    lines, cur = [], ""
    for w in s.split():
        if cur and len(cur) + 1 + len(w) > per:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def rows_of(role):
    return [("decision", role["decision"], "ink"),
            ("because", role["because"], "reason"),
            ("result", role["result"], "ink")]


def wide_height(role):
    """Height a wide card needs: the taller of its two columns."""
    pad, size, lh, col, key_w = 36, 19, 28, 420, 120
    rows = [wrap(v, size, 1200 - col - key_w - pad) for _, v, _ in rows_of(role)]
    right = pad + 24 + sum(len(r) * lh + 8 for r in rows) + 40
    title = len(wrap(role["title"], 16, col - pad - 40)[:2])
    left = pad + 62 + 26 * title + 30 + 30
    return max(200, right, left)


def wide(role, t, H):
    W, pad = 1200, 36
    size, lh = 19, 28
    col = 420                       # where the decision rows start
    key_w = 120
    vw = W - col - key_w - pad
    rows = [(k, wrap(v, size, vw), c) for k, v, c in rows_of(role)]

    parts = [el("rect", {"x": 1, "y": 1, "width": W - 2, "height": H - 2, "rx": 8,
                         "fill": t["panel"], "stroke": t["grid"], "stroke_width": 1.5}),
            ]
    d, _ = text_path(role["org"], 30, x=pad + 8, y=pad + 30)
    parts.append(el("path", {"d": d, "fill": t["ink"]}))
    parts.append(text(pad + 10, pad + 62, role["team"], fill=t["muted"], font_size=16))
    parts += [text(pad + 10, pad + 62 + 26 * (i + 1), ln, fill=t["ink"], font_size=16)
              for i, ln in enumerate(wrap(role["title"], 16, col - pad - 40)[:2])]
    parts.append(text(pad + 10, H - pad + 4, role["dates"], fill=t["muted"], font_size=15))

    y = pad + 24
    for key, lines, color in rows:
        parts.append(text(col, y, key, fill=t["detect"], font_size=size))
        for j, ln in enumerate(lines):
            parts.append(text(col + key_w, y + j * lh, ln, fill=t[color], font_size=size))
        y += len(lines) * lh + 8
    parts.append(text(W - pad, H - pad + 4, " · ".join(role["stack"]).lower(),
                      fill=t["muted"], font_size=15, text_anchor="end"))
    return doc(W, H, "".join(parts), title=f"{role['org']}: {role['title']}",
               desc=f"Decision: {role['decision']}. Because: {role['because']}. Result: {role['result']}.")


def tall(role, t):
    W, pad = 800, 32
    size, lh = 30, 40
    body_w = W - 2 * pad - 10
    parts = [el("rect", {"x": 1, "y": 1, "width": W - 2, "height": 0, "rx": 10, "id": "bg",
                         "fill": t["panel"], "stroke": t["grid"], "stroke_width": 2}),
            ]
    d, _ = text_path(role["org"], 44, x=pad + 8, y=pad + 44)
    parts.append(el("path", {"d": d, "fill": t["ink"]}))
    y = pad + 86
    for ln in wrap(role["title"], 25, body_w)[:2]:
        parts.append(text(pad + 10, y, ln, fill=t["ink"], font_size=25))
        y += 34
    parts.append(text(pad + 10, y, role["dates"], fill=t["muted"], font_size=25))
    y += 54
    for key, val, color in rows_of(role):
        parts.append(text(pad + 10, y, key, fill=t["detect"], font_size=size - 4))
        y += lh - 4
        for ln in wrap(val, size, body_w):
            parts.append(text(pad + 10, y, ln, fill=t[color], font_size=size))
            y += lh
        y += 14
    H = y + pad - 14
    svg = "".join(parts).replace('height="0"', f'height="{H - 2}"')
    return doc(W, H, svg, title=f"{role['org']}: {role['title']}",
               desc=f"Decision: {role['decision']}. Because: {role['because']}. Result: {role['result']}.")


def main():
    out = ROOT / "assets/log"
    out.mkdir(parents=True, exist_ok=True)
    H = max(wide_height(r) for r in FACTS["roles"])     # one height for every card
    for role in FACTS["roles"]:
        for theme, t in tokens.THEMES.items():
            for kind, svg in (("", wide(role, t, H)), ("-portrait", tall(role, t))):
                p = out / f"{role['id']}-{theme}{kind}.svg"
                p.write_text(svg)
                print(f"{p.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
