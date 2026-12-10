"""gismaps.look.charts: fifteen kinds of chart for the side panel of a poster or a film, in the colours of a theme.

Every chart takes a matplotlib axes, plain arrays, a theme and ``t`` (0..1): the part of the chart that is drawn, so a
film can grow the chart with its clock. ``t=1`` is the finished chart of a poster.

    from gismaps.look import charts
    charts.names()                                   # the kinds
    fig, ax = plt.subplots()
    charts.ridgeline(ax, x, rows, labels, theme="paper_atlas", t=1.0)
    charts.demo(ax, "bump", theme="risograph")       # any kind with sample numbers (for a gallery)

Kinds: ridgeline, year_clock, horizon, stream, bump, waffle, beeswarm, sparklines, rose, slope, calendar, dumbbell,
gauge, area_stack, timeline. Text sizes are design pixels of a 1920 x 1080 frame (``size``; 1 pixel = 0.72 point).
Colours come from the theme: its categorical colours (safe for colour-blind readers) and its one-direction
sequential map; no rainbow.
"""
from __future__ import annotations

import numpy as np

from . import themes as T

MONTHS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]


# ------------------------------------------------------------------------------------------------------------ helpers
def _txt(ax, x, y, s, th, size=19, role="body", colour=None, ha="left", va="center", **kw):
    fp = th.font(role).copy()
    fp.set_size(size * 0.72)
    return ax.text(x, y, s, fontproperties=fp, color=colour or th.ink, ha=ha, va=va, **kw)


def _blank(ax, xlim=(0, 1), ylim=(0, 1)):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")


def _title(ax, th, title, size):
    if title:
        _txt(ax, 0.0, 1.0, title, th, size, role="bold", va="bottom", transform=ax.transAxes)


def _reveal(n: int, t: float) -> float:
    """Position (in items) reached at fraction t of n items."""
    return float(np.clip(t, 0, 1)) * n


