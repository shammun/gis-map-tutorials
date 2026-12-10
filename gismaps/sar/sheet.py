"""gismaps.sar.sheet: the page a radar map is printed on.

One ``Sheet`` is a themed frame (``gismaps.look.mapkit.Frame``) with a map of a grid in its map rectangle and room
for a big number, a chart, a key and two small pictures beside it. The map itself is a plain picture (an RGB array
with one value per grid cell) that the explorer makes; the sheet adds what every good map carries:

* country borders and district lines (Natural Earth, geoBoundaries), district and city names placed without overlap
* a scale bar, a north arrow, a small locator map that shows where on Earth the map is
* the title block, the credit band with "Map created by ..." and the data credits

For films the still parts are drawn once: ``compose(picture)`` puts any picture of the grid under the lines and
names, and ``Frame(base=...)`` then adds what moves (numbers, charts).
"""
from __future__ import annotations

import math

import numpy as np

from .. import boundaries as B
from .. import credit
from ..look import mapkit as MK
from ..look import themes as T

#: the right-hand column of a landscape page and the lower block of a portrait page, in design pixels (x, y, w, h)
PANELS = {
    "landscape": dict(big=(1316, 44, 556, 150), chart=(1316, 232, 556, 330), key=(1316, 590, 556, 132), thumbs=(1316, 742, 556, 216)),
    "portrait": dict(big=(48, 1196, 420, 150), chart=(500, 1216, 532, 300), key=(48, 1390, 420, 150), thumbs=(48, 1540, 984, 160)),
}


def colours(theme) -> dict:
    """The fixed colours of the radar maps on a theme: water that is always there (blue), water that was already
    there before the event (pale blue), new water (orange: blue and orange stay apart for colour-blind readers),
    and the two ends of the grey radar picture."""
    th = T.get(theme)
    dark = th.mood == "dark"
    return dict(permanent="#2b66b8" if dark else "#1f5fa8", prior="#7fb0ea" if dark else "#8db9e6", flood="#ffa23f" if dark else "#d55e00",
                unseen=T.mix(th.bg, th.ink, 0.22), radar_lo=T.mix(th.bg, "#000000", 0.35) if dark else T.mix(th.land, th.ink, 0.42),
                radar_hi=T.mix(th.bg, "#ffffff", 0.62) if dark else T.mix(th.bg, "#ffffff", 0.55), rise="#2b83ba", sink="#d7301f")


def radar_rgb(db, theme, lo: float = -22.0, hi: float = -4.0) -> np.ndarray:
    """A radar picture in decibels as a quiet grey picture in the tones of the theme (float RGB 0..1): dark = little
    comes back (smooth water), light = much comes back (rough ground, towns). NaN cells get the "not seen" tone."""
    c = colours(theme)
    x = np.clip((np.nan_to_num(np.asarray(db, "float32"), nan=lo) - lo) / (hi - lo), 0, 1)[..., None]
    rgb = (1 - x) * T.rgb(c["radar_lo"]) + x * T.rgb(c["radar_hi"])
    rgb[~np.isfinite(db)] = T.rgb(c["unseen"])
    return rgb.astype("float32")


def paint(rgb: np.ndarray, mask, colour, alpha: float = 1.0) -> np.ndarray:
    """Colour the True cells of ``mask`` (in place; returns the picture). ``alpha`` may be an array (0..1) per cell."""
    m = np.asarray(mask, bool)
    a = alpha[m][:, None] if isinstance(alpha, np.ndarray) else alpha
    rgb[m] = (1 - a) * rgb[m] + a * T.rgb(colour)
    return rgb


def nice_km(span_km: float) -> float:
    """A round length of about a fifth of the map width, for the scale bar."""
    target = span_km / 5
    p = 10 ** math.floor(math.log10(target))
    return next(v * p for v in (5, 2, 1) if v * p <= target)


