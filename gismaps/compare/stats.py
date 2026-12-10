"""gismaps.compare.stats: the numbers of a change, and the panels that show them.

``areas``        km² of each class of a class grid
``transitions``  the from -> to matrix (km²) of two class grids of the same place
``sankey``       a two-column Sankey diagram of that matrix, drawn on the page (ribbons from each class before to each
                 class after; the width of a ribbon is its area)
``from_to_bars`` area of each class before and after as paired bars, with the change in km² and per cent
``bars``         horizontal bars (flooded km² per district, ...)
``series_chart`` a line or stacked-area chart of class areas through the years with a playhead

All panels draw on a ``gismaps.look.mapkit.Frame`` inside a rectangle given in design pixels, in the colours and fonts
of the frame's theme. ``t`` (0..1) grows them in a film.
"""
from __future__ import annotations

import numpy as np

from ..look import themes as T
from .places import cell_km2


def _weights(g: dict, shape) -> np.ndarray:
    return np.repeat(cell_km2(g)[:, None], shape[1], 1)


def areas(a, n: int, g: dict, inside=None) -> np.ndarray:
    """km² of each class 0..n-1 of the class grid ``a`` (negative values = no data, not counted)."""
    a = np.asarray(a)
    ok = (a >= 0) & (a < n)
    if inside is not None:
        ok &= inside
    return np.bincount(a[ok].astype(int), weights=_weights(g, a.shape)[ok], minlength=n)[:n]


def transitions(a, b, n: int, g: dict, inside=None) -> np.ndarray:
    """The from -> to matrix of two class grids in km²: ``M[i, j]`` = area that was class i in ``a`` and is class j in
    ``b``. Cells with no data in either grid are left out."""
    a, b = np.asarray(a), np.asarray(b)
    ok = (a >= 0) & (a < n) & (b >= 0) & (b < n)
    if inside is not None:
        ok &= inside
    idx = a[ok].astype(int) * n + b[ok].astype(int)
    return np.bincount(idx, weights=_weights(g, a.shape)[ok], minlength=n * n).reshape(n, n)


def fmt_km2(v: float) -> str:
    v = float(v)
    if abs(v) >= 1000:
        return f"{v:,.0f} km²"
    if abs(v) >= 10:
        return f"{v:,.0f} km²"
    if abs(v) >= 1:
        return f"{v:,.1f} km²"
    return f"{v:,.2f} km²"


def _ribbon(x0, y0a, y0b, x1, y1a, y1b, n: int = 40):
    """A ribbon between two vertical spans (left [y0a, y0b], right [y1a, y1b]) along smooth S curves."""
    s = np.linspace(0, 1, n)
    h = 3 * s ** 2 - 2 * s ** 3
    xs = x0 + (x1 - x0) * s
    top = y0a + (y1a - y0a) * h
    bot = y0b + (y1b - y0b) * h
    return np.r_[np.c_[xs, top], np.c_[xs[::-1], bot[::-1]]]


