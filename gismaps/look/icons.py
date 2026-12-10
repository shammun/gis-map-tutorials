"""gismaps.look.icons: small vector icons drawn as matplotlib paths.

Every icon is drawn here from scratch (curves and simple shapes on a 100 x 100 grid, joined with shapely), in one
style: a filled silhouette with a few cut-outs. No outside icon set is used (see ``data/icons/LICENCES.md``).

    from gismaps.look import icons
    icons.names()                                   # every icon
    p = icons.path("whale")                         # a matplotlib Path in a unit box, centred on (0, 0), y up
    icons.draw(ax, "whale", x, y, size=40, colour="#fff", heading=30)      # on any axes, in data units
    icons.cyclone_for(-18.0)                        # "cyclone_sh": the symbol that spins the right way for a latitude
    fig = icons.sheet("paper_atlas")                # all icons on one sheet

Icons that move (animals, ship, plane) face right (east); ``heading`` turns them along a track without ever putting
them upside down. The cyclone symbol has two forms: ``cyclone_nh`` turns anticlockwise (seen from above, Northern
Hemisphere) and ``cyclone_sh`` clockwise (Southern Hemisphere); the arms trail behind the turning.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache

import numpy as np

_NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
_CMD = re.compile(r"([MLCZmlcz])([^MLCZmlcz]*)")


def _bezier(p0, p1, p2, p3, n: int = 20) -> np.ndarray:
    t = np.linspace(0, 1, n + 1)[1:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * p1 + 3 * (1 - t) * t * t * p2 + (t ** 3) * p3


def outline(d: str) -> np.ndarray:
    """The points of one closed outline written as an SVG path with M, L, C and Z (absolute or relative)."""
    pts, cur = [], np.zeros(2)
    for cmd, args in _CMD.findall(d):
        v = np.array([float(x) for x in _NUM.findall(args)]).reshape(-1, 2) if args.strip() else np.zeros((0, 2))
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M" or c == "L":
            for q in v:
                cur = cur + q if rel else q
                pts.append(cur)
        elif c == "C":
            for k in range(0, len(v), 3):
                a, b, e = (cur + v[k + j] if rel else v[k + j] for j in range(3))
                pts.extend(_bezier(cur, a, b, e))
                cur = e
    return np.array(pts, float)


def _poly(d):
    from shapely.geometry import Polygon

    p = Polygon(outline(d) if isinstance(d, str) else np.asarray(d, float))
    return p if p.is_valid else p.buffer(0)


def _disc(cx, cy, r, ry=None):
    from shapely import affinity
    from shapely.geometry import Point

    c = Point(cx, cy).buffer(1.0, 24)
    return affinity.scale(c, r, r if ry is None else ry, origin=(cx, cy))


def _stroke(points, width, round_cap=True):
    from shapely.geometry import LineString

    return LineString(np.asarray(points, float)).buffer(width / 2, cap_style=1 if round_cap else 2, join_style=1)


def _rect(x, y, w, h):
    from shapely.geometry import box

    return box(x, y, x + w, y + h)


def _union(*g):
    from shapely.ops import unary_union

    return unary_union([q for q in g if q is not None])


def _mirror(g, about=50.0):
    from shapely import affinity

    return affinity.scale(g, -1, 1, origin=(about, 50))


def _rot(g, deg, origin=(50, 50)):
    from shapely import affinity

    return affinity.rotate(g, deg, origin=origin)


# ------------------------------------------------------------------------------------------------- the icon drawings
# Coordinates: a 100 x 100 grid, x to the right, y DOWN (as in SVG). Moving things face right.
def _whale():
    body = _poly("M 93 52 C 93 38 78 30 60 30 C 46 30 34 36 24 44 C 20 47 16 46 13 42 C 11 36 6 31 1 30 "
                 "C 5 36 6 41 6 46 C 5 51 3 56 1 62 C 8 60 13 56 17 54 C 26 62 40 70 58 70 C 76 70 93 64 93 52 Z")
    fin = _poly("M 58 66 C 55 75 48 81 39 84 C 45 77 47 71 47 64 Z")
    spout = _union(_poly("M 70 25 C 68 19 64 15 59 14 C 63 17 65 21 66 25 Z"),
                   _poly("M 73 25 C 75 19 79 15 84 14 C 80 17 78 21 77 25 Z"))
    return _union(body, fin, spout).difference(_disc(80, 49, 2.2))


def _dolphin():
    body = _poly("M 97 47 C 91 44 87 42 82 41 C 78 34 68 28 56 27 C 52 20 46 15 37 13 C 42 19 42 24 40 29 "
                 "C 30 32 20 38 13 47 C 10 46 6 42 1 41 C 5 46 6 50 5 54 C 4 58 3 61 1 65 C 8 62 13 57 16 53 "
                 "C 26 51 38 51 50 53 C 54 59 55 65 52 72 C 60 67 64 61 65 55 C 72 55 80 53 86 51 C 90 51 94 50 97 47 Z")
    return body.difference(_disc(80, 44, 1.8))


def _turtle():
    shell = _disc(46, 50, 25, 19)
    head = _disc(80, 50, 9, 7)
    neck = _rect(66, 46, 10, 8)
    ff = _poly("M 58 34 C 62 22 72 12 86 8 C 82 18 76 28 68 36 Z")
    rf = _poly("M 28 36 C 22 28 16 24 8 24 C 12 30 16 36 22 42 Z")
    tail = _poly("M 22 47 L 12 50 L 22 53 Z")
    g = _union(shell, head, neck, ff, _flip_y(ff), rf, _flip_y(rf), tail)
    marks = _union(_stroke([(46, 34), (46, 66)], 1.6), _stroke([(34, 38), (34, 62)], 1.6), _stroke([(58, 38), (58, 62)], 1.6),
                   _stroke([(26, 50), (66, 50)], 1.6))
    return g.difference(marks.intersection(_disc(46, 50, 21, 15)))


def _flip_y(g):
    from shapely import affinity

    return affinity.scale(g, 1, -1, origin=(50, 50))


def _bird():
    half = _poly("M 93 50 C 86 45 76 44 64 44 C 62 30 54 14 36 3 C 41 18 41 32 45 44 C 34 45 22 44 7 39 L 15 50 Z")
    return _union(half, _flip_y(half))


def _stork():
    body = _poly("M 97 40 L 78 43 C 74 38 68 37 64 41 C 60 46 58 50 54 52 C 40 50 26 52 12 60 L 4 66 L 14 66 "
                 "C 22 68 34 68 44 66 L 43 92 L 46 92 L 49 66 C 56 64 62 60 66 54 C 70 50 72 48 76 47 Z")
    wing = _poly("M 56 52 C 50 36 40 22 24 14 C 30 28 34 42 36 54 Z")
    return _union(body, wing)


def _butterfly():
    up = _poly("M 52 48 C 60 24 80 12 93 19 C 99 30 92 46 76 52 C 66 54 58 52 52 50 Z")
    low = _poly("M 52 52 C 62 54 76 56 84 66 C 88 78 78 89 68 85 C 60 79 54 66 52 54 Z")
    body = _disc(50, 52, 3.2, 21)
    ant = _union(_stroke([(50, 32), (56, 22), (60, 17)], 1.6), _stroke([(50, 32), (44, 22), (40, 17)], 1.6))
    right = _union(up, low)
    spots = _union(_disc(78, 32, 4), _disc(74, 70, 3.4))
    wings = _union(right, _mirror(right)).difference(_union(spots, _mirror(spots)))
    return _union(wings, body, ant)


def _elephant():
    body = _poly("M 12 44 C 14 30 30 24 46 26 C 54 20 66 18 74 22 C 84 24 90 32 90 42 C 90 52 90 62 88 70 "
                 "C 87 76 90 78 93 76 L 96 80 C 90 87 81 85 81 74 C 81 66 81 60 79 56 C 76 58 72 60 68 60 "
                 "L 68 85 L 57 85 L 57 68 C 50 70 42 70 35 68 L 35 85 L 24 85 L 24 66 C 16 62 12 54 12 44 Z")
    tail = _poly("M 13 44 L 6 60 L 9 61 L 16 50 Z")
    ear = _stroke(outline("M 66 26 C 58 30 56 44 64 52 C 68 54 71 50 71 44"), 1.8)
    return _union(body, tail).difference(_union(ear, _disc(81, 36, 1.7)))


def _caribou():
    body = _poly("M 18 46 C 26 40 44 40 58 42 C 62 36 66 31 69 27 L 73 24 C 80 24 86 27 91 31 L 90 35 "
                 "C 85 36 81 36 77 37 C 75 44 73 52 69 57 L 68 90 L 63 90 L 62 61 C 53 63 43 63 35 61 L 33 90 "
                 "L 28 90 L 27 63 C 20 59 16 53 18 46 Z")
    a1 = _union(_stroke(outline("M 71 26 C 69 18 63 11 54 8"), 2.4), _stroke([(64, 14), (60, 6)], 2.2),
                _stroke([(68, 19), (60, 17)], 2.2))
    a2 = _union(_stroke(outline("M 74 25 C 76 17 75 10 71 3"), 2.4), _stroke([(75, 13), (81, 7)], 2.2))
    tail = _poly("M 18 46 L 13 43 L 15 51 Z")
    return _union(body, a1, a2, tail)


def _shark():
    body = _poly("M 97 51 C 88 42 74 38 60 37 L 51 17 C 52 26 50 32 46 38 C 36 40 26 44 18 48 L 3 29 "
                 "C 8 40 10 48 10 52 L 4 68 C 10 63 16 59 20 57 C 30 61 42 63 54 63 L 49 78 C 58 73 64 67 66 63 "
                 "C 78 63 90 59 97 51 Z")
    gills = _union(_stroke([(70, 44), (69, 55)], 1.3), _stroke([(74, 44), (73, 55)], 1.3))
    return body.difference(_union(gills, _disc(86, 47, 1.6)))


def _fish():
    body = _poly("M 94 50 C 82 33 54 29 30 46 L 6 28 C 11 42 11 58 6 72 L 30 54 C 54 71 82 67 94 50 Z")
    fin = _poly("M 62 36 C 58 28 52 25 44 25 C 48 30 50 35 50 39 Z")
    gill = _stroke(outline("M 70 40 C 66 46 66 54 70 60"), 1.5)
    return _union(body, fin).difference(_union(gill, _disc(80, 46, 2.4)))


def _cyclone(sign: int):
    """The tropical-cyclone symbol. ``sign`` +1: anticlockwise turning (Northern Hemisphere), -1: clockwise.

    The disc is the eyewall, the hole is the eye, and the two arms trail behind the turning: going outward along an
    arm you go against the turning."""
    from shapely.geometry import Polygon

    def arm(start_deg):
        th = np.radians(start_deg - sign * np.linspace(0, 115, 40))       # outward = against the turning
        f = np.linspace(0, 1, 40)
        r = 17 + 27 * f ** 0.9
        wd = 15 * (1 - f) ** 0.8
        ox, oy = 50 + (r + wd / 2) * np.cos(th), 50 - (r + wd / 2) * np.sin(th)
        ix, iy = 50 + (r - wd / 2) * np.cos(th), 50 - (r - wd / 2) * np.sin(th)
        return Polygon(np.r_[np.c_[ox, oy], np.c_[ix, iy][::-1]]).buffer(0)

    return _union(_disc(50, 50, 22), arm(90), arm(270)).difference(_disc(50, 50, 8.5))


def _raindrop():
    drop = _poly("M 50 5 C 44 20 22 46 22 63 C 22 80 34 93 50 93 C 66 93 78 80 78 63 C 78 46 56 20 50 5 Z")
    shine = _stroke(outline("M 34 64 C 34 72 39 79 46 82"), 3.2)
    return drop.difference(shine)


def _snowflake():
    arm = _union(_stroke([(50, 50), (50, 6)], 4.6), _stroke([(50, 20), (41, 11)], 3.8), _stroke([(50, 20), (59, 11)], 3.8),
                 _stroke([(50, 33), (43, 26)], 3.4), _stroke([(50, 33), (57, 26)], 3.4))
    return _union(*[_rot(arm, k * 60) for k in range(6)])


def _sun():
    ray = _poly([(47, 4), (53, 4), (51.5, 21), (48.5, 21)])
    return _union(_disc(50, 50, 21), *[_rot(ray, k * 30) for k in range(12)]).difference(
        _disc(50, 50, 16).difference(_disc(50, 50, 13)))


def _wind():
    a = _stroke(np.r_[np.array([(6, 36), (58, 36)]), _arc(58, 26, 10, 90, -150)], 5.5)
    b = _stroke(np.r_[np.array([(6, 52), (78, 52)]), _arc(78, 41, 11, 90, -160)], 5.5)
    c = _stroke(np.r_[np.array([(18, 68), (60, 68)]), _arc(60, 78, 10, -90, 150)], 5.5)
    return _union(a, b, c)


def _arc(cx, cy, r, a0, a1, n=24):
    """Points on a circle from angle a0 to a1 (degrees, anticlockwise positive, drawn in the y-down grid)."""
    t = np.radians(np.linspace(a0, a1, n))
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def _wave():
    x = np.linspace(4, 96, 80)
    one = lambda y0, ph: _stroke(np.c_[x, y0 + 8 * np.sin((x - 4) / 92 * 4 * np.pi + ph)], 6)   # noqa: E731
    return _union(one(34, 0), one(54, 0.6), one(74, 1.2))


def _ship():
    hull = _poly([(4, 62), (96, 62), (84, 84), (16, 84)])
    cabin = _union(_rect(30, 46, 40, 16), _rect(40, 32, 20, 14), _rect(47, 14, 6, 18))
    windows = _union(*[_disc(x, 54, 2.4) for x in (38, 50, 62)])
    return _union(hull, cabin).difference(windows)


def _plane():
    fus = _poly("M 97 50 C 94 45 86 44 78 44 L 22 45 C 12 45 5 47 3 50 C 5 53 12 55 22 55 L 78 56 C 86 56 94 55 97 50 Z")
    wing = _poly([(62, 46), (40, 6), (30, 6), (44, 46)])
    tail = _poly([(18, 46), (8, 28), (2, 28), (8, 46)])
    return _union(fus, wing, _flip_y(wing), tail, _flip_y(tail))


def _building():
    tall = _rect(18, 10, 36, 82)
    low = _rect(54, 40, 30, 52)
    wins = [_rect(x, y, 7, 8) for x in (25, 40) for y in (18, 33, 48, 63)] + [_rect(x, y, 6, 7) for x in (60, 72) for y in (48, 62)]
    return _union(tall, low, _rect(8, 90, 84, 4)).difference(_union(*wins, _rect(32, 78, 8, 14)))


def _river():
    y = np.linspace(4, 96, 60)
    x = 50 + 22 * np.sin(y / 96 * 2.2 * np.pi) * (0.6 + 0.4 * y / 96)
    main = _union(*[_stroke(np.c_[x[i:i + 2], y[i:i + 2]], 4 + 9 * (y[i] / 96)) for i in range(len(y) - 1)])
    trib = _stroke(outline("M 12 20 C 22 30 30 38 44 44"), 3.6)
    return _union(main, trib)


def _mountain():
    big = _poly([(4, 88), (40, 16), (62, 58), (72, 44), (96, 88)])
    snowline = _stroke([(24, 45), (33, 37), (40, 46), (47, 37), (57, 45)], 3.6)
    return big.difference(snowline)


def _thermometer():
    stem = _union(_stroke([(46, 14), (46, 66)], 16), _disc(46, 74, 16))
    inner = _union(_stroke([(46, 40), (46, 70)], 6, False), _disc(46, 74, 9))
    glass = _union(_stroke([(46, 16), (46, 66)], 10), _disc(46, 74, 11.5))
    ticks = _union(*[_rect(62, y, 14 if k % 2 == 0 else 9, 3.4) for k, y in enumerate((18, 28, 38, 48, 58))])
    return _union(stem.difference(glass), inner, ticks)


def _person():
    head = _disc(50, 20, 12)
    body = _poly("M 26 92 C 26 60 30 40 50 40 C 70 40 74 60 74 92 Z")
    return _union(head, body)


def _coin():
    ring = _disc(50, 50, 44).difference(_disc(50, 50, 36).difference(_disc(50, 50, 32)))
    mark = _union(_stroke(outline("M 60 38 C 56 32 44 32 42 40 C 40 50 60 50 58 60 C 56 68 44 68 40 62"), 4.6),
                  _stroke([(50, 26), (50, 74)], 3.6))
    return ring.difference(mark)


def _factory():
    roof = _poly([(8, 90), (8, 52), (30, 38), (30, 52), (52, 38), (52, 52), (74, 38), (74, 90)])
    chimney = _poly([(78, 90), (80, 22), (90, 22), (92, 90)])
    smoke = _union(_disc(80, 14, 6), _disc(70, 9, 5), _disc(60, 7, 3.6))
    wins = _union(*[_rect(x, 66, 10, 10) for x in (16, 36, 56)])
    return _union(roof, chimney, smoke).difference(wins)


def _tree():
    crown = _union(_disc(50, 34, 24), _disc(32, 46, 16), _disc(68, 46, 16), _disc(50, 52, 18))
    trunk = _poly([(45, 60), (55, 60), (58, 92), (42, 92)])
    return _union(crown, trunk)


def _earthquake():
    zig = _stroke([(4, 50), (22, 50), (30, 30), (40, 74), (50, 14), (60, 84), (70, 38), (78, 50), (96, 50)], 4.6)
    ring = lambda r, a: _union(_stroke(_arc(50, 50, r, -a, a), 3.2), _stroke(_arc(50, 50, r, 180 - a, 180 + a), 3.2))  # noqa: E731
    return _union(zig, ring(34, 32), ring(45, 24))


_MAKERS = {
    "whale": _whale, "dolphin": _dolphin, "turtle": _turtle, "bird": _bird, "stork": _stork, "butterfly": _butterfly,
    "elephant": _elephant, "caribou": _caribou, "shark": _shark, "fish": _fish,
    "cyclone_nh": lambda: _cyclone(+1), "cyclone_sh": lambda: _cyclone(-1),
    "raindrop": _raindrop, "snowflake": _snowflake, "sun": _sun, "wind": _wind, "wave": _wave, "ship": _ship,
    "plane": _plane, "building": _building, "river": _river, "mountain": _mountain, "thermometer": _thermometer,
    "person": _person, "coin": _coin, "factory": _factory, "tree": _tree, "earthquake": _earthquake,
}
_ALIAS = {"cyclone": "cyclone_nh", "money": "coin", "vulture": "bird", "osprey": "bird", "deer": "caribou", "quake": "earthquake",
          "drop": "raindrop", "rain": "raindrop", "snow": "snowflake", "city": "building", "people": "person"}
#: icons that travel: they face right and are turned along the track
MOVERS = ("whale", "dolphin", "turtle", "bird", "stork", "butterfly", "elephant", "caribou", "shark", "fish", "ship", "plane")
#: icons seen from above (they may be turned to any heading); the others are side views and are only mirrored and tilted
TOP_VIEW = ("turtle", "bird", "butterfly", "plane")


def names() -> list[str]:
    """The names of all icons."""
    return list(_MAKERS)


def name_of(name: str) -> str:
    """The canonical icon name ("cyclone" -> "cyclone_nh", "money" -> "coin")."""
    k = str(name).strip().lower().replace(" ", "_").replace("-", "_")
    k = _ALIAS.get(k, k)
    if k not in _MAKERS:
        raise ValueError(f"no icon named {name!r}; the icons are {', '.join(_MAKERS)}")
    return k


def cyclone_for(lat: float) -> str:
    """The cyclone symbol for a latitude: ``"cyclone_nh"`` (anticlockwise) north of the Equator, else ``"cyclone_sh"``."""
    return "cyclone_nh" if float(lat) >= 0 else "cyclone_sh"


@lru_cache(maxsize=None)
def path(name: str):
    """One icon as a ``matplotlib.path.Path``.

    Parameters
    ----------
    name : str
        An icon name (``names()``) or an alias ("cyclone", "money", "deer", ...).

    Returns
    -------
    matplotlib.path.Path
        In a box of side 1 centred on (0, 0), y up; holes are sub-paths wound the other way.
    """
    from matplotlib.path import Path
    from shapely.geometry import MultiPolygon
    from shapely.geometry.polygon import orient

    g = _MAKERS[name_of(name)]()
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    verts, codes = [], []
    for p in polys:
        p = orient(p.simplify(0.05), 1.0)
        for ring in [p.exterior, *p.interiors]:
            xy = np.asarray(ring.coords)[:-1]
            verts += [*xy, xy[0]]
            codes += [Path.MOVETO] + [Path.LINETO] * (len(xy) - 1) + [Path.CLOSEPOLY]
    v = np.asarray(verts, float)
    v = np.c_[(v[:, 0] - 50) / 100.0, (50 - v[:, 1]) / 100.0]
    v = v * min(1.0, 0.5 / np.abs(v).max())                  # keep the drawing inside its box
    return Path(v, codes)


def draw(ax, name: str, x: float, y: float, size: float, colour="#000000", heading: float | None = None,
         angle: float = 0.0, edge=None, edge_width: float = 0.0, alpha: float = 1.0, zorder: float = 10, clip=None):
    """Draw one icon on any axes, in data units.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
    name : str
        The icon.
    x, y : float
        Centre, in data units of ``ax``.
    size : float
        Side of the icon's box, in data units of the x axis.
    colour : colour
        Fill.
    heading : float, optional
        Direction of travel on the page in degrees anticlockwise from "to the right" (so 90 = up the page). A
        top-view icon is turned to it; a side-view icon is mirrored when it travels left and tilted by at most 35
        degrees, so it is never upside down. None = no turning.
    angle : float
        Extra turn in degrees, anticlockwise on the page.
    edge, edge_width : colour, float
        Outline colour and width in points (a thin outline in the ground colour keeps an icon readable on a track).
    alpha, zorder : float
    clip : matplotlib.patches.Patch, optional
        Clip to this patch.

    Returns
    -------
    matplotlib.patches.PathPatch
    """
    from matplotlib.patches import PathPatch
    from matplotlib.transforms import Affine2D

    key = name_of(name)
    sx = 1.0
    turn = angle
    if heading is not None:
        h = (float(heading) + 180) % 360 - 180
        if key in TOP_VIEW:
            turn += h
        else:
            if abs(h) > 90:                               # travelling left: mirror, then tilt
                sx = -1.0
                h = (180 - h + 180) % 360 - 180
                turn += -float(np.clip(h, -35, 35))
            else:
                turn += float(np.clip(h, -35, 35))
    ydir = -1.0 if ax.yaxis_inverted() else 1.0           # a pixel axes has y down: keep the icon upright
    xl, yl = ax.get_xlim(), ax.get_ylim()
    bb = ax.get_position()
    fw, fh = ax.figure.get_size_inches()
    ux = abs(xl[1] - xl[0]) / (bb.width * fw)             # data units per inch, x and y
    uy = abs(yl[1] - yl[0]) / (bb.height * fh)
    tr = Affine2D().scale(sx, 1).rotate_deg(turn).scale(size, size * uy / ux * ydir).translate(x, y)
    patch = PathPatch(path(key), transform=tr + ax.transData, facecolor=colour, edgecolor=edge if edge is not None else "none",
                      linewidth=edge_width if edge is not None else 0, alpha=alpha, zorder=zorder, joinstyle="round")
    if clip is not None:
        patch.set_clip_path(clip)
    ax.add_patch(patch)
    return patch


def sheet(theme=None, cols: int = 7, cell: float = 1.5):
    """All icons on one sheet, in the colours of a theme.

    Parameters
    ----------
    theme : str or Theme, optional
    cols : int
        Icons per row.
    cell : float
        Size of one cell in inches.

    Returns
    -------
    matplotlib.figure.Figure
    """
    import matplotlib.pyplot as plt

    from . import themes

    th = themes.get(theme)
    ks = names()
    rows = math.ceil(len(ks) / cols)
    fig = plt.figure(figsize=(cols * cell, rows * cell * 1.12), dpi=110)
    fig.patch.set_facecolor(th.bg)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, cols)
    ax.set_ylim(rows * 1.12, 0)
    ax.axis("off")
    for i, k in enumerate(ks):
        c, r = i % cols, i // cols
        draw(ax, k, c + 0.5, r * 1.12 + 0.46, 0.66, colour=th.accent if k.startswith("cyclone") else th.ink)
        ax.text(c + 0.5, r * 1.12 + 1.0, k.replace("_", " "), ha="center", va="center", color=th.muted, fontsize=9.5,
                fontproperties=th.font("body"))
    return fig
