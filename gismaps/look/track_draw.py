"""gismaps.look.track_draw: draw a track from its start to its end, with a glowing head.

A track in a film should grow along its path, not pop in whole. These helpers work on any matplotlib axes and on
plain arrays of x and y (already projected to the axes' units), so every explorer can use them.

    from gismaps.look import track_draw as TD
    f = TD.window(t, 0.2, 0.6)                    # how much of the track is drawn at film position t (0..1)
    TD.draw_track(ax, x, y, f, theme="ocean_deep", icon="whale")
    fr = TD.stagger(len(tracks), t)               # many tracks, one after another, overlapping
    TD.draw_many(ax, tracks, fr, theme="paper_atlas")

``partial`` cuts a path at a fraction of its LENGTH (not of its points), so the head moves at an even pace on the
page; ``heading`` is the direction of travel there, used to turn an icon along the track.
"""
from __future__ import annotations

import numpy as np

from . import themes as T


def ease(t) -> np.ndarray:
    """Smooth step 0..1 (slow start, slow end)."""
    t = np.clip(np.asarray(t, float), 0, 1)
    return t * t * (3 - 2 * t)


def window(t: float, start: float, end: float, smooth: bool = False) -> float:
    """The fraction of a track that is drawn at film position ``t`` when it draws from ``start`` to ``end`` (all 0..1)."""
    f = (float(t) - start) / max(end - start, 1e-9)
    f = min(1.0, max(0.0, f))
    return float(ease(f)) if smooth else f


def stagger(n: int, t: float, overlap: float = 0.6, order=None) -> np.ndarray:
    """Fractions drawn of ``n`` tracks at film position ``t`` when they draw one after another.

    Parameters
    ----------
    n : int
        Number of tracks.
    t : float
        Film position 0..1.
    overlap : float
        0: each track starts when the one before has ended; towards 1: more tracks draw at the same time.
    order : array of int, optional
        Position of each track in the queue (default: the given order).

    Returns
    -------
    numpy.ndarray
        ``n`` fractions 0..1.
    """
    order = np.arange(n) if order is None else np.asarray(order)
    dur = 1.0 / (1 + (n - 1) * (1 - overlap)) if n > 0 else 1.0
    start = order * dur * (1 - overlap)
    return np.clip((t - start) / dur, 0, 1)