def sankey(fr, rect, matrix, labels, colours, t: float = 1.0, left: str = "", right: str = "", min_share: float = 0.004, title: str | None = None,
           size: float = 18, changes_only: bool = False):
    """A two-column Sankey diagram of a from -> to matrix (km²).

    Parameters
    ----------
    fr : Frame; rect : (x, y, w, h) in design pixels
    matrix : n x n km² (rows = before, columns = after); labels, colours : n class names and colours
    t : 0..1, ribbons grow from left to right (films)
    left, right : column headings (e.g. "2017", "2024")
    min_share : classes smaller than this share of the total on both sides are left out
    changes_only : draw only the ribbons of cells that changed class (the stay ribbons are left pale)
    """
    from matplotlib.patches import Polygon, Rectangle

    th = fr.theme
    x, y, w, h = rect
    M = np.asarray(matrix, float)
    tot = M.sum()
    if title:
        fr.fit_text(x, y + 18, title, size + 1, w, role="bold", colour=th.muted)
        y, h = y + 32, h - 32
    if tot <= 0:
        fr.text(x, y + 30, "no area to compare", size, colour=th.muted)
        return
    keep = [i for i in range(len(labels)) if max(M[i].sum(), M[:, i].sum()) / tot >= min_share]
    M = M[np.ix_(keep, keep)]
    labs = [labels[i] for i in keep]
    cols = [colours[i] for i in keep]
    n = len(keep)
    head = 26 if (left or right) else 0
    if head:
        fr.text(x + 0.30 * w, y + 16, left, size, role="bold", colour=th.ink, ha="right")
        fr.text(x + 0.70 * w, y + 16, right, size, role="bold", colour=th.ink, ha="left")
    y0, hh = y + head + 4, h - head - 4
    gap = min(6.0, hh * 0.25 / max(n - 1, 1))
    scale = (hh - gap * (n - 1)) / tot
    bw = 14
    xl, xr = x + 0.30 * w + 4, x + 0.70 * w - 4 - bw
    out_y = {}
    last = {"l": -1e9, "r": -1e9}

    def free(side, yc):
        if yc - last[side] < size * 0.95:
            return False
        last[side] = yc
        return True

    yy = y0
    for i in range(n):
        v = M[i].sum()
        out_y[i] = yy
        fr.ax.add_patch(Rectangle((xl, yy), bw, max(v * scale, 0.6), fc=cols[i], ec="none", zorder=21))
        if v / tot >= 0.012 and free("l", yy + v * scale / 2):
            fr.fit_text(xl - 8, yy + v * scale / 2 + size * 0.32, f"{labs[i]} {fmt_km2(v)}", size - 2, 0.30 * w - 14, colour=th.ink, ha="right")
        yy += v * scale + gap
    in_y = {}
    yy = y0
    for j in range(n):
        v = M[:, j].sum()
        in_y[j] = yy
        fr.ax.add_patch(Rectangle((xr, yy), bw, max(v * scale * min(1.0, t * 1.4), 0.6), fc=cols[j], ec="none", zorder=21))
        if v / tot >= 0.012 and t > 0.6 and free("r", yy + v * scale / 2):
            fr.fit_text(xr + bw + 8, yy + v * scale / 2 + size * 0.32, f"{labs[j]} {fmt_km2(v)}", size - 2, 0.30 * w - 14, colour=th.ink,
                        alpha=min(1.0, (t - 0.6) / 0.4))
        yy += v * scale + gap
    o, ii = dict(out_y), dict(in_y)
    base_a = 0.18 if th.mood == "light" else 0.22
    for i in range(n):
        for j in range(n):
            v = M[i, j]
            if v <= 0:
                continue
            hgt = v * scale
            if hgt < 0.3:
                o[i] += hgt
                ii[j] += hgt
                continue
            same = i == j
            x1 = xl + bw + (xr - xl - bw) * t
            poly = _ribbon(xl + bw, o[i], o[i] + hgt, x1, ii[j], ii[j] + hgt)
            alpha = (base_a if same else 0.62) if changes_only or not same else 0.35
            fr.ax.add_patch(Polygon(poly, closed=True, fc=cols[i] if not same else T.mix(cols[i], th.bg, 0.25), ec="none", alpha=alpha, zorder=20))
            o[i] += hgt
            ii[j] += hgt
    fr.ax.set_xlim(0, fr.W)
    fr.ax.set_ylim(fr.H, 0)