def _cut(x, y, t):
    """A series cut at fraction t of its x range, the last point interpolated."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if t >= 1:
        return x, y
    xe = x[0] + (x[-1] - x[0]) * max(t, 0.0)
    k = int(np.searchsorted(x, xe, side="right"))
    if k <= 0:
        return x[:1], y[:1]
    if k >= len(x):
        return x, y
    ye = np.interp(xe, x, y)
    return np.r_[x[:k], xe], np.r_[y[:k], ye]


def _xticks(ax, th, ticks, y, size, fmt="{:g}", dy=0.0):
    for v in ticks:
        _txt(ax, v, y + dy, fmt.format(v), th, size, colour=th.muted, ha="center", va="top")


# ------------------------------------------------------------------------------------------------------------- charts
def ridgeline(ax, x, rows, labels, theme=None, t: float = 1.0, overlap: float = 1.7, title=None, size: float = 19,
              xticks=None, xfmt="{:g}", highlight: int | None = None, vmax: float | None = None):
    """Ridgeline (joy plot): one filled curve per row, stacked with overlap, drawn on from the left.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    x : array (n,)
        The shared horizontal values (months, days, bins).
    rows : array (m, n)
        One curve per row, top row first; values are scaled by the largest value of all rows (or by ``vmax``, so a
        chart that grows in a film keeps one scale).
    labels : list of str
        One per row, written at the left.
    theme : str or Theme
    t : float
        0..1: the curves are drawn up to this fraction of ``x``.
    overlap : float
        Height of the tallest curve in row spacings.
    title, size, xticks, xfmt : chart title, text size, tick values and their format
    highlight : int, optional
        A row drawn in the accent colour.
    """
    th = T.get(theme)
    x, rows = np.asarray(x, float), np.asarray(rows, float)
    m = len(rows)
    top = float(vmax or np.nanmax(rows) or 1.0)
    ground = T.mix(th.bg, th.bg2, 0.5)
    span = x[-1] - x[0]
    _blank(ax, (x[0] - 0.20 * span, x[-1] + 0.02 * span), (-0.9, m + overlap - 0.6))
    for i in range(m):
        base = m - 1 - i
        xs, ys = _cut(x, rows[i] / top * overlap, t)
        col = th.accent if highlight == i else T.mix(th.stops("seq")[-1], th.stops("seq")[len(th.stops("seq")) // 2], i / max(m - 1, 1))
        ax.fill_between(xs, base, base + ys, color=T.mix(ground, col, 0.55), zorder=2 * i + 2, lw=0)
        ax.plot(xs, base + ys, color=col, lw=1.8, zorder=2 * i + 3)
        ax.plot([x[0], x[-1]], [base, base], color=th.muted, lw=0.6, alpha=0.6, zorder=2 * i + 1)
        _txt(ax, x[0] - 0.03 * span, base + 0.12, labels[i], th, size, ha="right", colour=th.accent if highlight == i else th.ink)
    if xticks is not None:
        for v, s in (xticks.items() if isinstance(xticks, dict) else [(v, xfmt.format(v)) for v in xticks]):
            _txt(ax, v, -0.25, s, th, size * 0.92, colour=th.muted, ha="center", va="top")
    _title(ax, th, title, size)


def year_clock(ax, values, theme=None, t: float = 1.0, hand: float | None = None, labels=MONTHS, title=None, size: float = 19,
               centre: str | None = None, highlight: int | None = None, unit: str = ""):
    """Radial year clock: one bar per month around a circle (January at the top, clockwise), with a clock hand.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    values : array (n,)
        One value per sector (12 months by default); bar length is value / largest value.
    theme : str or Theme
    t : float
        0..1: bars grow to their length as ``t`` goes to 1 (ignored when ``hand`` is given: then bars up to the hand
        are full and the rest are faint).
    hand : float, optional
        Position of the clock hand in sectors (0 = start of January, 6.5 = mid July).
    labels : list of str
        One per sector.
    title, size : chart title and text size
    centre : str, optional
        Text in the middle of the clock (the month or the year).
    highlight : int, optional
        A sector drawn in the accent colour.
    unit : str
        Written after the largest value on the outer ring.
    """
    from matplotlib.patches import Wedge

    th = T.get(theme)
    v = np.asarray(values, float)
    n = len(v)
    top = np.nanmax(v) or 1.0
    _blank(ax, (-1.32, 1.32), (-1.32, 1.32))
    ax.set_aspect("equal", adjustable="box")
    r0, r1 = 0.36, 1.0
    tt = np.linspace(0, 2 * np.pi, 200)
    for rr, lw in ((r0, 0.9), ((r0 + r1) / 2, 0.5), (r1, 0.9)):
        ax.plot(rr * np.cos(tt), rr * np.sin(tt), color=th.muted, lw=lw, alpha=0.6)
    seq = th.stops("seq")
    for i in range(n):
        a1 = 90 - i * 360 / n                     # clockwise from the top
        a0 = a1 - 360 / n
        if hand is None:
            frac, alpha = float(np.clip(t * 1.15 - 0.15 * i / n, 0, 1)), 1.0
        else:
            frac = 1.0
            alpha = 1.0 if i < int(hand) else (0.55 + 0.45 * (hand - int(hand)) if i == int(hand) else 0.22)
        col = th.accent if highlight == i else T.mix(seq[len(seq) // 2], seq[-1], v[i] / top)
        ax.add_patch(Wedge((0, 0), r0 + (r1 - r0) * v[i] / top * frac, a0 + 1.2, a1 - 1.2, width=(r1 - r0) * v[i] / top * frac,
                           fc=col, ec="none", alpha=alpha))
        am = np.radians((a0 + a1) / 2)
        _txt(ax, 1.16 * np.cos(am), 1.16 * np.sin(am), labels[i], th, size, ha="center", colour=th.ink if highlight != i else th.accent)
    if hand is not None:
        a = np.radians(90 - hand * 360 / n)
        ax.plot([0.20 * np.cos(a), 1.06 * np.cos(a)], [0.20 * np.sin(a), 1.06 * np.sin(a)], color=th.accent, lw=2.6, solid_capstyle="round", zorder=6)
        ax.scatter([1.06 * np.cos(a)], [1.06 * np.sin(a)], s=46, color=th.accent, zorder=7, linewidths=0)
    if centre:
        _txt(ax, 0, 0, centre, th, size * 1.25, role="num", ha="center")
    if unit:
        _txt(ax, 0.04, r1 + 0.02, f"{top:g} {unit}", th, size * 0.8, colour=th.muted, va="bottom")
    _title(ax, th, title, size)


def horizon(ax, x, rows, labels, theme=None, t: float = 1.0, bands: int = 3, vmax: float | None = None, title=None,
            size: float = 19, xticks=None, xfmt="{:g}", playhead: bool = True, highlight: int | None = None):
    """Horizon chart: each row is a series folded into colour bands; above zero in one hue, below zero in another.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    x : array (n,)
    rows : array (m, n)
        One series per row (anomalies: positive and negative values).
    labels : list of str
    theme : str or Theme
    t : float
        0..1: the rows are drawn up to this fraction of ``x``; a playhead marks the place.
    bands : int
        Number of bands the range 0..vmax is folded into (darker = further from zero).
    vmax : float, optional
        Value of the top of the last band (default: the largest absolute value).
    title, size, xticks, xfmt, playhead : chart title, text size, ticks, tick format, draw the playhead
    highlight : int, optional
        A row whose label is written in the accent colour.
    """
    th = T.get(theme)
    x, rows = np.asarray(x, float), np.atleast_2d(np.asarray(rows, float))
    m = len(rows)
    vmax = float(vmax or np.nanmax(np.abs(rows)) or 1.0)
    div = th.stops("div")
    ground = T.mix(th.bg, th.bg2, 0.5)
    pos = [T.mix(ground, div[-1], (k + 1) / bands) for k in range(bands)]
    neg = [T.mix(ground, div[0], (k + 1) / bands) for k in range(bands)]
    span = x[-1] - x[0]
    _blank(ax, (x[0] - 0.22 * span, x[-1] + 0.02 * span), (-0.45, m + 0.05))
    for i in range(m):
        base = m - 1 - i
        xs, ys = _cut(x, rows[i], t)
        for k in range(bands):
            lo = k * vmax / bands
            up = np.clip((ys - lo) / (vmax / bands), 0, 1)
            dn = np.clip((-ys - lo) / (vmax / bands), 0, 1)
            ax.fill_between(xs, base, base + 0.86 * up, color=pos[k], lw=0, zorder=2 + k)
            ax.fill_between(xs, base, base + 0.86 * dn, color=neg[k], lw=0, zorder=2 + k)
        ax.plot([x[0], x[-1]], [base, base], color=th.muted, lw=0.7, zorder=1)
        _txt(ax, x[0] - 0.03 * span, base + 0.43, labels[i], th, size, ha="right", role="bold" if highlight == i else "body",
             colour=th.accent if highlight == i else th.ink)
    if playhead and 0 < t < 1:
        xe = x[0] + span * t
        ax.plot([xe, xe], [0, m - 0.05], color=th.accent, lw=1.8, zorder=9)
    if xticks is not None:
        for v, s in (xticks.items() if isinstance(xticks, dict) else [(v, xfmt.format(v)) for v in xticks]):
            _txt(ax, v, -0.08, s, th, size * 0.9, colour=th.muted, ha="center", va="top")
    _title(ax, th, title, size)


def stream(ax, x, ys, labels, theme=None, t: float = 1.0, title=None, size: float = 19, xticks=None, xfmt="{:g}"):
    """Stream graph: stacked bands around a middle line; the thickness of a band is its value.

    ``x`` (n,), ``ys`` (m, n) one band per row, ``labels`` one per band (written on the band where it is thickest).
    ``t`` draws the bands up to that fraction of ``x``.
    """
    th = T.get(theme)
    x, ys = np.asarray(x, float), np.asarray(ys, float)
    total = ys.sum(0)
    half = np.nanmax(total) / 2 or 1.0
    span = x[-1] - x[0]
    _blank(ax, (x[0] - 0.02 * span, x[-1] + 0.02 * span), (-1.18 * half, 1.12 * half))
    k = len(_cut(x, x, t)[0])
    xs = _cut(x, x, t)[0]
    low = -total / 2
    for i in range(len(ys)):
        a = np.interp(xs, x, low)
        b = np.interp(xs, x, low + ys[i])
        ax.fill_between(xs, a, b, color=th.colour(i), lw=0.6, edgecolor=T.mix(th.bg, th.bg2, 0.5), alpha=0.95)
        j = int(np.argmax(ys[i][:max(k - 1, 1)]))
        if ys[i][j] > 0.11 * half and j < k - 1:
            c = th.colour(i)
            _txt(ax, x[j], low[j] + ys[i][j] / 2, labels[i], th, size * 0.9, ha="center",
                 colour="#ffffff" if T.luminance(c) < 0.32 else "#111111")
        low = low + ys[i]
    if xticks is not None:
        _xticks(ax, th, xticks, -1.04 * half, size * 0.9, xfmt)
    _title(ax, th, title, size)


def bump(ax, x, ranks, labels, theme=None, t: float = 1.0, title=None, size: float = 19, highlight=(), xticks=None,
         xfmt="{:g}", values=None, value_fmt="{:.1f}"):
    """Bump chart: rank over time, one line per item, rank 1 at the top.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    x : array (n,)
        Times.
    ranks : array (m, n)
        Rank of each item at each time (1 = first).
    labels : list of str
        One per item, written at the end of its line.
    theme : str or Theme
    t : float
        0..1: lines are drawn up to this fraction of ``x`` and the labels ride the ends.
    highlight : sequence of int
        Items drawn in strong colours; the others are muted (default: the first six items).
    values : array (m, n), optional
        Values written after the label at the end (the last value reached), with ``value_fmt``.
    title, size, xticks, xfmt : chart title, text size, tick values, tick format
    """
    th = T.get(theme)
    x, ranks = np.asarray(x, float), np.asarray(ranks, float)
    m = len(ranks)
    span = x[-1] - x[0]
    _blank(ax, (x[0] - 0.04 * span, x[-1] + 0.50 * span), (m + 0.9, 0.2))
    hl = list(highlight) if len(highlight) else list(range(min(m, 6)))
    for i in range(m):
        xs, ys = _cut(x, ranks[i], t)
        strong = i in hl
        col = th.colour(hl.index(i)) if strong else T.mix(th.muted, T.mix(th.bg, th.bg2, 0.5), 0.45)
        ax.plot(xs, ys, color=col, lw=3.4 if strong else 1.8, solid_capstyle="round", zorder=4 if strong else 2)
        kk = np.searchsorted(x, xs[-1], side="right")
        ax.scatter(x[:kk], ranks[i][:kk], s=34 if strong else 14, color=col, zorder=5 if strong else 3, linewidths=0)
        ax.scatter([xs[-1]], [ys[-1]], s=70 if strong else 30, color=col, zorder=6, linewidths=0)
        lab = labels[i]
        if values is not None:
            lab += "  " + value_fmt.format(float(np.interp(xs[-1], x, np.asarray(values, float)[i])))
        _txt(ax, xs[-1] + 0.035 * span, ys[-1], lab, th, size * (1.0 if strong else 0.9), role="bold" if strong else "body",
             colour=th.ink if strong else th.muted)
    if xticks is not None:
        _xticks(ax, th, xticks, m + 0.5, size * 0.9, xfmt)
    _title(ax, th, title, size)


def waffle(ax, counts, labels, theme=None, t: float = 1.0, cols: int = 10, title=None, size: float = 19, unit: float = 1.0,
           icon: str | None = None, colours=None):
    """Waffle (unit) chart: one square (or icon) per unit, filled in reading order, coloured by group.

    ``counts`` units per group; ``labels`` one per group (shown as a key with the count); ``unit`` how much one square
    stands for; ``t`` fills the squares up to that fraction; ``icon`` draws an icon instead of a square.
    """
    from matplotlib.patches import FancyBboxPatch

    th = T.get(theme)
    c = np.maximum(np.round(np.asarray(counts, float) / unit).astype(int), 0)
    n = int(c.sum())
    rows = int(np.ceil(n / cols)) or 1
    key_rows = len(c)
    _blank(ax, (-0.2, cols + 0.2), (rows + 0.25 + key_rows * 0.9 + 0.4, -0.3))
    ax.set_aspect("equal", adjustable="box", anchor="NW")
    group = np.repeat(np.arange(len(c)), c)
    shown = _reveal(n, t)
    for k in range(n):
        r, q = divmod(k, cols)
        col = (colours[group[k]] if colours else th.colour(group[k]))
        a = 1.0 if k < int(shown) else (shown - int(shown) if k == int(shown) else 0.0)
        if a <= 0:
            ax.add_patch(FancyBboxPatch((q + 0.12, r + 0.12), 0.76, 0.76, boxstyle="round,pad=0,rounding_size=0.12", fc="none",
                                        ec=th.muted, lw=0.5, alpha=0.5))
            continue
        if icon:
            from . import icons

            icons.draw(ax, icon, q + 0.5, r + 0.5, 0.86, colour=col, alpha=a)
        else:
            ax.add_patch(FancyBboxPatch((q + 0.1, r + 0.1), 0.8, 0.8, boxstyle="round,pad=0,rounding_size=0.14", fc=col, ec="none", alpha=a))
    done = np.minimum(np.cumsum(c), int(round(shown))) - np.r_[0, np.cumsum(c)[:-1]]
    for g in range(len(c)):
        y = rows + 0.75 + g * 0.9
        ax.add_patch(FancyBboxPatch((0.1, y - 0.3), 0.6, 0.6, boxstyle="round,pad=0,rounding_size=0.1",
                                    fc=colours[g] if colours else th.colour(g), ec="none"))
        _txt(ax, 1.0, y, f"{labels[g]}", th, size)
        _txt(ax, cols, y, f"{max(int(done[g]), 0) * unit:g}", th, size, role="num", ha="right")
    _title(ax, th, title, size)


def beeswarm(ax, values, groups, labels, theme=None, t: float = 1.0, title=None, size: float = 19, dot: float = 26,
             yticks=None, yfmt="{:g}", ylabel=None, order=None, sizes=None, spread: float | None = None):
    """Beeswarm: every item is one dot at its value; dots that would overlap move sideways within their group.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    values : array (n,)
        The value of each item (vertical).
    groups : array of int (n,)
        Group of each item (one column of the swarm per group).
    labels : list of str
        One per group.
    theme : str or Theme
    t : float
        0..1: the first fraction of the items is shown, in the given order (or ``order``: a rank per item).
    dot : float
        Dot area in points squared; ``sizes`` gives one area per item instead.
    yticks, yfmt, ylabel : value ticks, their format and the axis label
    spread : float, optional
        Sideways step between neighbouring dots, in columns (default 0.052; smaller for many dots)
    """
    th = T.get(theme)
    v, g = np.asarray(values, float), np.asarray(groups, int)
    n, m = len(v), len(labels)
    lo, hi = np.nanmin(v), np.nanmax(v)
    pad = 0.06 * (hi - lo or 1)
    _blank(ax, (-0.95, m - 0.4), (lo - 2.6 * pad, hi + pad))
    xoff = np.zeros(n)
    gap = 0.052 if spread is None else float(spread)
    step_y = (hi - lo or 1) / 34.0                       # dots closer than this in value are spread sideways
    for q in range(m):
        idx = np.nonzero(g == q)[0]
        idx = idx[np.argsort(v[idx])]
        bins = np.floor((v[idx] - lo) / step_y).astype(int)
        for b in np.unique(bins):
            mem = idx[bins == b]
            k = np.arange(len(mem))
            off = ((k + 1) // 2) * np.where(k % 2 == 0, 1, -1) * gap
            xoff[mem] = np.clip(off, -0.44, 0.44)
    rank = np.arange(n) if order is None else np.asarray(order)
    show = rank < _reveal(n, t)
    s = np.full(n, dot) if sizes is None else np.asarray(sizes, float)
    cols = np.array([th.colour(q) for q in g], dtype=object)
    ax.scatter((g + xoff)[show], v[show], s=s[show], c=list(cols[show]), alpha=0.9, linewidths=0.4,
               edgecolors=T.mix(th.bg, th.bg2, 0.5), zorder=3)
    for q in range(m):
        _txt(ax, q, lo - 1.5 * pad, labels[q], th, size * 0.9, ha="center", colour=th.muted)
    for tv in (yticks if yticks is not None else []):
        ax.plot([-0.5, m - 0.5], [tv, tv], color=th.muted, lw=0.5, alpha=0.5, zorder=1)
        _txt(ax, -0.56, tv, yfmt.format(tv), th, size * 0.9, ha="right", colour=th.muted)
    if ylabel:
        _txt(ax, -0.9, hi + pad * 0.2, ylabel, th, size * 0.9, colour=th.muted, va="top", rotation=90, ha="center")
    _title(ax, th, title, size)


def sparklines(ax, x, rows, labels, theme=None, t: float = 1.0, title=None, size: float = 19, fmt="{:.0f}", fill: bool = True,
               shared: bool = False):
    """Small multiples: one small line per row, with its name at the left and its latest value at the right.

    ``x`` (n,), ``rows`` (m, n), ``labels`` one per row; ``t`` draws the lines up to that fraction; ``shared`` uses one
    vertical scale for all rows (default: each row has its own).
    """
    th = T.get(theme)
    x, rows = np.asarray(x, float), np.atleast_2d(np.asarray(rows, float))
    m = len(rows)
    span = x[-1] - x[0]
    _blank(ax, (x[0] - 0.42 * span, x[-1] + 0.30 * span), (-0.15, m + 0.05))
    glo, ghi = np.nanmin(rows), np.nanmax(rows)
    for i in range(m):
        base = m - 1 - i
        lo, hi = (glo, ghi) if shared else (np.nanmin(rows[i]), np.nanmax(rows[i]))
        yn = (rows[i] - lo) / ((hi - lo) or 1.0) * 0.72 + 0.1
        xs, ys = _cut(x, yn, t)
        col = th.colour(i)
        if fill:
            ax.fill_between(xs, base + 0.06, base + ys, color=col, alpha=0.18, lw=0)
        ax.plot(xs, base + ys, color=col, lw=2.2, solid_capstyle="round")
        ax.scatter([xs[-1]], [base + ys[-1]], s=40, color=col, zorder=4, linewidths=0)
        ax.plot([x[0], x[-1]], [base + 0.06, base + 0.06], color=th.muted, lw=0.5, alpha=0.6)
        _txt(ax, x[0] - 0.04 * span, base + 0.45, labels[i], th, size, ha="right")
        _txt(ax, x[-1] + 0.05 * span, base + 0.45, fmt.format(float(np.interp(xs[-1], x, rows[i]))), th, size, role="num", colour=col)
    _title(ax, th, title, size)


def rose(ax, directions, weights=None, theme=None, t: float = 1.0, bins: int = 16, title=None, size: float = 19,
         bands=None, band_labels=None, toward: bool = False, share: bool = True):
    """Direction rose (wind rose): how often each compass direction occurs, as petals; north is up.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    directions : array (n,)
        Degrees clockwise from north. By convention a wind direction is where the wind comes FROM.
    weights : array (n,), optional
        Weight of each item (default 1 each).
    theme : str or Theme
    t : float
        0..1: the petals grow to their length.
    bins : int
        Number of petals (8, 16 or 36).
    bands, band_labels : array (n,) of int and list of str, optional
        A class per item (speed class, season): each petal is stacked by class, classes named in a key.
    toward : bool
        Only changes the note under the rose: "towards" instead of "from".
    share : bool
        Label the rings with the share of all items in per cent.
    """
    from matplotlib.patches import Wedge

    th = T.get(theme)
    d = np.asarray(directions, float) % 360
    w = np.ones_like(d) if weights is None else np.asarray(weights, float)
    b = np.zeros(len(d), int) if bands is None else np.asarray(bands, int)
    nb = int(b.max()) + 1 if len(b) else 1
    width = 360 / bins
    k = np.floor(((d + width / 2) % 360) / width).astype(int)
    tot = np.zeros((bins, nb))
    np.add.at(tot, (k, b), w)
    tot = tot / (w.sum() or 1) * 100
    top = tot.sum(1).max() or 1.0
    ring = [r for r in (2, 5, 10, 20, 25, 50) if top / r <= 3.2][0] if top > 2 else 1
    R = np.ceil(top / ring) * ring
    _blank(ax, (-1.34, 1.34), (-1.42, 1.3))
    ax.set_aspect("equal", adjustable="box")
    tt = np.linspace(0, 2 * np.pi, 200)
    for rr in np.arange(ring, R + 0.1, ring):
        ax.plot(rr / R * np.cos(tt), rr / R * np.sin(tt), color=th.muted, lw=0.6, alpha=0.6)
        if share:
            _txt(ax, rr / R * 0.7071 + 0.02, rr / R * 0.7071 + 0.02, f"{rr:g}%", th, size * 0.74, colour=th.muted, va="bottom")
    for a, lab in ((90, "N"), (0, "E"), (270, "S"), (180, "W")):
        ax.plot([0, 1.02 * np.cos(np.radians(a))], [0, 1.02 * np.sin(np.radians(a))], color=th.muted, lw=0.5, alpha=0.5)
        _txt(ax, 1.17 * np.cos(np.radians(a)), 1.17 * np.sin(np.radians(a)), lab, th, size, role="bold", ha="center")
    seq = th.stops("seq")
    grow = float(np.clip(t, 0, 1))
    for i in range(bins):
        mid = 90 - i * width                               # compass bearing -> maths angle
        r_in = 0.0
        for q in range(nb):
            r_out = r_in + tot[i, q] / R * grow
            if r_out > r_in:
                col = T.mix(seq[len(seq) // 2 - 1], seq[-1], q / max(nb - 1, 1)) if nb > 1 else th.accent
                ax.add_patch(Wedge((0, 0), r_out, mid - width * 0.42, mid + width * 0.42, width=r_out - r_in, fc=col,
                                   ec=T.mix(th.bg, th.bg2, 0.5), lw=0.5))
            r_in = r_out
    if band_labels:
        for q, lab in enumerate(band_labels):
            col = T.mix(seq[len(seq) // 2 - 1], seq[-1], q / max(nb - 1, 1))
            xk = -1.3 + q * (2.6 / len(band_labels))
            ax.scatter([xk + 0.05], [-1.34], s=70, color=col, marker="s", linewidths=0)
            _txt(ax, xk + 0.14, -1.34, lab, th, size * 0.82, colour=th.muted)
    _title(ax, th, title, size)


def slope(ax, left, right, labels, theme=None, t: float = 1.0, left_label="", right_label="", title=None, size: float = 19,
          fmt="{:.0f}", highlight=()):
    """Slope chart: each item is a line from its value at the left time to its value at the right time.

    ``left`` and ``right`` (m,), ``labels`` one per item; ``t`` draws the lines from the left to that fraction;
    ``highlight`` items in strong colours (default: all, cycling the theme's colours). Labels that would collide are
    moved apart.
    """
    th = T.get(theme)
    a, b = np.asarray(left, float), np.asarray(right, float)
    m = len(a)
    lo, hi = min(a.min(), b.min()), max(a.max(), b.max())
    pad = 0.08 * (hi - lo or 1)
    _blank(ax, (-0.62, 1.62), (lo - 1.4 * pad, hi + 1.8 * pad))
    hl = list(highlight) if len(highlight) else list(range(m))
    f = float(np.clip(t, 0, 1))

    def spread(v):                                          # move labels apart so they do not collide
        o = np.argsort(v)
        y = v[o].astype(float).copy()
        gap = (hi - lo + 2 * pad) / 21.0
        for _ in range(60):
            for j in range(1, len(y)):
                if y[j] - y[j - 1] < gap:
                    mid = (y[j] + y[j - 1]) / 2
                    y[j - 1], y[j] = mid - gap / 2, mid + gap / 2
        out = np.empty_like(y)
        out[o] = y
        return out

    ya, yb = spread(a), spread(b)
    for xx in (0, 1):
        ax.plot([xx, xx], [lo - pad * 0.4, hi + pad * 0.4], color=th.muted, lw=0.8, alpha=0.7)
    for i in range(m):
        strong = i in hl
        col = th.colour(hl.index(i)) if strong else T.mix(th.muted, T.mix(th.bg, th.bg2, 0.5), 0.4)
        ax.plot([0, f], [a[i], a[i] + (b[i] - a[i]) * f], color=col, lw=3.0 if strong else 1.5, solid_capstyle="round", zorder=3 if strong else 2)
        ax.scatter([0], [a[i]], s=46, color=col, zorder=4, linewidths=0)
        _txt(ax, -0.05, ya[i], f"{labels[i]}  {fmt.format(a[i])}", th, size * 0.92, ha="right", colour=th.ink if strong else th.muted)
        if f >= 1:
            ax.scatter([1], [b[i]], s=46, color=col, zorder=4, linewidths=0)
            _txt(ax, 1.05, yb[i], f"{fmt.format(b[i])}  {labels[i]}", th, size * 0.92, colour=th.ink if strong else th.muted,
                 role="bold" if strong else "body")
        else:
            ax.scatter([f], [a[i] + (b[i] - a[i]) * f], s=46, color=col, zorder=4, linewidths=0)
    _txt(ax, 0, hi + 1.2 * pad, left_label, th, size, role="bold", ha="center")
    _txt(ax, 1, hi + 1.2 * pad, right_label, th, size, role="bold", ha="center")
    _title(ax, th, title, size)


def calendar(ax, values, row_labels, col_labels=MONTHS, theme=None, t: float = 1.0, title=None, size: float = 19, vmin=None,
             vmax=None, kind: str = "seq", row_step: int = 1, cursor: bool = True, gap: float = 0.08):
    """Calendar heat map: a grid of cells (rows = years, columns = months or weeks), coloured by value.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    values : array (rows, cols)
        NaN cells are left empty.
    row_labels, col_labels : lists of str
        Row labels (every ``row_step``-th is written) and column labels.
    theme : str or Theme
    t : float
        0..1: cells are filled in reading order up to this fraction; ``cursor`` outlines the newest cell.
    vmin, vmax : float, optional
        Colour limits (default: the range of the values; for ``kind="div"`` symmetric about zero).
    kind : {"seq", "div"}
        Sequential colours, or diverging colours centred on zero.
    """
    from matplotlib.patches import Rectangle

    th = T.get(theme)
    v = np.asarray(values, float)
    nr, nc = v.shape
    if kind == "div":
        vmax = float(vmax or np.nanmax(np.abs(v)))
        vmin = -vmax
    else:
        vmin = float(np.nanmin(v) if vmin is None else vmin)
        vmax = float(np.nanmax(v) if vmax is None else vmax)
    cm = th.cmap(kind)
    _blank(ax, (-2.3, nc + 0.2), (nr + 0.2, -max(1.2, nr * 0.075)))
    shown = _reveal(nr * nc, t)
    for r in range(nr):
        for c in range(nc):
            k = r * nc + c
            if k >= shown or not np.isfinite(v[r, c]):
                ax.add_patch(Rectangle((c + gap, r + gap), 1 - 2 * gap, 1 - 2 * gap, fc="none", ec=th.muted, lw=0.3, alpha=0.35))
                continue
            ax.add_patch(Rectangle((c + gap / 2, r + gap / 2), 1 - gap, 1 - gap, fc=cm((v[r, c] - vmin) / ((vmax - vmin) or 1)), ec="none"))
            if cursor and t < 1 and k == int(shown) - 1:
                ax.add_patch(Rectangle((c, r), 1, 1, fc="none", ec=th.accent, lw=2.2, zorder=5))
        if r % row_step == 0:
            _txt(ax, -0.25, r + 0.5, row_labels[r], th, size * 0.86, ha="right", colour=th.muted)
    for c in range(nc):
        _txt(ax, c + 0.5, -max(0.5, nr * 0.03), col_labels[c], th, size * 0.86, ha="center", colour=th.muted)
    _title(ax, th, title, size)
    return cm, vmin, vmax


def dumbbell(ax, a, b, labels, theme=None, t: float = 1.0, a_label="", b_label="", title=None, size: float = 19, fmt="{:.0f}",
             xticks=None, xfmt="{:g}", highlight: int | None = None):
    """Dumbbell chart: for each item a dot at value ``a``, a dot at value ``b`` and a bar between them.

    ``a``, ``b`` (m,), ``labels`` one per item (top row first); ``t`` slides the second dot from ``a`` to ``b``;
    ``a_label`` and ``b_label`` name the two dots in the key; ``highlight`` a row in the accent colour.
    """
    th = T.get(theme)
    a, b = np.asarray(a, float), np.asarray(b, float)
    m = len(a)
    lo, hi = np.nanmin(np.r_[a, b]), np.nanmax(np.r_[a, b])
    if xticks is not None:
        lo, hi = min(lo, min(xticks)), max(hi, max(xticks))
    span = (hi - lo) or 1.0
    _blank(ax, (lo - 0.62 * span, hi + 0.16 * span), (m + 0.5, -1.5))
    f = float(np.clip(t, 0, 1))
    ca, cb = th.muted, th.accent if th.accent != th.ink else th.accent2
    for tv in (xticks if xticks is not None else []):
        ax.plot([tv, tv], [-0.5, m - 0.4], color=th.muted, lw=0.5, alpha=0.5)
        _txt(ax, tv, m - 0.25, xfmt.format(tv), th, size * 0.84, ha="center", va="top", colour=th.muted)
    for i in range(m):
        cur = a[i] + (b[i] - a[i]) * f
        ax.plot([a[i], cur], [i, i], color=T.mix(ca, cb, 0.5), lw=3.4, solid_capstyle="round", zorder=2)
        ax.scatter([a[i]], [i], s=70, facecolor=T.mix(th.bg, th.bg2, 0.5), edgecolor=ca, linewidths=2.0, zorder=3)
        ax.scatter([cur], [i], s=84, color=cb, zorder=4, linewidths=0)
        _txt(ax, lo - 0.05 * span, i, labels[i], th, size * 0.92, ha="right", role="bold" if highlight == i else "body",
             colour=th.accent2 if highlight == i else th.ink)
        _txt(ax, max(cur, a[i]) + 0.06 * span, i, fmt.format(cur), th, size * 0.86, role="num")
    ax.scatter([lo], [-1.0], s=70, facecolor=T.mix(th.bg, th.bg2, 0.5), edgecolor=ca, linewidths=2.0)
    _txt(ax, lo + 0.04 * span, -1.0, a_label, th, size * 0.9, colour=th.muted)
    ax.scatter([lo + 0.42 * span], [-1.0], s=84, color=cb, linewidths=0)
    _txt(ax, lo + 0.46 * span, -1.0, b_label, th, size * 0.9, colour=th.muted)
    _title(ax, th, title, size)


def gauge(ax, value, vmin, vmax, theme=None, t: float = 1.0, label: str = "", unit: str = "", title=None, size: float = 19,
          bands=None, fmt="{:.0f}"):
    """Arc meter (a donut gauge): a three-quarter ring filled up to the value, the number in the middle.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    value, vmin, vmax : float
        The value and the ends of the scale.
    theme : str or Theme
    t : float
        0..1: the fill sweeps from the start to the value.
    label, unit : str
        A line under the number, and the unit after it.
    bands : list of (limit, name), optional
        Class limits marked on the ring with their names (the Saffir-Simpson classes of a wind speed, for example).
    """
    from matplotlib.patches import Wedge

    th = T.get(theme)
    _blank(ax, (-1.3, 1.3), (-1.1, 1.3))
    ax.set_aspect("equal", adjustable="box")
    a0, sweep = 225.0, 270.0                                # from lower left, clockwise, to lower right
    frac = float(np.clip((value - vmin) / (vmax - vmin), 0, 1)) * float(np.clip(t, 0, 1))
    ax.add_patch(Wedge((0, 0), 1.0, a0 - sweep, a0, width=0.2, fc=T.mix(T.mix(th.bg, th.bg2, 0.5), th.muted, 0.28), ec="none"))
    seq = th.stops("seq")
    col = T.mix(seq[len(seq) // 2], seq[-1], frac) if th.accent == th.ink else th.accent
    if frac > 0:
        ax.add_patch(Wedge((0, 0), 1.0, a0 - sweep * frac, a0, width=0.2, fc=col, ec="none"))
    for lim, name in (bands or []):
        fa = (lim - vmin) / (vmax - vmin)
        if 0 <= fa <= 1:
            ang = np.radians(a0 - sweep * fa)
            ax.plot([0.78 * np.cos(ang), 1.03 * np.cos(ang)], [0.78 * np.sin(ang), 1.03 * np.sin(ang)], color=th.ink, lw=1.2)
            _txt(ax, 1.17 * np.cos(ang), 1.17 * np.sin(ang), name, th, size * 0.8, ha="center", colour=th.muted)
    shown = vmin + (value - vmin) * float(np.clip(t, 0, 1))
    _txt(ax, 0, 0.08, fmt.format(shown), th, size * 2.6, role="num", ha="center")
    if unit:
        _txt(ax, 0, -0.32, unit, th, size, ha="center", colour=th.muted)
    if label:
        _txt(ax, 0, -0.86, label, th, size, ha="center", role="bold")
    _title(ax, th, title, size)


def area_stack(ax, x, ys, labels, theme=None, t: float = 1.0, title=None, size: float = 19, xticks=None, xfmt="{:g}",
               yticks=None, yfmt="{:g}", share: bool = False):
    """Stacked areas: bands stacked from zero; the top edge is the total.

    ``x`` (n,), ``ys`` (m, n), ``labels`` one per band (in a key under the chart); ``t`` draws up to that fraction;
    ``share`` scales every column to 100 %.
    """
    th = T.get(theme)
    x, ys = np.asarray(x, float), np.atleast_2d(np.asarray(ys, float))
    if share:
        ys = ys / np.maximum(ys.sum(0), 1e-12) * 100
    top = float(np.nanmax(ys.sum(0)) or 1.0)
    span = x[-1] - x[0]
    _blank(ax, (x[0] - 0.13 * span, x[-1] + 0.03 * span), (-0.30 * top, 1.08 * top))
    xs = _cut(x, x, t)[0]
    low = np.zeros(len(x))
    for i in range(len(ys)):
        ax.fill_between(xs, np.interp(xs, x, low), np.interp(xs, x, low + ys[i]), color=th.colour(i), lw=0.5,
                        edgecolor=T.mix(th.bg, th.bg2, 0.5), alpha=0.92)
        low = low + ys[i]
    ax.plot([x[0], x[-1]], [0, 0], color=th.muted, lw=0.8)
    if 0 < t < 1:
        ax.plot([xs[-1], xs[-1]], [0, top], color=th.accent, lw=1.6)
    for tv in (yticks if yticks is not None else []):
        ax.plot([x[0], x[-1]], [tv, tv], color=th.muted, lw=0.4, alpha=0.5)
        _txt(ax, x[0] - 0.02 * span, tv, yfmt.format(tv), th, size * 0.84, ha="right", colour=th.muted)
    if xticks is not None:
        _xticks(ax, th, xticks, -0.03 * top, size * 0.86, xfmt)
    longest = max(len(str(q)) for q in labels)
    per = 3 if longest <= 12 else (2 if longest <= 16 else 1)
    for i, lab in enumerate(labels):
        xk = x[0] + (i % per) * span / per
        yk = -0.17 * top - (i // per) * 0.085 * top
        ax.scatter([xk + 0.012 * span], [yk], s=64, color=th.colour(i), marker="s", linewidths=0)
        _txt(ax, xk + 0.04 * span, yk, lab, th, size * 0.84, colour=th.muted)
    _title(ax, th, title, size)


def timeline(ax, x, y, theme=None, t: float = 1.0, title=None, size: float = 19, xticks=None, xfmt="{:g}", yticks=None,
             yfmt="{:g}", fill: bool = True, bands=None, unit: str = "", colour=None, marks=None):
    """A line over time with a playhead: the plain chart, in the look of the theme.

    ``x``, ``y`` (n,); ``t`` draws the line up to that fraction and writes the value reached at its head; ``bands`` is a
    list of (value, name) drawn as labelled level lines (class limits); ``marks`` a list of (x, name) of events.
    """
    th = T.get(theme)
    x, y = np.asarray(x, float), np.asarray(y, float)
    lo, hi = min(0.0, np.nanmin(y)), np.nanmax(y)
    if yticks is not None:
        hi = max(hi, max(yticks))
    span, rng = x[-1] - x[0], (hi - lo) or 1.0
    _blank(ax, (x[0] - 0.14 * span, x[-1] + 0.16 * span), (lo - 0.16 * rng, hi + 0.12 * rng))
    col = colour or th.track
    for tv in (yticks if yticks is not None else []):
        ax.plot([x[0], x[-1]], [tv, tv], color=th.muted, lw=0.4, alpha=0.5)
        _txt(ax, x[0] - 0.02 * span, tv, yfmt.format(tv), th, size * 0.84, ha="right", colour=th.muted)
    for lim, name in (bands or []):
        if lo <= lim <= hi:
            ax.plot([x[0], x[-1]], [lim, lim], color=th.muted, lw=0.8, linestyle=(0, (4, 3)))
            _txt(ax, x[-1] + 0.02 * span, lim, name, th, size * 0.8, colour=th.muted)
    xs, ys = _cut(x, y, t)
    ok = np.isfinite(ys)
    if fill:
        ax.fill_between(xs[ok], lo, ys[ok], color=col, alpha=0.16, lw=0)
    ax.plot(xs[ok], ys[ok], color=col, lw=2.6, solid_capstyle="round")
    ax.plot([x[0], x[-1]], [lo, lo], color=th.muted, lw=0.8)
    if ok.any():
        ax.scatter([xs[ok][-1]], [ys[ok][-1]], s=70, color=th.accent, zorder=5, linewidths=0)
        if t < 1:
            _txt(ax, xs[ok][-1], ys[ok][-1] + 0.07 * rng, f"{ys[ok][-1]:.0f}{(' ' + unit) if unit else ''}", th, size, role="num",
                 ha="center", colour=th.accent)
    for mx, name in (marks or []):
        ax.plot([mx, mx], [lo, hi], color=th.accent2, lw=1.0, linestyle=(0, (2, 2)))
        _txt(ax, mx, hi + 0.05 * rng, name, th, size * 0.8, ha="center", colour=th.accent2)
    if xticks is not None:
        for v, s in (xticks.items() if isinstance(xticks, dict) else [(v, xfmt.format(v)) for v in xticks]):
            _txt(ax, v, lo - 0.035 * rng, s, th, size * 0.86, colour=th.muted, ha="center", va="top")
    _title(ax, th, title, size)


KINDS = {"ridgeline": ridgeline, "year_clock": year_clock, "horizon": horizon, "stream": stream, "bump": bump,
         "waffle": waffle, "beeswarm": beeswarm, "sparklines": sparklines, "rose": rose, "slope": slope, "calendar": calendar,
         "dumbbell": dumbbell, "gauge": gauge, "area_stack": area_stack, "timeline": timeline}
SAYS = {
    "ridgeline": "One curve per group, stacked: how a distribution shifts from group to group.",
    "year_clock": "Twelve months around a circle with a clock hand: the season of something.",
    "horizon": "Series folded into colour bands: many rows of ups and downs in little space.",
    "stream": "Bands around a middle line: how the mix of a total changes.",
    "bump": "Rank over time: who overtakes whom.",
    "waffle": "One square per unit: counts you can see and count.",
    "beeswarm": "Every item a dot at its value: the whole distribution, nothing hidden.",
    "sparklines": "One small line per item, side by side: many trends at a glance.",
    "rose": "How often each compass direction occurs: wind, travel, orientation.",
    "slope": "Two moments joined by lines: who rose, who fell, and how steeply.",
    "calendar": "A grid of years by months: seasons and long trends in one picture.",
    "dumbbell": "Two dots and a bar per item: the gap between then and now.",
    "gauge": "One number on an arc with its classes: where a value sits on its scale.",
    "area_stack": "Bands stacked from zero: the parts and the total.",
    "timeline": "A line with a playhead: one value through time.",
}


def names() -> list[str]:
    """The names of all chart kinds."""
    return list(KINDS)


def demo(ax, kind: str, theme=None, t: float = 1.0, size: float = 19):
    """Draw one kind of chart with SAMPLE numbers (made up; for a gallery of the kinds, not for a map).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    kind : str
        One of ``names()``.
    theme : str or Theme
    t : float
        0..1, the part drawn.
    """
    if kind not in KINDS:
        raise ValueError(f"no chart named {kind!r}; the charts are {', '.join(KINDS)}")
    rng = np.random.default_rng(3)
    x = np.arange(1, 13)
    yrs = np.arange(2000, 2024)
    if kind == "ridgeline":
        rows = [np.exp(-0.5 * ((x - (5 + 0.6 * i)) / (1.2 + 0.1 * i)) ** 2) * (1 + 0.2 * i) for i in range(5)]
        ridgeline(ax, x, rows, ["1980s", "1990s", "2000s", "2010s", "2020s"], theme, t, xticks={1: "Jan", 4: "Apr", 7: "Jul", 10: "Oct"}, size=size)
    elif kind == "year_clock":
        year_clock(ax, [1, 1, 2, 5, 9, 6, 4, 3, 5, 11, 12, 4], theme, t, centre="year", size=size)
    elif kind == "horizon":
        rows = [np.cumsum(rng.normal(0, 1, 120)) for _ in range(4)]
        horizon(ax, np.arange(120), [r - r.mean() for r in rows], ["north", "east", "south", "west"], theme, t, size=size)
    elif kind == "stream":
        ys = np.abs(np.cumsum(rng.normal(0, 1, (4, 24)), axis=1)) + 2
        stream(ax, yrs, ys, ["A", "B", "C", "D"], theme, t, xticks=[2000, 2010, 2020], size=size)
    elif kind == "bump":
        val = np.cumsum(rng.normal(1, 1.2, (6, 6)), axis=1) + rng.uniform(0, 6, (6, 1))
        ranks = (-val).argsort(0).argsort(0) + 1
        bump(ax, np.arange(1980, 2040, 10), ranks, ["Ada", "Bo", "Cy", "Di", "Ed", "Flo"], theme, t, xticks=[1980, 2000, 2020], size=size)
    elif kind == "waffle":
        waffle(ax, [14, 9, 6, 3], ["storm", "cat 1-2", "cat 3-4", "cat 5"], theme, t, cols=8, size=size)
    elif kind == "beeswarm":
        g = rng.integers(0, 4, 160)
        beeswarm(ax, 6 + rng.gamma(1.5, 0.5, 160), g, ["60s", "80s", "00s", "20s"], theme, t, yticks=[6, 7, 8, 9], size=size)
    elif kind == "sparklines":
        rows = np.cumsum(rng.normal(0.4, 1, (5, 24)), axis=1) + 20
        sparklines(ax, yrs, rows, ["Dhaka", "Lagos", "Lima", "Oslo", "Perth"], theme, t, size=size)
    elif kind == "rose":
        rose(ax, np.r_[rng.normal(200, 30, 500), rng.uniform(0, 360, 120)], theme=theme, t=t, size=size)
    elif kind == "slope":
        slope(ax, [20, 35, 48, 60, 75], [44, 40, 80, 71, 96], ["Mali", "Chad", "Kenya", "Ghana", "Egypt"], theme, t, "2000", "2023", size=size)
    elif kind == "calendar":
        v = 10 + 4 * np.cos((np.arange(12) - 2) / 12 * 2 * np.pi)[None, :] - 0.12 * np.arange(12)[:, None] + rng.normal(0, 0.3, (12, 12))
        calendar(ax, v, [str(y) for y in range(2013, 2025)], theme=theme, t=t, row_step=2, size=size)
    elif kind == "dumbbell":
        dumbbell(ax, [20, 35, 48, 60, 75], [44, 40, 80, 71, 96], ["Mali", "Chad", "Kenya", "Ghana", "Egypt"], theme, t, "2000", "2023", size=size)
    elif kind == "gauge":
        gauge(ax, 132, 0, 160, theme, t, label="highest wind", unit="knots", bands=[(64, "1"), (96, "3"), (137, "5")], size=size)
    elif kind == "area_stack":
        ys = np.abs(np.cumsum(rng.normal(0.3, 1, (3, 24)), axis=1)) + 3
        area_stack(ax, yrs, ys, ["coal", "gas", "sun"], theme, t, xticks=[2000, 2010, 2020], size=size)
    elif kind == "timeline":
        y = 60 + 50 * np.sin(np.linspace(0, 3, 60)) + rng.normal(0, 4, 60)
        timeline(ax, np.arange(60), y, theme, t, xticks=[0, 20, 40], yticks=[0, 50, 100], unit="kt", size=size)


def sheet(theme=None, t: float = 1.0, cols: int = 5):
    """Every chart kind on one sheet, with sample numbers, in the look of a theme. Returns the figure."""
    import matplotlib.pyplot as plt

    th = T.get(theme)
    ks = names()
    rows = int(np.ceil(len(ks) / cols))
    fig = plt.figure(figsize=(cols * 3.84, rows * 3.3), dpi=100)
    fig.patch.set_facecolor(T.mix(th.bg, th.bg2, 0.5))
    for i, k in enumerate(ks):
        c, r = i % cols, i // cols
        ax = fig.add_axes([(c + 0.06) / cols, 1 - (r + 0.86) / rows, 0.88 / cols, 0.70 / rows])
        ax.set_facecolor("none")
        demo(ax, k, th, t, size=15)
        fig.text((c + 0.06) / cols, 1 - (r + 0.08) / rows, k.replace("_", " "), color=th.accent, fontproperties=th.font("bold"), fontsize=13, va="top")
    return fig