def lengths(x, y) -> np.ndarray:
    """Distance along a path at each of its points (a NaN point adds no length)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = np.hypot(np.diff(x), np.diff(y))
    d[~np.isfinite(d)] = 0.0
    return np.r_[0.0, np.cumsum(d)]


def partial(x, y, f: float):
    """The first fraction ``f`` (by length) of a path.

    Returns
    -------
    xs, ys : numpy.ndarray
        The points up to the cut, the last one interpolated to the exact place.
    head : (float, float)
        The cut point (the head of the track).
    heading : float
        Direction of travel at the head in degrees, anticlockwise from "towards +x" with +y UP. On a pixel axes
        whose y runs down, use ``-heading`` (``draw_track`` does this itself).
    """
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) == 0:
        return x, y, (np.nan, np.nan), 0.0
    if len(x) == 1:
        return x, y, (float(x[0]), float(y[0])), 0.0
    s = lengths(x, y)
    total = s[-1]
    f = min(1.0, max(0.0, float(f)))
    if total <= 0:
        return x[:1], y[:1], (float(x[0]), float(y[0])), 0.0
    target = f * total
    i = int(np.searchsorted(s, target, side="right") - 1)
    i = min(max(i, 0), len(x) - 2)
    seg = s[i + 1] - s[i]
    u = 0.0 if seg <= 0 else (target - s[i]) / seg
    hx, hy = x[i] + u * (x[i + 1] - x[i]), y[i] + u * (y[i + 1] - y[i])
    if not (np.isfinite(hx) and np.isfinite(hy)):
        hx, hy = x[i], y[i]
    j = max(0, i - 2)                                         # direction over a few points: a steadier heading
    k = i
    while j < k and not np.isfinite(x[j]):
        j += 1
    heading = float(np.degrees(np.arctan2(hy - y[j], hx - x[j]))) if (hx != x[j] or hy != y[j]) else 0.0
    return np.r_[x[: i + 1], hx], np.r_[y[: i + 1], hy], (float(hx), float(hy)), heading


def draw_track(ax, x, y, f: float = 1.0, theme=None, colour=None, width: float = 2.6, glow: bool | None = None,
               head: bool = True, head_colour=None, head_size: float = 1.0, icon: str | None = None, icon_size: float = 34,
               icon_colour=None, settled_alpha: float = 1.0, zorder: float = 8, clip=None, start_dot: bool = False):
    """Draw the first fraction ``f`` of one track, with a glowing head at its end.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    x, y : arrays
        The path in the axes' units (NaN breaks the line).
    f : float
        Fraction drawn, 0..1. At 0 nothing is drawn; at 1 the head is not drawn unless an icon is asked for.
    theme : str or Theme
        Gives the colours; on a theme with ``glow`` the line and head add soft light around them.
    colour, width : colour, float
        Line colour (default: the theme's track colour) and width in points.
    glow : bool, optional
        Force the glow on or off.
    head, head_colour, head_size : the moving head (a bright dot with a halo), its colour and a size factor
    icon, icon_size, icon_colour : an icon (``gismaps.look.icons``) that rides the head, its size in the units of the
        x axis, and its colour
    settled_alpha : float
        Opacity of the line.
    zorder : float
    clip : matplotlib.patches.Patch, optional
        Clip everything to this patch (the map).
    start_dot : bool
        Mark the start of the track with a small ring.

    Returns
    -------
    dict
        ``{"head": (x, y) or None, "heading": degrees on the page, "artists": [...]}``.
    """
    th = T.get(theme)
    colour = colour or th.track
    glow = th.glow if glow is None else glow
    out = {"head": None, "heading": 0.0, "artists": []}
    if f <= 0 or len(x) < 2:
        return out
    xs, ys, (hx, hy), hd = partial(x, y, f)
    if ax.yaxis_inverted():
        hd = -hd
    arts = []
    if glow:
        arts += ax.plot(xs, ys, color=colour, lw=width * 4.2, alpha=0.08 * settled_alpha, solid_capstyle="round", zorder=zorder - 0.2)
        arts += ax.plot(xs, ys, color=colour, lw=width * 2.2, alpha=0.20 * settled_alpha, solid_capstyle="round", zorder=zorder - 0.1)
    arts += ax.plot(xs, ys, color=colour, lw=width, alpha=settled_alpha, solid_capstyle="round", solid_joinstyle="round", zorder=zorder)
    if start_dot:
        arts.append(ax.scatter([x[0]], [y[0]], s=38, facecolor="none", edgecolor=colour, linewidths=1.6, zorder=zorder + 0.1))
    moving = f < 1.0
    if head and moving and np.isfinite(hx):
        hc = head_colour or th.head
        ground = T.mix(th.bg, th.bg2, 0.5)
        if glow:
            for s, a in ((900, 0.10), (380, 0.22), (130, 0.5)):
                arts.append(ax.scatter([hx], [hy], s=s * head_size ** 2, color=colour, alpha=a, linewidths=0, zorder=zorder + 0.3))
            arts.append(ax.scatter([hx], [hy], s=46 * head_size ** 2, color=hc, linewidths=0, zorder=zorder + 0.5))
        else:
            arts.append(ax.scatter([hx], [hy], s=520 * head_size ** 2, color=colour, alpha=0.16, linewidths=0, zorder=zorder + 0.3))
            arts.append(ax.scatter([hx], [hy], s=190 * head_size ** 2, color=colour, alpha=0.30, linewidths=0, zorder=zorder + 0.35))
            arts.append(ax.scatter([hx], [hy], s=70 * head_size ** 2, color=colour, edgecolor=ground, linewidths=1.4, zorder=zorder + 0.5))
    if icon and np.isfinite(hx) and (moving or head):
        from . import icons

        arts.append(icons.draw(ax, icon, hx, hy, icon_size, colour=icon_colour or th.head, heading=hd,
                               edge=T.mix(th.bg, th.bg2, 0.5), edge_width=1.2, zorder=zorder + 0.8))
    if clip is not None:
        for a in arts:
            a.set_clip_path(clip)
    out.update(head=(hx, hy), heading=hd, artists=arts)
    return out


def draw_many(ax, tracks, fractions, theme=None, colours=None, width: float = 1.6, settled_alpha: float = 0.75,
              glow: bool | None = None, icon: str | None = None, icon_size: float = 30, zorder: float = 7, clip=None,
              head_size: float = 0.8):
    """Draw many tracks, each to its own fraction: finished ones as one fast collection, growing ones with a head.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    tracks : list of (x, y)
        Paths in the axes' units.
    fractions : array
        Fraction drawn of each track (see ``stagger`` and ``window``).
    theme : str or Theme
    colours : list of colours, optional
        One per track (default: the theme's track colour).
    width, settled_alpha : line width in points and opacity of the finished tracks
    glow, icon, icon_size, head_size : as in ``draw_track`` (they apply to the tracks that are still growing)
    zorder, clip : as in ``draw_track``

    Returns
    -------
    list
        The heads of the growing tracks: ``[(index, x, y, heading), ...]``.
    """
    from matplotlib.collections import LineCollection

    th = T.get(theme)
    fr = np.asarray(fractions, float)
    done = [i for i in range(len(tracks)) if fr[i] >= 1.0 and len(tracks[i][0]) > 1]
    if done:
        segs = [np.c_[tracks[i][0], tracks[i][1]] for i in done]
        cols = [colours[i] for i in done] if colours is not None else th.track
        if (th.glow if glow is None else glow):
            g = LineCollection(segs, colors=cols, linewidths=width * 3.0, alpha=0.10 * settled_alpha, zorder=zorder - 0.2, capstyle="round")
            ax.add_collection(g, autolim=False)
            if clip is not None:
                g.set_clip_path(clip)
        lc = LineCollection(segs, colors=cols, linewidths=width, alpha=settled_alpha, zorder=zorder, capstyle="round", joinstyle="round")
        ax.add_collection(lc, autolim=False)
        if clip is not None:
            lc.set_clip_path(clip)
    heads = []
    for i in np.nonzero((fr > 0) & (fr < 1))[0]:
        r = draw_track(ax, tracks[i][0], tracks[i][1], fr[i], theme=th, colour=None if colours is None else colours[i],
                       width=width * 1.35, glow=glow, icon=icon, icon_size=icon_size, zorder=zorder + 1, clip=clip,
                       head_size=head_size)
        if r["head"]:
            heads.append((int(i), r["head"][0], r["head"][1], r["heading"]))
    return heads