def from_to_bars(fr, rect, before, after, labels, colours, left: str = "before", right: str = "after", t: float = 1.0, title: str | None = None,
                 size: float = 18, most: int = 9, order: str = "change"):
    """Area of each class before and after as two thin bars per class, with the change in km² and per cent.

    ``order`` = "change" (largest change first), "area" (largest area after first) or "given"."""
    from matplotlib.patches import Rectangle

    th = fr.theme
    x, y, w, h = rect
    b, a = np.asarray(before, float), np.asarray(after, float)
    if title:
        fr.fit_text(x, y + 18, title, size + 1, w, role="bold", colour=th.muted)
        y, h = y + 32, h - 32
    idx = [i for i in range(len(labels)) if max(a[i], b[i]) > 0]
    if order == "change":
        idx.sort(key=lambda i: -abs(a[i] - b[i]))
    elif order == "area":
        idx.sort(key=lambda i: -a[i])
    idx = idx[:most]
    if not idx:
        fr.text(x, y + 30, "no area to compare", size, colour=th.muted)
        return
    vmax = max(max(a[i], b[i]) for i in idx) or 1.0
    step = min(44, h / len(idx))
    lab_w = 0.30 * w
    num_w = 0.30 * w
    bar_w = w - lab_w - num_w - 16
    bh = min(9, step * 0.22)
    for k, i in enumerate(idx):
        yy = y + k * step
        fr.fit_text(x, yy + step * 0.55, labels[i], size - 1, lab_w - 8, colour=th.ink)
        bx = x + lab_w
        fr.ax.add_patch(Rectangle((bx, yy + step * 0.30), max(1.0, bar_w * b[i] / vmax), bh, fc=T.mix(colours[i], th.bg, 0.55), ec="none", zorder=20))
        fr.ax.add_patch(Rectangle((bx, yy + step * 0.30 + bh + 2), max(1.0, bar_w * a[i] / vmax * t), bh, fc=colours[i], ec="none", zorder=20))
        d = (a[i] - b[i]) * t
        pct = (d / b[i] * 100) if b[i] > 0 else None
        sign = "+" if d >= 0 else "−"
        txt = f"{sign}{fmt_km2(abs(d))}" + (f" ({sign}{abs(pct):.0f} %)" if pct is not None and abs(pct) < 1000 else " (new)" if pct is None else "")
        fr.fit_text(x + w, yy + step * 0.55, txt, size - 2, num_w, role="num", colour=th.ink if abs(d) > 0 else th.muted, ha="right")
    ly = y + len(idx) * step + 6
    if ly + 18 < rect[1] + rect[3] + 4:
        fr.ax.add_patch(Rectangle((x + lab_w, ly), 22, 8, fc=T.mix(th.muted, th.bg, 0.3), ec="none", zorder=20))
        fr.text(x + lab_w + 28, ly + 9, left, size - 4, colour=th.muted)
        fr.ax.add_patch(Rectangle((x + lab_w + 120, ly), 22, 8, fc=th.ink, ec="none", zorder=20))
        fr.text(x + lab_w + 148, ly + 9, right, size - 4, colour=th.muted)


def bars(fr, rect, rows, t: float = 1.0, title: str | None = None, colour=None, unit: str = "km²", size: float = 19, most: int = 7, fmt=None):
    """Horizontal bars, largest first: ``rows`` = [(label, value, note)]; ``t`` (0..1) grows them (films)."""
    from matplotlib.patches import Rectangle

    th = fr.theme
    x, y, w, h = rect
    if title:
        fr.fit_text(x, y + 18, title, size + 1, w, role="bold", colour=th.muted)
        y, h = y + 34, h - 34
    rows = rows[:most]
    if not rows:
        fr.text(x, y + 30, "nothing to show", size, colour=th.muted)
        return
    vmax = max(r[1] for r in rows) or 1.0
    step = min(46, h / len(rows))
    bar_h = min(16, step * 0.36)
    fmt = fmt or (lambda v: f"{v:,.0f}" if v >= 100 else f"{v:,.1f}")
    for i, (label, v, note) in enumerate(rows):
        yy = y + i * step
        fr.fit_text(x, yy + 17, label, size, w * 0.5, colour=th.ink)
        txt = f"{fmt(v * t)} {unit}" + (f"  ·  {note}" if note and t >= 0.999 else "")
        fr.fit_text(x + w, yy + 17, txt, size - 1, w * 0.48, role="num", colour=th.muted, ha="right")
        fr.ax.add_patch(Rectangle((x, yy + 25), w, bar_h, fc=T.mix(th.bg, th.ink, 0.1), ec="none", zorder=19))
        fr.ax.add_patch(Rectangle((x, yy + 25), max(1.0, w * v / vmax * t), bar_h, fc=colour or th.accent, ec="none", zorder=20))


