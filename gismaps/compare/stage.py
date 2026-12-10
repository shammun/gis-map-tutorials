"""gismaps.compare.stage: the page a comparison is printed on.

A ``Stage`` is a themed page (``gismaps.look.mapkit.Frame``) with one or more maps of the same grid on it and room
for a big number, a chart and a key. A map is a plain picture (an RGB array, one value per grid cell) that the
explorer makes; the stage adds what every good map carries:

* country borders and district lines (Natural Earth, geoBoundaries), city and district names placed without overlap
* a scale bar, a north arrow and a small locator map that shows where on Earth the map is
* the title block, and the credit band with "Map created by ..." and the data credits

The still parts are drawn once (``static``): the page is drawn twice, on a black and on a white map, and the
difference gives the colour and the transparency of everything that lies over the map (lines, names, scale bar).
``compose`` then lays any picture of the grid under them with numpy alone, so a film of hundreds of frames needs only
a handful of matplotlib drawings.
"""
from __future__ import annotations

import math

import numpy as np

from .. import boundaries as B
from .. import credit
from ..look import mapkit as MK
from ..look import themes as T

#: free rectangles of each kind of page, in design pixels (x, y, w, h); "maps" is the area the maps are fitted into
LAYOUT = {
    ("landscape", "single"): dict(maps=(48, 214, 1216, 748), big=(1316, 44, 556, 150), chart=(1316, 232, 556, 330), key=(1316, 590, 556, 132),
                                  thumbs=(1316, 742, 556, 216)),
    ("portrait", "single"): dict(maps=(40, 268, 1000, 900), big=(48, 1196, 420, 150), chart=(500, 1216, 532, 300), key=(48, 1390, 420, 150),
                                 thumbs=(48, 1540, 984, 160)),
    ("landscape", "pair"): dict(maps=(48, 214, 1824, 520), big=(1316, 44, 556, 150), key=(48, 760, 520, 200), chart=(610, 760, 1262, 200),
                                thumbs=None),
    ("portrait", "pair"): dict(maps=(40, 268, 1000, 960), big=(48, 1250, 984, 110), key=(48, 1386, 440, 310), chart=(520, 1386, 512, 310),
                               thumbs=None),
    ("landscape", "multiples"): dict(maps=(48, 214, 1216, 748), big=(1316, 44, 556, 150), chart=(1316, 232, 556, 470), key=(1316, 734, 556, 226),
                                     thumbs=None),
    ("portrait", "multiples"): dict(maps=(40, 268, 1000, 920), big=(48, 1214, 420, 150), chart=(500, 1214, 532, 300), key=(48, 1390, 420, 300),
                                    thumbs=None),
}


def colours_on(theme) -> dict:
    """Plain colours for a theme: the halo of names, a panel tone, the "not seen" tone."""
    th = T.get(theme)
    dark = th.mood == "dark"
    return dict(halo=T.mix(th.bg, "#000000", 0.25) if dark else "#ffffff",
                panel=T.mix(th.bg, th.ink, 0.04) if not dark else T.mix(th.bg, "#000000", 0.2),
                unseen=T.mix(th.bg, th.ink, 0.22))


def paint(rgb: np.ndarray, mask, colour, alpha=1.0) -> np.ndarray:
    """Colour the True cells of ``mask`` on a float RGB picture (in place; returns it). ``alpha`` may be an array."""
    m = np.asarray(mask, bool)
    a = alpha[m][:, None] if isinstance(alpha, np.ndarray) else alpha
    rgb[m] = (1 - a) * rgb[m] + a * T.rgb(colour)
    return rgb


def nice_km(span_km: float) -> float:
    """A round length of about a fifth of the map width, for the scale bar."""
    target = max(span_km / 5, 1e-3)
    p = 10 ** math.floor(math.log10(target))
    return next(v * p for v in (5, 2, 1) if v * p <= target)