class Sheet:
    """A page with a map of ``g`` (a grid from ``gismaps.sar.s1.grid``).

    Parameters
    ----------
    where : dict from ``gismaps.sar.places.locate`` (box, isos, label ...)
    g : the grid
    theme : name or Theme; orientation : "landscape" or "portrait"; scale : output pixels per design pixel
    title, subtitle, kicker : the title block
    credits : list of data credit lines; author : the name in "Map created by ..." (None = no line)
    boundaries : "default" (borders + districts), "none", or levels joined by "+" ("country+admin1+admin2")
    names : district names to print [(name, lat, lon, weight)], heaviest first (None = none)
    locator : draw the small locator map
    """

    def __init__(self, where, g, theme=None, orientation="landscape", scale=1.0, title="", subtitle=None, kicker=None, credits=(), author=credit.AUTHOR,
                 boundaries="default", names=None, locator=True, cities=True, cache=None, log=print, geo=None):
        self.where, self.g, self.th = where, g, T.get(theme)
        self.orientation, self.scale = orientation, float(scale)
        self.title, self.subtitle, self.kicker, self.author = title, subtitle, kicker, author
        self.lay = MK.LAYOUTS[orientation]
        self.panels = PANELS[orientation]
        self.rect = self.lay["map"]
        self.cache, self.log = cache, log
        self.names_in, self.locator, self.cities = names, locator, cities
        self.keep_out = []                                   # (x0, y0, x1, y1) design pixels names must avoid (marks drawn later)
        self.geo = geo or self._boundaries(boundaries)
        self.credits_ = list(credits) + self.geo["credits"]
        self._static = None

    # ------------------------------------------------------------------ positions
    def xy(self, lon, lat):
        """Longitude/latitude -> design pixels of the page."""
        w, s, e, n = self.g["box"]
        x, y, mw, mh = self.rect
        return x + (np.asarray(lon, float) - w) / (e - w) * mw, y + (n - np.asarray(lat, float)) / (n - s) * mh

    def km_per_px(self) -> float:
        w, s, e, n = self.g["box"]
        return (n - s) * 110.574 / self.rect[3]

    # ------------------------------------------------------------------ lines and names
    def _boundaries(self, boundaries) -> dict:
        w, s, e, n = self.g["box"]
        isos = self.where.get("isos") or []
        want = boundaries
        if boundaries in (None, "default", "auto", ""):
            want = "country+admin2" if (e - w) < 6 else "country+admin1"
        out = dict(lines={}, credits=[], layers=[], names=[])
        if str(want).lower() == "none":
            return out
        tol = 0.35 * (e - w) / self.rect[2]
        try:
            r = B.get_many(want, country=isos or None, bbox=(s, n, w, e), cache=self.cache, tolerance=tol, detail="10m" if (e - w) < 8 else "50m", log=lambda *a: None)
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

    def _draw_lines(self, fr):
        th = self.th
        widths = {"coast": 1.3, "country": 1.9, "admin1": 1.1, "admin2": 0.7, "admin3": 0.5}
        for lev in ("admin3", "admin2", "admin1", "country", "coast"):
            for ln in self.geo["lines"].get(lev, []):
                x, y = self.xy(ln[:, 0], ln[:, 1])
                art, = fr.ax.plot(x, y, color=th.ink if lev in ("country", "coast") else th.border, lw=widths[lev], alpha=0.95 if lev in ("country", "coast") else 0.6,
                                  zorder=6, solid_joinstyle="round")
                art.set_clip_path(self._clip(fr))

    def _clip(self, fr):
        from matplotlib.patches import Rectangle

        x, y, w, h = self.rect
        return Rectangle((x, y), w, h, transform=fr.ax.transData)

    def _labels(self, fr, keep_out=()):
        """District names (heaviest first), then cities with dots, then countries: each placed only where it does
        not touch one already placed or a rectangle of ``keep_out``."""
        th = self.th
        x0, y0, mw, mh = self.rect
        r = fr.fig.canvas.get_renderer()
        halo = T.mix(th.bg, "#000000", 0.25) if th.mood == "dark" else "#ffffff"
        taken = [tuple(k) for k in keep_out] + [tuple(k) for k in self.keep_out]

        def place(x, y, s, size, role, colour, dot=False, ha="center", **kw):
            if not (x0 + 30 < x < x0 + mw - 30 and y0 + 18 < y < y0 + mh - 18):
                return False
            for dx, dy, hh in ((12, -4, "left"), (-12, -4, "right"), (0, -22, "center"), (0, 24, "center")) if dot else ((0, 0, ha),):
                t = fr.text(x + dx, y + dy, s, size, role=role, colour=colour, ha=hh, va="center", halo=halo, zorder=9, **kw)
                bb = t.get_window_extent(r)
                bx0, bx1 = bb.x0 / self.scale - 5, bb.x1 / self.scale + 5
                by0, by1 = self.lay["size"][1] - bb.y1 / self.scale - 3, self.lay["size"][1] - bb.y0 / self.scale + 3
                inside = bx0 > x0 + 6 and bx1 < x0 + mw - 6 and by0 > y0 + 6 and by1 < y0 + mh - 6
                dot_free = not dot or not (bx0 < x + 6 and bx1 > x - 6 and by0 < y + 6 and by1 > y - 6)     # (the name never covers its own dot)
                if inside and dot_free and not any(bx0 < q[2] and bx1 > q[0] and by0 < q[3] and by1 > q[1] for q in taken):
                    taken.append((bx0, by0, bx1, by1))
                    if dot:
                        fr.ax.scatter([x], [y], s=26, color=th.ink, edgecolors=halo, linewidths=1.2, zorder=9)
                        taken.append((x - 8, y - 8, x + 8, y + 8))
                    return True
                t.remove()
            return False

        from .. import placenames as P

        w, s, e, n = self.g["box"]
        try:
            ctx = P.context((w, s, e, n), n_cities=7 if self.cities else 0)
        except Exception:  # noqa: BLE001
            ctx = dict(countries=[], seas=[], cities=[])
        placed = []
        for name, lat, lon, _pop in ctx["cities"]:
            x, y = self.xy(lon, lat)
            if place(float(x), float(y), name, 21, "bold", th.ink, dot=True):
                placed.append(name)
        for name, lat, lon, _w in (self.names_in or [])[:14]:
            if name in placed:
                continue
            x, y = self.xy(lon, lat)
            place(float(x), float(y), name, 18, "body", th.ink, style="italic")
        if len(ctx["countries"]) > 1:
            for name, lat, lon in ctx["countries"][:4]:
                x, y = self.xy(lon, lat)
                place(float(x), float(y), "  ".join(name), 20, "bold", th.muted, alpha=0.9)
        for name, lat, lon in ctx["seas"][:2]:
            x, y = self.xy(lon, lat)
            place(float(x), float(y), name, 20, "body", th.muted, style="italic")

    def _furniture(self, fr) -> list:
        """Scale bar, north arrow and locator; returns the rectangles they occupy (names keep out of them)."""
        th = self.th
        x, y, w, h = self.rect
        from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

        panel = T.mix(th.bg, th.ink, 0.04) if th.mood == "light" else T.mix(th.bg, "#000000", 0.2)
        out = []
        # scale bar, bottom left
        km = nice_km(w * self.km_per_px())
        px = km / self.km_per_px()
        bx, by = x + 26, y + h - 30
        fr.ax.add_patch(FancyBboxPatch((bx - 14, by - 34), px + 62, 52, boxstyle="round,pad=0,rounding_size=6", fc=panel, ec="none", alpha=0.82, zorder=10))
        for i in range(2):
            fr.ax.add_patch(Rectangle((bx + i * px / 2, by - 4), px / 2, 8, fc=th.ink if i == 0 else panel, ec=th.ink, lw=1.0, zorder=11))
        fr.text(bx, by - 12, "0", 17, ha="center", zorder=11)
        fr.text(bx + px, by - 12, f"{km:g} km", 17, ha="left" if px < 90 else "center", zorder=11)
        out.append((bx - 16, by - 36, bx + px + 52, by + 20))
        # north arrow, top right (the map is north-up: a plain latitude-longitude grid)
        ax_, ay = x + w - 38, y + 62
        fr.ax.add_patch(FancyBboxPatch((ax_ - 20, ay - 46), 40, 72, boxstyle="round,pad=0,rounding_size=6", fc=panel, ec="none", alpha=0.82, zorder=10))
        fr.ax.add_patch(Polygon([(ax_, ay - 22), (ax_ - 10, ay + 10), (ax_, ay + 3), (ax_ + 10, ay + 10)], closed=True, fc=th.ink, ec=th.ink, lw=0.8, zorder=11))
        fr.text(ax_, ay - 27, "N", 19, role="bold", ha="center", zorder=11)
        out.append((ax_ - 22, ay - 48, ax_ + 22, ay + 28))
        if self.locator:
            out.append(self._locator(fr, panel))
        return out

    def _locator(self, fr, panel) -> tuple:
        """A small map of the country (or the region round the box) with the map box marked."""
        import shapely

        th = self.th
        x, y, w, h = self.rect
        S = 190 if self.orientation == "landscape" else 170
        lx, ly = x + w - S - 16, y + h - S - 16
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
        k = math.cos(math.radians(cy))
        half = max((hb[2] - hb[0]) * k, hb[3] - hb[1]) / 2 * 1.12
        half = max(half, max((ge - gw) * k, gn - gs) * 1.6)
        view = shapely.box(cx - half / k, cy - half, cx + half / k, cy + half)
        ax = fr.inset((lx, ly, S, S))
        ax.set_zorder(12)
        ax.patch.set_alpha(0.92)
        ax.set_facecolor(panel)
        from matplotlib.patches import Polygon, Rectangle

        for a3, geom in land:
            if not geom.intersects(view):
                continue
            part = geom.intersection(view)
            for poly in getattr(part, "geoms", [part]):
                if poly.geom_type != "Polygon" or poly.is_empty:
                    continue
                c = np.asarray(poly.exterior.coords)
                ax.add_patch(Polygon(c, closed=True, fc=T.mix(panel, th.ink, 0.34 if a3 in isos else 0.14), ec=T.mix(panel, th.ink, 0.5), lw=0.5))
        ax.add_patch(Rectangle((gw, gs), ge - gw, gn - gs, fc=th.accent, ec=th.accent, lw=1.6, alpha=0.9))
        if (ge - gw) * k < half * 0.12:                                         # a very small box: ring it so it is seen
            ax.scatter([(gw + ge) / 2], [(gs + gn) / 2], s=260, facecolors="none", edgecolors=th.accent, linewidths=1.6)
        ax.set_xlim(cx - half / k, cx + half / k)
        ax.set_ylim(cy - half, cy + half)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color(th.muted)
            sp.set_linewidth(0.9)
        name = self.where.get("country") or ""
        if name:
            fr.text(lx + 8, ly + 20, name, 16, role="bold", colour=th.ink, zorder=30)
        return (lx - 6, ly - 6, lx + S + 6, ly + S + 6)

    # ------------------------------------------------------------------ the still parts
    def _page(self, map_fill, panels=None):
        fr = MK.Frame(self.th, self.orientation, self.scale)
        from matplotlib.patches import Rectangle

        x, y, w, h = self.rect
        fr.ax.add_patch(Rectangle((x, y), w, h, fc=map_fill, ec="none", zorder=1))
        fr.title(self.title, self.subtitle, self.kicker)
        self._draw_lines(fr)
        fr.fig.canvas.draw()
        keep = self._furniture(fr)
        self._labels(fr, keep)
        fr.ornament(self.rect)
        if self.th.frame in ("none", "rule"):
            fr.ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=self.th.muted, lw=0.9, zorder=17)
        self._credits(fr)
        if panels:
            panels(fr)
        img = fr.image()
        fr.close()
        return img

    def _credits(self, fr):
        """The credit band: "Map created by ..." and the data credits, wrapped by their measured width so that no
        line runs off the page (the licences ask for these lines: they are made smaller, never cut)."""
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
        for size in (17, 16, 15, 14, 13, 12.5):
            probe = fr.text(0, -100, text[:120], size, colour=sub)
            per = int(room / (probe.get_window_extent(r).width / self.scale / min(120, len(text))) * 0.97)
            probe.remove()
            lines = textwrap.wrap(text, per)
            if len(lines) <= most:
                break
        step = size + (6 if portrait else 5)
        for i, line in enumerate(lines[:most + 1]):
            fr.text(x0, y0 + i * step, line, size, colour=sub)

    def static(self, panels=None):
        """Draw the still parts once: returns (page, overlay) where ``overlay`` is the RGBA of everything that
        lies over the map rectangle (lines, names, scale bar, locator)."""
        black = self._page("#000000", panels).astype("float32")
        white = self._page("#ffffff", panels).astype("float32")
        x, y, w, h = (int(round(v * self.scale)) for v in self.rect)
        bk, wh = black[y:y + h, x:x + w], white[y:y + h, x:x + w]
        alpha = np.clip(1 - (wh - bk).mean(-1, keepdims=True) / 255.0, 0, 1)
        colour = np.where(alpha > 1e-3, bk / np.maximum(alpha, 1e-3), 0)
        self._static = (black.astype("uint8"), np.concatenate([np.clip(colour, 0, 255), alpha * 255], -1).astype("float32"), (x, y, w, h))
        return self._static

    def compose(self, picture: np.ndarray, panels=None, smooth: bool = True) -> np.ndarray:
        """The page with ``picture`` (float RGB 0..1 or uint8, one value per grid cell) in the map rectangle, under
        the lines and names. Returns an RGB uint8 array of the whole page."""
        from PIL import Image

        if self._static is None:
            self.static(panels)
        page, over, (x, y, w, h) = self._static
        p = picture if picture.dtype == np.uint8 else (np.clip(picture, 0, 1) * 255).astype("uint8")
        up = p.shape[1] < w
        m = np.asarray(Image.fromarray(p).resize((w, h), (Image.BILINEAR if smooth else Image.NEAREST) if up else Image.LANCZOS), "float32")
        a = over[..., 3:4] / 255.0
        out = page.copy()
        out[y:y + h, x:x + w] = (m * (1 - a) + over[..., :3] * a).astype("uint8")
        return out

    def frame_on(self, page: np.ndarray):
        """A ``Frame`` to draw moving things on a composed page."""
        return MK.Frame(self.th, self.orientation, self.scale, base=page)

    # ------------------------------------------------------------------ small parts for the panels
    def key(self, fr, entries, rect=None, size=20, gap=31, cols: int = 1):
        """Rows of (colour, label) with a small colour box."""
        x, y, w, h = rect or self.panels["key"]
        per = math.ceil(len(entries) / cols)
        for i, (colour, label) in enumerate(entries):
            cx, cy = x + (i // per) * (w / cols), y + 22 + (i % per) * gap
            fr.key(cx, cy, [("box", colour, "")], size=size)
            fr.fit_text(cx + 48, cy, label, size, w / cols - 56)

    def thumbs(self, fr, pictures, captions, rect=None, heading=None):
        """Small pictures side by side with a caption under each (the before/after radar pictures)."""
        x, y, w, h = rect or self.panels["thumbs"]
        th = self.th
        if heading:
            fr.text(x, y + 16, heading, 19, role="bold", colour=th.muted)
            y, h = y + 28, h - 28
        n = len(pictures)
        gap = 14
        tw = (w - gap * (n - 1)) / n
        thh = min(h - 28, tw * pictures[0].shape[0] / pictures[0].shape[1])
        for i, (p, c) in enumerate(zip(pictures, captions)):
            px = x + i * (tw + gap)
            fr.ax.imshow(np.clip(p, 0, 1), extent=(px, px + tw, y + thh, y), aspect="auto", zorder=19, interpolation="bilinear")
            fr.ax.plot([px, px + tw, px + tw, px, px], [y, y, y + thh, y + thh, y], color=th.muted, lw=0.8, zorder=20)
            fr.fit_text(px, y + thh + 22, c, 18, tw, colour=th.ink)
        fr.ax.set_xlim(0, fr.W)
        fr.ax.set_ylim(fr.H, 0)


def bars(fr, rect, rows, t: float = 1.0, title: str | None = None, colour=None, unit: str = "km²", size: float = 19, most: int = 7, fmt=None):
    """Horizontal bars, largest first: ``rows`` = [(label, value, note)]; ``t`` (0..1) grows them (films).

    The note (for example "62 % of the district") is printed after the value."""
    th = fr.theme
    x, y, w, h = rect
    if title:
        fr.fit_text(x, y + 18, title, size + 1, w, role="bold", colour=th.muted)
        y, h = y + 34, h - 34
    rows = rows[:most]
    if not rows:
        fr.text(x, y + 30, "no district lines for this place", size, colour=th.muted)
        return
    vmax = max(r[1] for r in rows) or 1.0
    step = min(46, h / len(rows))
    bar_h = min(16, step * 0.36)
    fmt = fmt or (lambda v: f"{v:,.0f}" if v >= 100 else f"{v:,.1f}")
    for i, (label, v, note) in enumerate(rows):
        yy = y + i * step
        fr.fit_text(x, yy + 17, label, size, w * 0.5, colour=th.ink)
        txt = f"{fmt(v * t)} {unit}" + (f"  ·  {note}" if note and t >= 0.999 else "")
        fr.text(x + w, yy + 17, txt, size - 1, role="num", colour=th.muted, ha="right")
        from matplotlib.patches import Rectangle

        fr.ax.add_patch(Rectangle((x, yy + 25), w, bar_h, fc=T.mix(th.bg, th.ink, 0.1), ec="none", zorder=19))
        fr.ax.add_patch(Rectangle((x, yy + 25), max(1.0, w * v / vmax * t), bar_h, fc=colour or th.accent, ec="none", zorder=20))
