"""Turn text into SVG path outlines from a bundled OFL font.

SVGs loaded through <img> can't fetch web fonts, so display type is baked
into paths at build time. Renders the same in every browser and the GitHub app.
"""
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONTS = Path(__file__).resolve().parents[2] / "fonts"


@lru_cache(maxsize=None)
def _font(name):
    return TTFont(FONTS / name)


def _kern_pairs(font):
    """Pair kerning from the legacy kern table if present (B612 has none in GPOS we need)."""
    pairs = {}
    if "kern" in font:
        for sub in font["kern"].kernTables:
            pairs.update(sub.kernTable)
    return pairs


def text_path(text, size, font="B612-Bold.ttf", tracking=0.0, x=0.0, y=0.0):
    """Return (d, width) for `text` set at `size` with its baseline at (x, y).

    tracking is in em units (0.02 = 2% of the size added between letters).
    """
    f = _font(font)
    upm = f["head"].unitsPerEm
    scale = size / upm
    cmap = f.getBestCmap()
    gs = f.getGlyphSet()
    hmtx = f["hmtx"]
    kern = _kern_pairs(f)

    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    cursor = 0.0
    prev = None
    for ch in text:
        gname = cmap.get(ord(ch))
        if gname is None:
            gname = ".notdef"
        if prev is not None:
            cursor += kern.get((prev, gname), 0)
        t = TransformPen(pen, (scale, 0, 0, -scale, x + cursor * scale, y))
        gs[gname].draw(t)
        cursor += hmtx[gname][0] + tracking * upm
        prev = gname
    width = (cursor - tracking * upm) * scale
    return pen.getCommands(), width