class Stage:
    """A page with maps of ``g`` (a grid from ``gismaps.compare.grid``).

    Parameters
    ----------
    where : dict from ``gismaps.compare.locate`` (box, isos, country, label ...)
    g : the grid
    theme : name or Theme (``gismaps.look.themes``); ``background=`` and ``palette=`` replace parts of it
    orientation : "landscape" (1920 x 1080 design pixels) or "portrait" (1080 x 1920)
    scale : output pixels per design pixel (0.5 quick, 1 film, 2 poster)
    title, subtitle, kicker : the title block
    credits : data credit lines (the licences ask for them; they are made smaller, never cut)
    author : the name in "Map created by ..." (None = no line)
    boundaries : "default" (borders + districts), "none", or levels joined by "+" ("country+admin1+admin2")
    names : extra names to print [(name, lat, lon, weight)], heaviest first
    locator, cities : draw the locator map / the biggest cities
    """

    def __init__(self, where, g, theme=None, orientation="landscape", scale=1.0, title="", subtitle=None, kicker=None, credits=(), author=credit.AUTHOR,
                 boundaries="default", names=None, locator=True, cities=True, background=None, palette=None, cache=None, log=print, geo=None):
        if orientation not in ("landscape", "portrait"):
            raise ValueError(f"orientation must be landscape or portrait (got {orientation!r})")
        self.where, self.g = where, g
        self.th = T.get(theme, background=background, palette=palette)
        self.orientation, self.scale = orientation, float(scale)
        self.title, self.subtitle, self.kicker, self.author = title, subtitle, kicker, author
        self.lay = MK.LAYOUTS[orientation]
        self.cache, self.log = cache, log
        self.names_in, self.locator, self.cities = names, locator, cities
        self.geo = geo or self._boundaries(boundaries)
        self.credits_ = list(credits) + self.geo["credits"]
        if self.names_in is None and str(boundaries).lower() != "none" and self.geo["lines"]:
            try:
                self.names_in = self.district_names()
            except Exception:  # noqa: BLE001
                self.names_in = []
        self._statics = {}

    # ------------------------------------------------------------------ layout
    def layout(self, kind: str = "single") -> dict:
        return dict(LAYOUT[(self.orientation, kind)])

    @property
    def aspect(self) -> float:
        """Width / height of the map picture (cells are square on the ground)."""
        ny, nx = self.g["shape"]
        return nx / ny

    def fit(self, area, n: int = 1, cols: int | None = None, gap: float = 18.0, caption: float = 0.0) -> list[tuple]:
        """``n`` map rectangles of the grid's shape, as large as they fit into ``area`` (x, y, w, h), centred.

        ``cols`` = maps per row (None: the arrangement with the largest maps); ``caption`` = room above each map."""
        x, y, w, h = area
        best = None
        for c in ([cols] if cols else range(1, n + 1)):
            r = math.ceil(n / c)
            mw = (w - gap * (c - 1)) / c
            mh = (h - gap * (r - 1)) / r - caption
            if mw <= 0 or mh <= 0:
                continue
            if mw / mh > self.aspect:
                mw = mh * self.aspect
            else:
                mh = mw / self.aspect
            if best is None or mw * mh > best[0]:
                best = (mw * mh, c, r, mw, mh)
        if best is None:
            raise ValueError("the maps do not fit into the area")
        _, c, r, mw, mh = best
        tw, thh = c * mw + gap * (c - 1), r * (mh + caption) + gap * (r - 1)
        x0, y0 = x + (w - tw) / 2, y + (h - thh) / 2
        out = []
        for i in range(n):
            ci, ri = i % c, i // c
            out.append((round(x0 + ci * (mw + gap)), round(y0 + ri * (mh + caption + gap) + caption), round(mw), round(mh)))
        return out

    # ------------------------------------------------------------------ positions
    def xy(self, rect, lon, lat):
        """Longitude/latitude -> design pixels of a map rectangle."""
        w, s, e, n = self.g["box"]
        x, y, mw, mh = rect
        return x + (np.asarray(lon, float) - w) / (e - w) * mw, y + (n - np.asarray(lat, float)) / (n - s) * mh

    def km_per_px(self, rect) -> float:
        w, s, e, n = self.g["box"]
        return (n - s) * 110.574 / rect[3]

    # ------------------------------------------------------------------ lines and names
    def _boundaries(self, boundaries) -> dict:
        w, s, e, n = self.g["box"]
        isos = self.where.get("isos") or []
        want = boundaries
        if boundaries in (None, "default", "auto", ""):
            want = "country+admin2" if (e - w) < 6 else "country+admin1"
        out = dict(lines={}, credits=[], layers=[])
        if str(want).lower() == "none":
            return out
        tol = 0.35 * (e - w) / self.lay["map"][2]
        try:
            r = B.get_many(want, country=isos or None, bbox=(s, n, w, e), cache=self.cache, tolerance=tol, detail="10m" if (e - w) < 8 else "50m",
                           log=lambda *a: None)
        except Exception as ex:  # noqa: BLE001  (no network for the district lines: the map is still made)
            self.log(f"boundaries: not available ({type(ex).__name__}); the map is drawn without them")
            return out
        out["lines"] = r["lines"]
        gb = []
        for lev in r["used"]:
            if lev in ("admin2", "admin3") or "geoBoundaries" in r["credit_of"].get(lev, ""):
                for iso in isos:
                    try:
                        gb.append(f"{iso} ADM{lev[-1]} {B.short_licence(B.licence(iso, 'ADM' + lev[-1], self.cache))}")
                        out["layers"].append((iso, "ADM" + lev[-1]))
                    except Exception:  # noqa: BLE001
                        pass
        out["credits"] = ["Borders: Natural Earth" + (("; district lines and names: geoBoundaries (" + ", ".join(gb) + ")") if gb else "")]
        return out

    def _clip(self, fr, rect):
        from matplotlib.patches import Rectangle

        x, y, w, h = rect
        return Rectangle((x, y), w, h, transform=fr.ax.transData)

    def _draw_lines(self, fr, rect, k: float = 1.0):
        """Borders and district lines, each with a thin halo in the ground colour so that they read on any picture."""
        import matplotlib.patheffects as pe

        th = self.th
        widths = {"coast": 1.3, "country": 1.9, "admin1": 1.2, "admin2": 0.85, "admin3": 0.6}
        halo = colours_on(th)["halo"]
        clip = self._clip(fr, rect)
        # Natural Earth's coastline (1:10m) has vertices kilometres apart: on a map less than ~0.6 degrees wide one
        # straight segment cut across the sea and the city of Derna (2026-11-25). There the picture itself shows the
        # coast, so the coastline is not drawn.
        w0, _s0, e0, _n0 = self.g["box"]
        small = (e0 - w0) < 0.6
        for lev in ("admin3", "admin2", "admin1", "country", "coast"):
            if lev == "coast" and small:
                continue
            lw = widths[lev] * max(0.6, k)
            for ln in self.geo["lines"].get(lev, []):
                x, y = self.xy(rect, ln[:, 0], ln[:, 1])
                art, = fr.ax.plot(x, y, color=th.ink, lw=lw, alpha=0.95 if lev in ("country", "coast") else 0.72, zorder=6, solid_joinstyle="round",
                                  path_effects=[pe.Stroke(linewidth=lw + 1.6, foreground=halo, alpha=0.55), pe.Normal()])
                art.set_clip_path(clip)

    def district_names(self, most: int = 14) -> list:
        """Names of the districts (or first-level regions on a large map) whose middle lies inside the map, largest first."""
        from .. import placenames as P

        w, s, e, n = self.g["box"]
        level = "admin2" if (e - w) < 6 else "admin1"
        out = []
        for iso in self.where.get("isos") or []:
            try:
                us = P.units(iso, level, self.cache) or P.units(iso, "admin1", self.cache)
            except Exception:  # noqa: BLE001
                continue
            for u in us:
                if u.get("name") and w < u["lon"] < e and s < u["lat"] < n:
                    out.append((u["name"], u["lat"], u["lon"], float(u.get("area", 0) or 0)))
        out.sort(key=lambda t: -t[3])
        return out[:most]

    def _labels(self, fr, rect, keep_out=(), k: float = 1.0, most_cities: int = 7):
        """City names with dots (biggest first), then the given names, then countries and seas: each placed only where
        it does not touch one already placed or a rectangle of ``keep_out``."""
        th = self.th
        x0, y0, mw, mh = rect
        r = fr.fig.canvas.get_renderer()
        halo = colours_on(th)["halo"]
        H = self.lay["size"][1]
        taken = [tuple(q) for q in keep_out]

        def place(x, y, s, size, role, colour, dot=False, ha="center", **kw):
            if not (x0 + 24 < x < x0 + mw - 24 and y0 + 14 < y < y0 + mh - 14):
                return False
            for dx, dy, hh in ((12, -4, "left"), (-12, -4, "right"), (0, -22, "center"), (0, 24, "center")) if dot else ((0, 0, ha),):
                t = fr.text(x + dx * k, y + dy * k, s, size, role=role, colour=colour, ha=hh, va="center", halo=halo, zorder=9, **kw)
                bb = t.get_window_extent(r)
                bx0, bx1 = bb.x0 / self.scale - 5, bb.x1 / self.scale + 5
                by0, by1 = H - bb.y1 / self.scale - 3, H - bb.y0 / self.scale + 3
                inside = bx0 > x0 + 6 and bx1 < x0 + mw - 6 and by0 > y0 + 6 and by1 < y0 + mh - 6
                dot_free = not dot or not (bx0 < x + 6 and bx1 > x - 6 and by0 < y + 6 and by1 > y - 6)
                if inside and dot_free and not any(bx0 < q[2] and bx1 > q[0] and by0 < q[3] and by1 > q[1] for q in taken):
                    taken.append((bx0, by0, bx1, by1))
                    if dot:
                        fr.ax.scatter([x], [y], s=26 * k, color=th.ink, edgecolors=halo, linewidths=1.2, zorder=9)
                        taken.append((x - 8, y - 8, x + 8, y + 8))
                    return True
                t.remove()
            return False

        from .. import placenames as P

        w, s, e, n = self.g["box"]
        try:
            ctx = P.context((w, s, e, n), n_cities=most_cities if self.cities else 0)
        except Exception:  # noqa: BLE001
            ctx = dict(countries=[], seas=[], cities=[])
        placed = []
        size = 21 * k
        for name, lat, lon, _pop in ctx["cities"][:most_cities]:
            x, y = self.xy(rect, lon, lat)
            if place(float(x), float(y), name, size, "bold", th.ink, dot=True):
                placed.append(name)
        for name, lat, lon, _w in (self.names_in or [])[:14]:
            if name in placed:
                continue
            x, y = self.xy(rect, lon, lat)
            place(float(x), float(y), name, 18 * k, "body", th.ink, style="italic")
        if len(ctx["countries"]) > 1:
            for name, lat, lon in ctx["countries"][:4]:
                x, y = self.xy(rect, lon, lat)
                place(float(x), float(y), "  ".join(name), 20 * k, "bold", th.muted, alpha=0.9)
        for name, lat, lon in ctx["seas"][:2]:
            x, y = self.xy(rect, lon, lat)
            place(float(x), float(y), name, 20 * k, "body", th.muted, style="italic")

    def _furniture(self, fr, rect, scalebar=True, north=True, locator=True, north_drop: float = 0.0, k: float = 1.0) -> list:
        """Scale bar (bottom left), north arrow (top right), locator (bottom right); returns the rectangles they take."""
        th = self.th
        x, y, w, h = rect
        from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

        panel = colours_on(th)["panel"]
        out = []
        if scalebar:
            km = nice_km(w * self.km_per_px(rect))
            px = km / self.km_per_px(rect)
            bx, by = x + 26 * k, y + h - 30 * k
            fr.ax.add_patch(FancyBboxPatch((bx - 14, by - 34 * k), px + 62 * k, 52 * k, boxstyle="round,pad=0,rounding_size=6", fc=panel, ec="none",
                                           alpha=0.82, zorder=10))
            for i in range(2):
                fr.ax.add_patch(Rectangle((bx + i * px / 2, by - 4 * k), px / 2, 8 * k, fc=th.ink if i == 0 else panel, ec=th.ink, lw=1.0, zorder=11))
            fr.text(bx, by - 12 * k, "0", 17 * k, ha="center", zorder=11)
            fr.text(bx + px, by - 12 * k, f"{km:g} km", 17 * k, ha="left" if px < 90 else "center", zorder=11)
            out.append((bx - 16, by - 36 * k, bx + px + 52 * k, by + 20 * k))
        if north:
            ax_, ay = x + w - 38 * k, y + 62 * k + north_drop
            fr.ax.add_patch(FancyBboxPatch((ax_ - 20 * k, ay - 46 * k), 40 * k, 72 * k, boxstyle="round,pad=0,rounding_size=6", fc=panel, ec="none",
                                           alpha=0.82, zorder=10))
            fr.ax.add_patch(Polygon([(ax_, ay - 22 * k), (ax_ - 10 * k, ay + 10 * k), (ax_, ay + 3 * k), (ax_ + 10 * k, ay + 10 * k)], closed=True,
                                    fc=th.ink, ec=th.ink, lw=0.8, zorder=11))
            fr.text(ax_, ay - 27 * k, "N", 19 * k, role="bold", ha="center", zorder=11)
            out.append((ax_ - 22 * k, ay - 48 * k, ax_ + 22 * k, ay + 28 * k))
        if locator:
            out.append(self._locator(fr, rect, panel, k))
        return out

    def _locator(self, fr, rect, panel, k: float = 1.0) -> tuple:
        """A small map of the country (or the region round the box) with the map box marked."""
        import shapely
        from matplotlib.patches import Polygon, Rectangle

        th = self.th
        x, y, w, h = rect
        S = (190 if self.orientation == "landscape" else 170) * k
        lx, ly = x + w - S - 16 * k, y + h - S - 16 * k
        gw, gs, ge, gn = self.g["box"]
        frame = shapely.box(gw, gs, ge, gn)
        isos = self.where.get("isos") or []
        land = [(a3, geom) for a3, _n, geom in B._countries("50m")]
        home = [geom for a3, geom in land if a3 in isos]
        if home:
            hb = shapely.unary_union([max(getattr(q, "geoms", [q]), key=lambda p: p.area) for q in home]).union(frame).bounds
        else:
            hb = frame.buffer(max(ge - gw, gn - gs) * 2.5).bounds
        cx, cy = (hb[0] + hb[2]) / 2, (hb[1] + hb[3]) / 2
        kk = math.cos(math.radians(cy))
        half = max((hb[2] - hb[0]) * kk, hb[3] - hb[1]) / 2 * 1.12
        half = max(half, max((ge - gw) * kk, gn - gs) * 1.6)
        view = shapely.box(cx - half / kk, cy - half, cx + half / kk, cy + half)
        ax = fr.inset((lx, ly, S, S))
        ax.set_zorder(12)
        ax.patch.set_alpha(0.92)
        ax.set_facecolor(panel)
        for a3, geom in land:
            if not geom.intersects(view):
                continue
            part = geom.intersection(view)
            for poly in getattr(part, "geoms", [part]):
                if poly.geom_type != "Polygon" or poly.is_empty:
                    continue
                ax.add_patch(Polygon(np.asarray(poly.exterior.coords), closed=True, fc=T.mix(panel, th.ink, 0.34 if a3 in isos else 0.14),
                                     ec=T.mix(panel, th.ink, 0.5), lw=0.5))
        ax.add_patch(Rectangle((gw, gs), ge - gw, gn - gs, fc=th.accent, ec=th.accent, lw=1.6, alpha=0.9))
        if (ge - gw) * kk < half * 0.12:                                         # a very small box: ring it so it is seen
            ax.scatter([(gw + ge) / 2], [(gs + gn) / 2], s=260, facecolors="none", edgecolors=th.accent, linewidths=1.6)
        ax.set_xlim(cx - half / kk, cx + half / kk)
        ax.set_ylim(cy - half, cy + half)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color(th.muted)
            sp.set_linewidth(0.9)
        name = self.where.get("country") or ""
        if name:
            fr.text(lx + 8, ly + 20 * k, name, 16 * k, role="bold", colour=th.ink, zorder=30)
        return (lx - 6, ly - 6, lx + S + 6, ly + S + 6)

    # ------------------------------------------------------------------ the still parts
    def _page(self, fill, rects, opts, kind):
        from matplotlib.patches import Rectangle

        fr = MK.Frame(self.th, self.orientation, self.scale)
        for rect in rects:
            fr.ax.add_patch(Rectangle(rect[:2], rect[2], rect[3], fc=fill, ec="none", zorder=1))
        title_block(fr, self.title, self.subtitle, self.kicker)
        fr.fig.canvas.draw()
        for rect, o in zip(rects, opts):
            k = float(np.clip(rect[2] / self.lay["map"][2], 0.62, 1.0))
            self._draw_lines(fr, rect, k)
            keep = self._furniture(fr, rect, o.get("scalebar", True), o.get("north", True), o.get("locator", self.locator) and rect[2] > 520,
                                   o.get("north_drop", 0.0), k)
            keep += list(o.get("keep_out", ()))
            x, y, w, h = rect
            cw, ch = o.get("chip_w", 400) * k, 70 * k
            for c in o.get("chips", ()):                   # names keep out of the caption chips drawn later
                cx = x if c[1] == "l" else x + w - cw
                cy = y if c[0] == "t" else y + h - ch
                keep.append((cx, cy, cx + cw, cy + ch))
            if o.get("labels", True):
                self._labels(fr, rect, keep, k, o.get("most_cities", 7))
            if kind == "single":
                fr.ornament(rect)
            if self.th.frame in ("none", "rule") or kind != "single":
                x, y, w, h = rect
                fr.ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=self.th.muted, lw=0.9, zorder=17)
        self._credits(fr)
        img = fr.image()
        fr.close()
        return img

    def _credits(self, fr):
        """The credit band: "Map created by ..." and the data credits, wrapped by their measured width."""
        import textwrap

        th = self.th
        x, y, w, h = self.lay["credit"]
        who = credit.author_line(self.author)
        portrait = self.orientation == "portrait"
        ink, sub = th.ink, th.muted
        if th.credit == "band":
            from matplotlib.patches import Rectangle

            fr.ax.add_patch(Rectangle((0, y - 6), fr.W, fr.H - y + 6, fc=th.ink, ec="none", zorder=18))
            ink, sub = th.bg, T.mix(th.bg, th.ink, 0.25)
        elif th.credit == "box":
            from matplotlib.patches import Rectangle

            fr.ax.add_patch(Rectangle((x, y - 2), w, h, fc="none", ec=th.muted, lw=1.0, zorder=18))
            x, w = x + 16, w - 32
        else:
            fr.ax.plot([x, x + w], [y - 2, y - 2], color=th.muted, lw=0.8, alpha=0.7, zorder=18)
        r = fr.fig.canvas.get_renderer()
        wide = 0.0
        if who:
            tw = fr.text(x, y + (34 if portrait else 32), who, 26 if portrait else 24, role="bold", colour=ink)
            wide = 0.0 if portrait else tw.get_window_extent(r).width / self.scale + 40
        x0, room = x + wide, w - wide
        y0 = y + ((70 if who else 32) if portrait else 22)
        most = 7 if portrait else 3
        text = " · ".join(str(c).rstrip(". ") for c in self.credits_)
        size = 17
        lines = [text]
        for size in (17, 16, 15, 14, 13, 12.5, 12):
            probe = fr.text(0, -100, text[:120], size, colour=sub)
            per = int(room / (probe.get_window_extent(r).width / self.scale / max(1, min(120, len(text)))) * 0.97)
            probe.remove()
            lines = textwrap.wrap(text, max(20, per))
            if len(lines) <= most:
                break
        step = size + (6 if portrait else 5)
        for i, line in enumerate(lines[:most + 1]):
            fr.text(x0, y0 + i * step, line, size, colour=sub)

    def static(self, rects, opts=None, kind: str = "single"):
        """Draw the still parts once for the map rectangles ``rects``: returns (page, overlays) where each overlay is
        the RGBA (float, 0..255) of everything that lies over that map (lines, names, scale bar, locator)."""
        key = (tuple(tuple(r) for r in rects), repr(opts), kind)
        if key in self._statics:
            return self._statics[key]
        opts = opts or [{} for _ in rects]
        black = self._page("#000000", rects, opts, kind).astype("float32")
        white = self._page("#ffffff", rects, opts, kind).astype("float32")
        overs = []
        for rect in rects:
            x, y, w, h = self.px(rect)
            bk, wh = black[y:y + h, x:x + w], white[y:y + h, x:x + w]
            alpha = np.clip(1 - (wh - bk).mean(-1, keepdims=True) / 255.0, 0, 1)
            colour = np.where(alpha > 1e-3, bk / np.maximum(alpha, 1e-3), 0)
            overs.append(np.concatenate([np.clip(colour, 0, 255), alpha * 255], -1).astype("float32"))
        self._statics[key] = (black.astype("uint8"), overs)
        return self._statics[key]

    def px(self, rect) -> tuple:
        """A rectangle in design pixels -> output pixels (integers)."""
        x, y, w, h = rect
        x0, y0 = int(round(x * self.scale)), int(round(y * self.scale))
        return x0, y0, int(round((x + w) * self.scale)) - x0, int(round((y + h) * self.scale)) - y0

    def resize(self, picture: np.ndarray, rect, smooth: bool = True) -> np.ndarray:
        """A picture of the grid resized to a map rectangle (uint8, output pixels)."""
        from PIL import Image

        _, _, w, h = self.px(rect)
        p = picture if picture.dtype == np.uint8 else (np.clip(np.nan_to_num(picture), 0, 1) * 255).astype("uint8")
        up = p.shape[1] < w
        return np.asarray(Image.fromarray(p).resize((w, h), (Image.BILINEAR if smooth else Image.NEAREST) if up else Image.LANCZOS), "float32")

    def compose(self, pictures, rects, opts=None, kind: str = "single", smooth=True, base=None) -> np.ndarray:
        """The page with ``pictures`` (one per rectangle; float RGB 0..1 or uint8) under the lines and names."""
        page, overs = self.static(rects, opts, kind)
        out = (page if base is None else base).copy()
        for pic, rect, over in zip(pictures, rects, overs):
            if pic is None:
                continue
            x, y, w, h = self.px(rect)
            m = pic if (pic.dtype == np.float32 and pic.shape[:2] == (h, w) and pic.max() > 1.5) else self.resize(pic, rect, smooth)
            a = over[..., 3:4] / 255.0
            out[y:y + h, x:x + w] = (m * (1 - a) + over[..., :3] * a).astype("uint8")
        return out

    def frame_on(self, page: np.ndarray):
        """A ``Frame`` to draw on a composed page (panels, chips, numbers)."""
        return MK.Frame(self.th, self.orientation, self.scale, base=page)


