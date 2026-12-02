"""Tiny SVG builder. Strings in, strings out; no DOM library needed."""
from html import escape

from .tokens import MONO, SANS

REDUCED_MOTION = (
    "@media (prefers-reduced-motion: reduce){*{animation:none!important;"
    "transition:none!important}.smil{display:none}}"
)


def n(v):
    """Compact number formatting: 1 decimal max, no trailing zeros."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def attrs(d):
    out = []
    for k, v in d.items():
        if v is None or v is False:
            continue
        k = k.rstrip("_").replace("_", "-")
        if isinstance(v, float):
            v = n(v)
        out.append(f'{k}="{escape(str(v), quote=True)}"')
    return (" " + " ".join(out)) if out else ""


def el(tag, a=None, *children):
    body = "".join(c for c in children if c)
    a = attrs(a or {})
    return f"<{tag}{a}>{body}</{tag}>" if body else f"<{tag}{a}/>"


def text(x, y, s, **a):
    return el("text", {"x": x, "y": y, **a}, escape(s))


def doc(w, h, body, css="", title=None, desc=None):
    """Full SVG document. `title` doubles as the accessible name."""
    head = ""
    if title:
        head += el("title", None, escape(title))
    if desc:
        head += el("desc", None, escape(desc))
    style = (
        f"text{{font-family:{MONO};white-space:pre}}.sans{{font-family:{SANS}}}"
        + css + REDUCED_MOTION
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n(w)} {n(h)}" '
        f'width="{n(w)}" height="{n(h)}" role="img">'
        f"{head}<style>{style}</style>{body}</svg>"
    )