def series_chart(fr, rect, years, values, labels, colours, now=None, kind: str = "lines", title: str | None = None, size: float = 17,
                 unit: str = "km²", most: int = 6, share: bool = False, xspan=None):
    """Class areas through the years: one line per class (``kind="lines"``, the classes that changed most) or
    stacked shares (``kind="stack"``); a playhead at the year ``now``.

    values : array (n_years, n_classes) of km²."""
    th = fr.theme
    x, y, w, h = rect
    V = np.asarray(values, float)
    yrs = np.asarray(years, float)
    if title:
        fr.fit_text(x, y + 18, title, size + 1, w, role="bold", colour=th.muted)
        y, h = y + 32, h - 32
    ax = fr.inset((x + 8, y + 6, w - 150, h - 40))
    ax.set_zorder(12)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(th.muted)
    ax.tick_params(colors=th.muted, labelsize=size * 0.62 * fr.scale, length=3)
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_fontproperties(th.font("body"))
        lab.set_fontsize(size * 0.62)
    if kind == "stack":
        S = V / np.maximum(V.sum(1, keepdims=True), 1e-9) * 100
        ax.stackplot(yrs, S.T, colors=colours, alpha=0.92, linewidth=0)
        ax.set_ylim(0, 100)
        ax.set_ylabel("% of the map", color=th.muted, fontsize=size * 0.6)
        order = list(range(V.shape[1]))
        endv = S[-1]
    else:
        ch = np.abs(V[-1] - V[0]) + 1e-6 * V.max()
        order = [int(i) for i in np.argsort(-ch)[:most] if V[:, i].max() > 0]
        for i in order:
            vv = V[:, i] / (V.sum(1) / 100) if share else V[:, i]
            ax.plot(yrs, vv, color=colours[i], lw=2.6, solid_capstyle="round")
        ax.set_ylabel("% of the map" if share else unit, color=th.muted, fontsize=size * 0.6)
        endv = {i: (V[-1, i] / V[-1].sum() * 100 if share else V[-1, i]) for i in order}
    span = np.asarray(xspan if xspan is not None else yrs, float)          # (a chart that draws itself keeps the full x axis)
    ax.set_xlim(span[0] - 0.3, span[-1] + 0.3)
    ticks = list(span if len(span) <= 8 else span[:: max(1, len(span) // 6)])
    if span[-1] not in ticks:
        ticks.append(span[-1])
    # year labels never run together (Mato Grosso printed "20222024"): the last year always keeps its label and a
    # label closer than ~1/9 of the axis to the next kept one is dropped
    gap = (span[-1] - span[0]) / 9.0
    keep = [ticks[-1]]
    for v in reversed(ticks[:-1]):
        if keep[-1] - v >= gap:
            keep.append(v)
    ticks = sorted(keep)
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{int(v)}" for v in ticks])
    if now is not None:
        ax.axvline(float(now), color=th.accent, lw=2.0, alpha=0.9)
    ax.grid(axis="y", color=th.graticule, lw=0.6, alpha=0.6)
    # labels at the right end, moved apart so that they do not collide
    if kind != "stack":
        lo, hi = ax.get_ylim()
        ys = []
        for i in order:
            yv = endv[i]
            py = y + 6 + (h - 40) * (1 - (yv - lo) / (hi - lo))
            ys.append([py, i])
        ys.sort()
        for k in range(1, len(ys)):
            if ys[k][0] - ys[k - 1][0] < size * 1.3:
                ys[k][0] = ys[k - 1][0] + size * 1.3
        for py, i in ys:
            fr.fit_text(x + w - 136, py + size * 0.3, labels[i], size - 3, 136, colour=colours[i] if th.mood == "dark" else T.mix(colours[i], th.ink, 0.35))
    return ax