# ------------------------------------------------------------------------------------------------------- small parts
def title_block(fr, title: str, subtitle: str | None = None, kicker: str | None = None):
    """The title block, top-left (kicker, title, subtitle wrapped to two lines; three in portrait).

    Same as ``look.mapkit.Frame.title`` except that the subtitle is placed under the title's baseline as drawn: a long
    title is drawn smaller but stays on the full-size baseline, so the subtitle must not move up with the smaller size
    (it used to run into the title, e.g. Valencia 2024 and Feni 2024 in pastel_morning)."""
    import textwrap

    th = fr.theme
    x, y = fr.lay["title"]
    wd = fr.lay["title_w"]
    if th.upper:
        title = title.upper()
    if kicker:
        fr.text(x, y + 16, kicker.upper(), 19, role="bold", colour=th.accent)
        y += 28
    size0 = 58 * th.title_scale
    base = y + size0 * 0.86
    fr.fit_text(x, base, title, size0, wd, role="title")
    if subtitle:
        most = 3 if fr.orientation == "portrait" else 2
        for ss in (22, 21, 20, 19, 18, 17):                  # smaller type rather than a cut sentence
            lines = textwrap.wrap(subtitle, int(wd / (ss * (0.664 if th.font_kind == "mono" else 0.527))))
            if len(lines) <= most:
                break
        for i, line in enumerate(lines[:most]):
            fr.text(x, base + 38 + i * (ss + 7), line, ss, colour=th.muted)


