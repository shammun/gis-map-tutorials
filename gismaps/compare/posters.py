"""gismaps.compare.posters: comparisons without a slider.

``side_by_side``    two or three maps of the same place next to each other (before, after, and the change), with
                    room under them for a key and a change-statistics panel
``small_multiples`` one small map per year in a grid, with a chart beside it
``single``          one map on a page with the right-hand panels (a land-cover map of one year)

Each takes a ``Stage`` (``gismaps.compare.stage``), the pictures as ``Layer``s and a ``panel`` function
``panel(fr, info)`` that draws the key, the numbers and the charts in the free rectangles ``info["rects"]``.
"""
from __future__ import annotations

from pathlib import Path

from .stage import Stage, chip


def _save(img, path) -> Path:
    from PIL import Image

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(path, optimize=True)
    return path


def side_by_side(st: Stage, layers, path, panel=None, cols: int | None = None, chip_size: float | None = None) -> Path:
    """Two or three maps side by side (landscape: in a row; portrait: stacked), a chip with each map's label, and
    the panel under them. The first map carries the scale bar and the north arrow; every map carries the names."""
    layers = list(layers)
    if not 1 <= len(layers) <= 4:
        raise ValueError("side_by_side takes two to four pictures")
    lay = st.layout("pair")
    n = len(layers)
    if cols is None:
        cols = n if st.orientation == "landscape" else 1
    rects = st.fit(lay["maps"], n, cols=cols, gap=20)
    top = min(r[1] for r in rects) - lay["maps"][1]
    rects = [(r[0], r[1] - top, r[2], r[3]) for r in rects]            # maps to the top of their area: the panel gets the room left
    bottom = max(r[1] + r[3] for r in rects)
    if st.orientation == "landscape":
        for k in ("key", "chart"):
            x, y, w, h = lay[k]
            lay[k] = (x, bottom + 26, w, (y + h) - (bottom + 26))
    small = rects[0][2] < 700
    opts = [dict(scalebar=(i == 0), north=(i == n - 1), locator=(i == n - 1 and not small), north_drop=0.0,
                 most_cities=4 if small else 6, labels=True, chips=("tl",), chip_w=300) for i in range(n)]
    page = st.compose([L.picture for L in layers], rects, opts, kind="pair")
    fr = st.frame_on(page)
    k = min(1.0, rects[0][2] / 900)
    for L, r in zip(layers, rects):
        chip(fr, r, L.label, "tl", size=chip_size or max(17, 25 * k), inset=12)
    if panel:
        panel(fr, dict(kind="pair", left=0, right=n - 1, rects=dict(lay, maps=rects), layers=layers))
    img = fr.image()
    fr.close()
    return _save(img, path)


def small_multiples(st: Stage, layers, path, panel=None, cols: int | None = None, chip_size: float | None = None) -> Path:
    """One small map per picture (a year each) in a grid, with a year chip on each; the first map carries the scale
    bar and the north arrow. The panel (a chart of the classes through the years) sits beside the grid."""
    layers = list(layers)
    if len(layers) < 2:
        raise ValueError("small_multiples needs at least two pictures")
    lay = st.layout("multiples")
    n = len(layers)
    rects = st.fit(lay["maps"], n, cols=cols, gap=12)
    opts = [dict(scalebar=(i == 0), north=(i == n - 1), locator=False, labels=(i == 0), most_cities=3, chips=("tl",), chip_w=160) for i in range(n)]
    page = st.compose([L.picture for L in layers], rects, opts, kind="multiples")
    fr = st.frame_on(page)
    k = min(1.0, rects[0][2] / 700)
    for L, r in zip(layers, rects):
        chip(fr, r, L.label, "tl", size=chip_size or max(15, 24 * k), inset=8)
    if panel:
        panel(fr, dict(kind="multiples", left=0, right=n - 1, rects=dict(lay, maps=rects), layers=layers))
    img = fr.image()
    fr.close()
    return _save(img, path)


def single(st: Stage, layer, path, panel=None, chip_text: bool = True) -> Path:
    """One map on a page (the landscape map rectangle, or the portrait one) with the right-hand panels."""
    lay = st.layout("single")
    rect = st.fit(lay["maps"], 1)[0]
    opts = [dict(north_drop=62 if chip_text else 0, chips=("tl",) if chip_text else ())]
    page = st.compose([layer.picture], [rect], opts)
    fr = st.frame_on(page)
    if chip_text and layer.label:
        chip(fr, rect, layer.label, "tl")
    if panel:
        panel(fr, dict(kind="single", left=0, right=0, rects=dict(lay, maps=rect), layers=[layer]))
    img = fr.image()
    fr.close()
    return _save(img, path)
