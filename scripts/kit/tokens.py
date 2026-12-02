"""Design tokens shared by every generated asset.

Two themes from one table. `reason` (amber) is reserved for explanation text,
so the page reads as: blue = what the car sees, amber = why.
"""

THEMES = {
    "dark": {
        "ground": "#0F1B26",   # deep survey blue
        "panel": "#13222F",    # card fill, one step up from ground
        "ink": "#D6E2EA",      # text, wireframes
        "muted": "#8BA0AF",    # secondary text
        "grid": "#1E3242",     # road grid, scan rings, hairlines
        "detect": "#7FD3E6",   # bounding boxes, detections, field labels
        "reason": "#F2C14E",   # "why" captions only
        # point height / contribution intensity, low -> high
        "ramp": ["#2A4B7C", "#3C8DAD", "#7BC6A4", "#E2D36B", "#F59E5B"],
    },
    "light": {
        "ground": "#E9EEF1",   # cool plotter paper
        "panel": "#F4F7F9",
        "ink": "#16222D",
        "muted": "#4E6170",
        "grid": "#C9D4DB",
        "detect": "#0F6E86",
        "reason": "#8A5E00",
        "ramp": ["#9DB4CF", "#4F8FB0", "#3E9A78", "#B59A1C", "#C9622A"],
    },
}

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

# Type scale in viewBox units for a 1200-wide canvas.
SCALE = {"display": 64, "title": 28, "body": 18, "caption": 14}

# Pairs that carry text and must meet WCAG AA (4.5:1) on both grounds.
TEXT_PAIRS = [("ink", "ground"), ("muted", "ground"), ("detect", "ground"),
              ("reason", "ground"), ("ink", "panel"), ("muted", "panel"),
              ("detect", "panel"), ("reason", "panel")]


def _lum(hex_):
    h = hex_.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def contrast_report():
    rows = []
    for name, t in THEMES.items():
        for fg, bg in TEXT_PAIRS:
            rows.append((name, fg, bg, round(contrast(t[fg], t[bg]), 2)))
    return rows


if __name__ == "__main__":
    for r in contrast_report():
        flag = "ok " if r[3] >= 4.5 else "LOW"
        print(f"{flag} {r[0]:5} {r[1]:7} on {r[2]:6} {r[3]}")