def chip(fr, rect, text: str, where: str = "tl", size: float = 25, colour=None, inset: float = 16):
    """A caption chip on a map: ``where`` = "tl" (top left), "tr" (top right), "bl", "br". Returns its box."""
    from matplotlib.patches import FancyBboxPatch

    th = fr.theme
    x, y, w, h = rect
    ink = "#ffffff" if th.mood == "light" else th.bg
    fill = colour or th.ink
    t = fr.text(0, 0, text, size, role="bold", colour=ink, zorder=31, va="center")
    bb = t.get_window_extent(fr.fig.canvas.get_renderer())
    tw = bb.width / fr.scale
    bh = size * 1.75
    bx = x + inset if where[1] == "l" else x + w - inset - tw - 28
    by = y + inset if where[0] == "t" else y + h - inset - bh
    t.set_position((bx + 14, by + bh / 2 + 1))
    fr.ax.add_patch(FancyBboxPatch((bx, by), tw + 28, bh, boxstyle="round,pad=0,rounding_size=8", fc=fill, ec="none", alpha=0.92, zorder=30))
    return (bx, by, bx + tw + 28, by + bh)


def key(fr, rect, entries, size: float = 20, gap: float = 31, cols: int = 1, title: str | None = None):
    """A colour key: rows of (colour, label) with a small box, in ``cols`` columns."""
    x, y, w, h = rect
    if title:
        fr.fit_text(x, y + 18, title, size, w, role="bold", colour=fr.theme.muted)
        y += 30
    per = max(1, math.ceil(len(entries) / cols))
    gap = min(gap, (h - (30 if title else 0)) / max(per, 1))
    for i, (colour, label) in enumerate(entries):
        cx, cy = x + (i // per) * (w / cols), y + 22 + (i % per) * gap
        fr.key(cx, cy, [("box", colour, "")], size=size)
        fr.fit_text(cx + 48, cy, label, size, w / cols - 56)


def ground_picture(g: dict, theme, land_mix: float = 0.35) -> np.ndarray:
    """A quiet picture of the grid in the theme's colours: land (Natural Earth, 1:50m) and sea. Put it under a data
    picture where the data stop (outside the counted outline), so the map does not end in an empty grey."""
    import shapely
    from rasterio.features import rasterize

    th = T.get(theme)
    w, s, e, n = g["box"]
    frame = shapely.box(w - 1, s - 1, e + 1, n + 1)
    geoms = [geom.intersection(frame) for _a3, _n, geom in B._countries("50m") if geom.intersects(frame)]
    geoms = [q for q in geoms if not q.is_empty]
    land = rasterize([(q, 1) for q in geoms], out_shape=g["shape"], transform=g["transform"], fill=0, dtype="uint8").astype(bool) if geoms else np.zeros(g["shape"], bool)
    sea = T.rgb(th.sea or T.mix(th.bg, th.bg2, 0.5))
    lnd = T.rgb(T.mix(th.land, th.bg, land_mix))
    pic = np.empty(g["shape"] + (3,), "float32")
    pic[:] = sea
    pic[land] = lnd
    return pic


def hatch(rgb: np.ndarray, mask, colour, period: int | None = None, width: float = 0.35) -> np.ndarray:
    """Diagonal stripes over the True cells of ``mask`` (in place): the usual mark of "no clear view / no data"."""
    m = np.asarray(mask, bool)
    if not m.any():
        return rgb
    ny, nx = m.shape
    p = period or max(4, int(round(max(nx, ny) / 140)))
    Y, X = np.mgrid[0:ny, 0:nx]
    stripe = ((X + Y) % p) < max(1, int(round(p * width)))
    rgb[m & stripe] = T.rgb(colour)
    return rgb
