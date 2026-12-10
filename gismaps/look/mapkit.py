"""gismaps.look.mapkit: a themed frame, a themed base map, and the film writer.

* ``Frame``    one picture of 1920 x 1080 (or 1080 x 1920) design pixels in the colours and fonts of a theme: the
               ground, the title, the big number, the credit band with "Map created by ...", the frame ornament, and
               small axes for charts (``Frame.inset``).
* ``MapView``  a map inside the frame: a plain latitude-longitude map of any box (also across the date line) or a
               north-polar map; land, coast, borders and graticule drawn in the style of the theme (water lines of an
               atlas, outline of a blueprint, two inks of a risograph, hatching of a newspaper, a wash).
* ``Film``     frames piped straight into ffmpeg (H.264, yuv420p); ``gif_from`` and ``site_copy`` make the small copies.

Land, coast and borders are Natural Earth (public domain), read through cartopy (downloaded once on first use).
"""
from __future__ import annotations

import subprocess
import textwrap
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import themes as T

LAYOUTS = {
    "landscape": dict(size=(1920, 1080), title=(56, 40), title_w=1200, map=(48, 214, 1216, 748),
                      big=(1316, 44, 556, 150), chart=(1316, 246, 556, 462), legend=(1316, 734, 556, 226),
                      credit=(48, 982, 1824, 78)),
    "portrait": dict(size=(1080, 1920), title=(48, 44), title_w=984, map=(40, 268, 1000, 900),
                     big=(48, 1206, 400, 150), chart=(470, 1232, 562, 440), legend=(48, 1392, 400, 280),
                     credit=(40, 1716, 1000, 180)),
}
AUTHOR = "Shammunul Islam"


def author_line(author=AUTHOR) -> str:
    """The credit line of a name: "Map created by <name>"; "" for None or ""."""
    a = "" if author is None else str(author).strip()
    return f"Map created by {a}" if a and a.lower() != "none" else ""


@lru_cache(maxsize=8)
def _ground(theme: T.Theme, w: int, h: int, seed: int) -> np.ndarray:
    return T.background(theme, w, h, seed)


class Frame:
    """One picture in the look of a theme.

    Parameters
    ----------
    theme : str or Theme
    orientation : {"landscape", "portrait"}
        1920 x 1080 or 1080 x 1920 design pixels.
    scale : float
        Output pixels per design pixel (1 = 1920 x 1080; 2 = a 3840 x 2160 poster; 0.5 = a quick preview).
    base : numpy.ndarray, optional
        A finished picture of the same size to draw on (the still parts of a film frame); None = the theme's ground.
    seed : int
        Seed of the paper grain.

    Notes
    -----
    All positions are design pixels with the origin top-left and y down; text sizes are design pixels too.
    """

    def __init__(self, theme=None, orientation: str = "landscape", scale: float = 1.0, base=None, seed: int = 7):
        import matplotlib

        if matplotlib.get_backend().lower() not in ("agg", "module://matplotlib_inline.backend_inline"):
            try:
                matplotlib.use("Agg")
            except Exception:  # noqa: BLE001
                pass
        import matplotlib.pyplot as plt

        if orientation not in LAYOUTS:
            raise ValueError(f"orientation must be landscape or portrait (got {orientation!r})")
        self.theme = T.get(theme)
        self.orientation, self.scale = orientation, float(scale)
        self.lay = LAYOUTS[orientation]
        self.W, self.H = self.lay["size"]
        self.fig = plt.figure(figsize=(self.W / 100, self.H / 100), dpi=100 * self.scale)
        self.fig.patch.set_facecolor(self.theme.bg)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.axis("off")
        if base is None:
            base = _ground(self.theme, int(round(self.W * self.scale)), int(round(self.H * self.scale)), seed)
        self.ax.imshow(base, extent=(0, self.W, self.H, 0), interpolation="none", aspect="auto", zorder=0)
        self.ax.set_xlim(0, self.W)
        self.ax.set_ylim(self.H, 0)

    # ------------------------------------------------------------------ rectangles
    def rect(self, name: str) -> tuple:
        """A named rectangle of the layout: "map", "big", "chart", "legend", "credit" -> (x, y, w, h)."""
        return self.lay[name]

    # ------------------------------------------------------------------ type
    def text(self, x, y, s, size, role="body", colour=None, ha="left", va="baseline", alpha=1.0, zorder=20, halo=None, **kw):
        """Type in design pixels. ``role``: "title", "body", "bold" or "num"; ``halo`` a colour for a thin outline."""
        fp = self.theme.font(role).copy()
        fp.set_size(size * 0.72)
        t = self.ax.text(x, y, s, fontproperties=fp, color=colour or self.theme.ink, ha=ha, va=va, alpha=alpha, zorder=zorder, **kw)
        if halo:
            import matplotlib.patheffects as pe

            t.set_path_effects([pe.withStroke(linewidth=max(2.0, size * 0.16), foreground=halo)])
        return t

    def fit_text(self, x, y, s, size, width, **kw):
        """Type that is made smaller until it is no wider than ``width`` design pixels (never below 55 %)."""
        t = self.text(x, y, s, size, **kw)
        r = self.fig.canvas.get_renderer()
        size0 = size
        for _ in range(14):
            wpx = t.get_window_extent(r).width / self.scale
            if wpx <= width or size <= 0.55 * size0:
                break
            size *= max(0.9, width / wpx * 0.995) if wpx > width * 1.12 else 0.96
            t.set_fontsize(size * 0.72)
        return t, size

    def title(self, title: str, subtitle: str | None = None, kicker: str | None = None):
        """The title block, top-left: a small kicker line, the title, a subtitle (wrapped to two lines)."""
        th = self.theme
        x, y = self.lay["title"]
        wd = self.lay["title_w"]
        if th.upper:
            title = title.upper()
        if kicker:
            self.text(x, y + 16, kicker.upper(), 19, role="bold", colour=th.accent)
            y += 28
        size = 58 * th.title_scale
        _, size = self.fit_text(x, y + size * 0.86, title, size, wd, role="title")
        if subtitle:
            most = 3 if self.orientation == "portrait" else 2
            for ss in (22, 21, 20, 19, 18, 17):                  # smaller type rather than a cut sentence
                lines = textwrap.wrap(subtitle, int(wd / (ss * (0.664 if th.font_kind == "mono" else 0.527))))
                if len(lines) <= most:
                    break
            for i, line in enumerate(lines[:most]):
                self.text(x, y + size * 0.86 + 38 + i * (ss + 7), line, ss, colour=th.muted)

    def big(self, label: str, sub: str | None = None, colour=None):
        """The big number or date of the frame (the clock), with a small line under it."""
        x, y, w, h = self.lay["big"]
        self.fit_text(x, y + 92, label, 104, w, role="num", colour=colour or self.theme.accent)
        if sub:
            for i, line in enumerate(textwrap.wrap(sub, max(20, int(w / 12.2)))[:2]):
                self.text(x + 2, y + 132 + i * 28, line, 23, colour=self.theme.muted)

    def note(self, lines, x=None, y=None, size=21, colour=None, width=None):
        """A few wrapped lines of small type (default: the legend rectangle)."""
        lx, ly, lw, lh = self.lay["legend"]
        x = lx if x is None else x
        y = ly + size if y is None else y
        width = lw if width is None else width
        per = max(16, int(width / (size * 0.52)))
        k = 0
        for para in ([lines] if isinstance(lines, str) else lines):
            for line in textwrap.wrap(str(para), per):
                self.text(x, y + k * size * 1.34, line, size, colour=colour or self.theme.muted)
                k += 1
            k += 0.35
        return y + k * size * 1.34

    def credits(self, data_lines, author=AUTHOR):
        """The credit band: "Map created by <name>" and the data-source lines (keep them: the licences ask for them)."""
        th = self.theme
        x, y, w, h = self.lay["credit"]
        who = author_line(author)
        portrait = self.orientation == "portrait"
        ink, sub = th.ink, th.muted
        if th.credit == "band":
            from matplotlib.patches import Rectangle

            self.ax.add_patch(Rectangle((0, y - 6), self.W, self.H - y + 6, fc=th.ink, ec="none", zorder=18))
            ink, sub = th.bg, T.mix(th.bg, th.ink, 0.25)
        elif th.credit == "box":
            from matplotlib.patches import Rectangle

            self.ax.add_patch(Rectangle((x, y - 2), w, h, fc="none", ec=th.muted, lw=1.0, zorder=18))
            x, w = x + 16, w - 32
        else:
            self.ax.plot([x, x + w], [y - 2, y - 2], color=th.muted, lw=0.8, alpha=0.7, zorder=18)
        if portrait:
            if who:
                self.text(x, y + 34, who, 26, role="bold", colour=ink)
            per, x0, y0, step, size, most = 84, x, y + (72 if who else 34), 27, 20, 6
        else:
            wide = 0.0
            if who:
                tw = self.text(x, y + 32, who, 24, role="bold", colour=ink)
                wide = tw.get_window_extent(self.fig.canvas.get_renderer()).width / self.scale + 44
            x0 = x + wide
            per, y0, step, size, most = int((w - wide) / 8.6), y + 24, 22, 17, 3
        lines = []
        for d in data_lines:
            lines += textwrap.wrap(str(d), per)
        if len(lines) > most:                               # too many: join and wrap again, smaller
            lines = textwrap.wrap(" · ".join(str(d) for d in data_lines), int(per * 1.12))[:most]
            size -= 1
        for i, line in enumerate(lines):
            self.text(x0, y0 + i * step, line, size, colour=sub)

    def ornament(self, rect=None, frame: bool = True):
        """The frame ornament of the theme around a rectangle (default: the map); ``frame=False`` leaves out the lines
        around the rectangle (a round map) and keeps only the rules of the page."""
        th = self.theme
        x, y, w, h = rect or self.lay["map"]
        ax = self.ax
        box = lambda d, lw, c=th.coast, a=1.0: ax.plot([x - d, x + w + d, x + w + d, x - d, x - d],  # noqa: E731
                                                       [y - d, y - d, y + h + d, y + h + d, y - d], color=c, lw=lw, alpha=a,
                                                       zorder=17, solid_joinstyle="miter")
        if not frame and th.frame != "rule":
            return
        if th.frame == "neatline":
            box(0, 1.6)
        elif th.frame == "double":
            box(0, 1.0)
            box(9, 2.6)
        elif th.frame == "rule":
            tx = self.lay["title"][0]
            ax.plot([tx, self.W - tx], [22, 22], color=th.ink, lw=4.0, zorder=17)
            ax.plot([tx, self.W - tx], [30, 30], color=th.ink, lw=0.9, zorder=17)
            if frame:
                box(0, 0.9, th.muted)
        elif th.frame == "ticks":
            box(0, 1.2, th.coast, 0.9)
            for k in range(1, 12):
                fx, fy = x + w * k / 12, y + h * k / 12
                for (a0, b0, a1, b1) in ((fx, y, fx, y - 10), (fx, y + h, fx, y + h + 10), (x, fy, x - 10, fy), (x + w, fy, x + w + 10, fy)):
                    ax.plot([a0, a1], [b0, b1], color=th.coast, lw=1.0, zorder=17)
        elif th.frame == "corners":
            L = 46
            for (cx, cy, sx, sy) in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
                ax.plot([cx + sx * L, cx, cx], [cy, cy, cy + sy * L], color=th.coast, lw=2.4, zorder=17, solid_joinstyle="miter")

    # ------------------------------------------------------------------ small axes, colour bar
    def inset(self, rect, polar: bool = False):
        """A small matplotlib axes at a rectangle given in design pixels (for a chart); see-through ground."""
        x, y, w, h = rect
        ax = self.fig.add_axes([x / self.W, 1 - (y + h) / self.H, w / self.W, h / self.H], projection="polar" if polar else None)
        ax.set_facecolor("none")
        ax.patch.set_alpha(0)
        return ax

    def colourbar(self, x, y, w, cmap, vmin, vmax, ticks, label, h=16, fmt="{:g}", size=19):
        """A horizontal colour bar with its label above and tick values below."""
        th = self.theme
        ramp = cmap(np.linspace(0, 1, 256))[None, :, :3]
        self.ax.imshow(ramp, extent=(x, x + w, y + h, y), aspect="auto", zorder=19)
        self.ax.plot([x, x + w, x + w, x, x], [y, y, y + h, y + h, y], color=th.muted, lw=0.7, zorder=20)
        self.text(x, y - 9, label, size, colour=th.muted)
        for t in ticks:
            px = x + w * (t - vmin) / (vmax - vmin)
            self.ax.plot([px, px], [y + h, y + h + 5], color=th.muted, lw=0.8, zorder=20)
            self.text(px, y + h + 8 + size, fmt.format(t), size, ha="center")
        self.ax.set_xlim(0, self.W)
        self.ax.set_ylim(self.H, 0)

    def key(self, x, y, entries, size=21, gap=30, icon_size=26):
        """A legend: rows of (kind, colour, label); kind is "line", "dot", "box" or an icon name."""
        from . import icons

        for i, (kind, colour, label) in enumerate(entries):
            yy = y + i * gap
            if kind == "line":
                self.ax.plot([x, x + 34], [yy - 6, yy - 6], color=colour, lw=3.2, solid_capstyle="round", zorder=20)
            elif kind == "dot":
                self.ax.scatter([x + 17], [yy - 6], s=90, color=colour, zorder=20, linewidths=0)
            elif kind == "box":
                from matplotlib.patches import Rectangle

                self.ax.add_patch(Rectangle((x + 4, yy - 17), 26, 20, fc=colour, ec=self.theme.muted, lw=0.6, zorder=20))
            else:
                icons.draw(self.ax, kind, x + 17, yy - 7, icon_size, colour=colour, zorder=20)
            self.text(x + 48, yy, label, size)
        return y + len(entries) * gap

    # ------------------------------------------------------------------ output
    def image(self) -> np.ndarray:
        """The frame as an RGB array of 8-bit numbers (the figure stays open)."""
        self.ax.set_xlim(0, self.W)
        self.ax.set_ylim(self.H, 0)
        self.fig.canvas.draw()
        return np.asarray(self.fig.canvas.buffer_rgba())[..., :3].copy()

    def save(self, path) -> Path:
        """Write a PNG and close the figure."""
        from PIL import Image

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(self.image()).save(path, optimize=True)
        self.close()
        return path

    def close(self):
        import matplotlib.pyplot as plt

        plt.close(self.fig)


# ---------------------------------------------------------------------------------------------------- Natural Earth
@lru_cache(maxsize=None)
def _ne(category: str, name: str, res: str):
    import cartopy.io.shapereader as shp

    return list(shp.Reader(shp.natural_earth(resolution=res, category=category, name=name)).geometries())


@lru_cache(maxsize=None)
def countries(res: str = "110m") -> list:
    """Natural Earth countries: a list of (ISO3 code, name, shapely geometry, continent)."""
    import cartopy.io.shapereader as shp

    out = []
    for r in shp.Reader(shp.natural_earth(resolution=res, category="cultural", name="admin_0_countries")).records():
        a = r.attributes
        code = a.get("ISO_A3_EH") or a.get("ADM0_A3")
        if not code or code == "-99":
            code = a.get("ADM0_A3")
        out.append((code, a.get("NAME") or a.get("NAME_LONG"), r.geometry, a.get("CONTINENT", "")))
    return out


def _nice_step(span: float) -> float:
    for s in (1, 2, 5, 10, 15, 20, 30, 45, 60):
        if span / s <= 7:
            return float(s)
    return 60.0


class MapView:
    """A map inside a frame.

    Parameters
    ----------
    frame : Frame
    box : (west, east, south, north)
        Degrees. ``east`` may be larger than 180 for a map across the date line (west=100, east=290). For the polar
        map only ``south`` is used: the lowest latitude shown.
    proj : {"eq", "polar"}
        "eq": a plain latitude-longitude map, stretched so shapes are right at the middle latitude. "polar": the
        Northern Hemisphere seen from above the pole (equal steps of latitude along every meridian).
    rect : (x, y, w, h), optional
        Where in the frame (default: the layout's map rectangle).
    lon0 : float
        Polar map: the meridian that points down the page.

    Notes
    -----
    The box is widened to fill the rectangle, so the map has no empty bands.
    """

    def __init__(self, frame: Frame, box, proj: str = "eq", rect=None, lon0: float = 0.0):
        from matplotlib.patches import Circle, Rectangle

        self.f, self.proj = frame, proj
        self.x, self.y, self.w, self.h = rect or frame.rect("map")
        w0, e0, s0, n0 = (float(v) for v in box)
        if proj == "polar":
            self.lat_min, self.lon0 = s0, float(lon0)
            self.R = min(self.w, self.h) / 2
            self.cx, self.cy = self.x + self.w / 2, self.y + self.h / 2
            self.clip_patch = Circle((self.cx, self.cy), self.R, transform=frame.ax.transData)
            self.box = (-180.0, 180.0, s0, 90.0)
        elif proj == "eq":
            if e0 <= w0:
                e0 += 360.0
            latc = np.clip((s0 + n0) / 2, -70, 70)
            self.k = float(np.cos(np.radians(latc)))
            want = self.w / self.h                                  # widen the box to the rectangle
            have = (e0 - w0) * self.k / (n0 - s0)
            if have < want:
                d = ((n0 - s0) * want / self.k - (e0 - w0)) / 2
                w0, e0 = w0 - d, e0 + d
            else:
                d = ((e0 - w0) * self.k / want - (n0 - s0)) / 2
                s0, n0 = s0 - d, n0 + d
            self.box = (w0, e0, s0, n0)
            self.lonc = (w0 + e0) / 2
            self.clip_patch = Rectangle((self.x, self.y), self.w, self.h, transform=frame.ax.transData)
        else:
            raise ValueError(f"proj must be eq or polar (got {proj!r})")

    # ------------------------------------------------------------------ projection
    def xy(self, lon, lat):
        """Longitude and latitude (degrees, arrays allowed) -> x, y in design pixels."""
        lon, lat = np.asarray(lon, float), np.asarray(lat, float)
        if self.proj == "polar":
            r = (90.0 - lat) / (90.0 - self.lat_min) * self.R
            a = np.radians(lon - self.lon0)
            return self.cx + r * np.sin(a), self.cy + r * np.cos(a)
        w0, e0, s0, n0 = self.box
        lu = (lon - self.lonc + 180.0) % 360.0 - 180.0 + self.lonc
        return self.x + (lu - w0) / (e0 - w0) * self.w, self.y + (n0 - lat) / (n0 - s0) * self.h

    def lonlat(self, x, y):
        """Design pixels -> longitude, latitude (the inverse of ``xy``)."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        if self.proj == "polar":
            dx, dy = x - self.cx, y - self.cy
            r = np.hypot(dx, dy)
            return (np.degrees(np.arctan2(dx, dy)) + self.lon0 + 180) % 360 - 180, 90.0 - r / self.R * (90.0 - self.lat_min)
        w0, e0, s0, n0 = self.box
        return w0 + (x - self.x) / self.w * (e0 - w0), n0 - (y - self.y) / self.h * (n0 - s0)

    def km_per_px(self) -> float:
        """Kilometres per design pixel at the middle of the map."""
        if self.proj == "polar":
            return (90.0 - self.lat_min) * 111.2 / self.R
        return (self.box[3] - self.box[2]) * 111.2 / self.h

    def clip(self, artists):
        """Clip artists (one or a list) to the map."""
        for a in (artists if isinstance(artists, (list, tuple)) else [artists]):
            a.set_clip_path(self.clip_patch)
        return artists

    # ------------------------------------------------------------------ geometry -> paths
    def _pieces(self, geoms, lines: bool = False):
        """Clip lon/lat geometries to the map and return their coordinate arrays in design pixels."""
        import shapely
        from shapely import affinity

        out = []
        if self.proj == "polar":
            for g in geoms:
                if g.bounds[3] < self.lat_min:
                    continue
                c = shapely.clip_by_rect(g, -180.0, self.lat_min - 4, 180.0, 90.0)
                if c.is_empty:
                    continue
                out.append(shapely.segmentize(c, 1.0))
        else:
            w0, e0, s0, n0 = self.box
            for g in geoms:
                b = g.bounds
                if b[3] < s0 or b[1] > n0:
                    continue
                for sh in (-360.0, 0.0, 360.0):
                    if b[2] + sh < w0 or b[0] + sh > e0:
                        continue
                    c = shapely.clip_by_rect(affinity.translate(g, sh) if sh else g, w0 - 2, s0 - 2, e0 + 2, n0 + 2)
                    if not c.is_empty:
                        out.append(c)
        rings = []
        for g in out:
            for part in getattr(g, "geoms", [g]):
                if part.geom_type == "Polygon":
                    rings.append([np.asarray(r.coords)[:, :2] for r in (part.exterior, *part.interiors)])
                elif part.geom_type in ("LineString", "LinearRing"):
                    rings.append([np.asarray(part.coords)[:, :2]])
                elif hasattr(part, "geoms"):
                    for q in part.geoms:
                        if q.geom_type == "Polygon":
                            rings.append([np.asarray(r.coords)[:, :2] for r in (q.exterior, *q.interiors)])
                        elif q.geom_type == "LineString":
                            rings.append([np.asarray(q.coords)[:, :2]])
        return rings

    def _xy_plain(self, lonlat):
        """Project coordinates that are already inside the (unwrapped) box, without wrapping longitudes."""
        if self.proj == "polar":
            return np.c_[self.xy(lonlat[:, 0], lonlat[:, 1])]
        w0, e0, s0, n0 = self.box
        return np.c_[self.x + (lonlat[:, 0] - w0) / (e0 - w0) * self.w, self.y + (n0 - lonlat[:, 1]) / (n0 - s0) * self.h]

    def path(self, geoms, closed: bool = True):
        """One matplotlib Path (design pixels) of lon/lat shapely geometries, clipped to the map."""
        from matplotlib.path import Path as MPath

        verts, codes = [], []
        for rings in self._pieces(geoms):
            for xy in rings:
                if len(xy) < 2:
                    continue
                p = self._xy_plain(xy)
                verts.append(p)
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(p) - 1)
                if closed and len(p) > 2:
                    codes[-1] = MPath.CLOSEPOLY
        if not verts:
            return None
        return MPath(np.concatenate(verts), codes)

    def patch(self, geoms, closed=True, **kw):
        """Add lon/lat geometries to the frame as one patch, clipped to the map (None if nothing is inside)."""
        from matplotlib.patches import PathPatch

        p = self.path(geoms, closed)
        if p is None:
            return None
        a = PathPatch(p, **kw)
        self.f.ax.add_patch(a)
        self.clip(a)
        return a

    # ------------------------------------------------------------------ the base map
    def base(self, res: str = "110m", borders: bool = True, graticule: bool = True, labels: bool = True, land: bool = True,
             land_alpha: float = 1.0):
        """Sea, land, coast, borders and graticule in the style of the theme. ``land=False`` draws no land fill (a
        field will cover the map) but keeps the coast; ``land_alpha`` thins the land fill (a quiet ground under data)."""
        from matplotlib.patches import Circle, Rectangle
        from matplotlib.transforms import Affine2D

        th, ax = self.f.theme, self.f.ax
        if th.sea:
            sea = (Circle((self.cx, self.cy), self.R, fc=th.sea, ec="none", zorder=1) if self.proj == "polar"
                   else Rectangle((self.x, self.y), self.w, self.h, fc=th.sea, ec="none", zorder=1))
            ax.add_patch(sea)
        elif self.proj == "polar" or th.bg_kind in ("gradient", "grid", "halftone", "wash", "stars", "paper", "vignette"):
            pass                                                       # the ground shows through
        if graticule:
            self.graticule(labels)
        coast = _ne("physical", "coastline", res)
        if not land:
            self.patch(coast, closed=False, fc="none", ec=th.coast, lw=1.0, zorder=4.2, joinstyle="round")
            if self.proj == "polar":
                ax.add_patch(Circle((self.cx, self.cy), self.R, fc="none", ec=th.coast, lw=1.4, zorder=16))
            return
        lands = _ne("physical", "land", res)
        sea_c = th.sea or T.mix(th.bg, th.bg2, 0.5)
        if th.coast_rings:
            for k in range(th.coast_rings, 0, -1):
                self.patch(coast, closed=False, fc="none", ec=T.mix(sea_c, th.coast, 0.07 + 0.07 * (th.coast_rings - k)),
                           lw=5.5 * k, zorder=2, capstyle="round", joinstyle="round")
        style = th.land_style
        if style == "offset":
            a = self.patch(lands, fc=th.accent2, ec="none", alpha=0.9, zorder=2.5)
            if a is not None:
                a.set_transform(Affine2D().translate(9, 9) + ax.transData)
            self.patch(lands, fc=T.mix(T.mix(th.bg, th.bg2, 0.5), th.land, land_alpha), ec="none", alpha=0.95, zorder=3)
        elif style == "hatch":
            import matplotlib as mpl

            with mpl.rc_context({"hatch.linewidth": 0.6}):
                self.patch(lands, fc=th.land, ec=T.mix(th.land, th.ink, 0.30), lw=0, hatch="////", zorder=3)
        elif style == "wash":
            self.patch(lands, fc=th.land, ec="none", alpha=0.62, zorder=3)
            for lw, al in ((11, 0.07), (6, 0.10), (3, 0.16)):
                self.patch(coast, closed=False, fc="none", ec=th.coast, lw=lw, alpha=al, zorder=3.2, capstyle="round")
        elif style == "outline":
            self.patch(lands, fc=th.land, ec="none", alpha=0.75, zorder=3)
        else:
            self.patch(lands, fc=th.land, ec="none", zorder=3, alpha=land_alpha)
        if borders:
            self.patch(_ne("cultural", "admin_0_boundary_lines_land", res), closed=False, fc="none", ec=th.border,
                       lw=0.8, zorder=3.6, alpha=0.9, linestyle=(0, (4, 2.5)) if th.name in ("paper_atlas", "blueprint") else "-")
        if style != "offset":
            self.patch(coast, closed=False, fc="none", ec=th.coast, lw={"outline": 1.5, "wash": 0.8, "hatch": 1.3}.get(style, 1.0),
                       zorder=3.8, joinstyle="round")
        if self.proj == "polar":
            ax.add_patch(Circle((self.cx, self.cy), self.R, fc="none", ec=th.coast, lw=1.4, zorder=16))

    def coast(self, res: str = "110m", borders: bool = False, width: float = 1.0, alpha: float = 0.9, zorder: float = 4.2):
        """Coast lines (and country borders) alone, to lay over a field that covers the map."""
        th = self.f.theme
        if borders:
            self.patch(_ne("cultural", "admin_0_boundary_lines_land", res), closed=False, fc="none", ec=th.border, lw=0.7,
                       zorder=zorder - 0.1, alpha=alpha * 0.8)
        self.patch(_ne("physical", "coastline", res), closed=False, fc="none", ec=th.coast, lw=width, zorder=zorder, alpha=alpha,
                   joinstyle="round")

    def graticule(self, labels: bool = True, zorder: float = 1.5):
        """Meridians and parallels at a round step, with small degree labels inside the map edge."""
        th, ax = self.f.theme, self.f.ax
        if self.proj == "polar":
            step = 20.0 if 90 - self.lat_min > 45 else 10.0
            tt = np.linspace(0, 360, 181)
            for lat in np.arange(90 - step, self.lat_min, -step):
                x, y = self.xy(tt, np.full_like(tt, lat))
                ax.plot(x, y, color=th.graticule, lw=0.9, zorder=zorder)
                if labels:
                    lx, ly = self.xy(self.lon0 + 135, lat)
                    self.f.text(lx, ly, f"{lat:.0f}°N", 16, colour=th.muted, ha="center", va="center", zorder=15, alpha=0.9)
            for lon in np.arange(0, 360, 30):
                x, y = self.xy([lon, lon], [self.lat_min, 90 - step])
                ax.plot(x, y, color=th.graticule, lw=0.9, zorder=zorder)
            return
        w0, e0, s0, n0 = self.box
        step = _nice_step(max(e0 - w0, (n0 - s0)))
        arts = []
        for lon in np.arange(np.ceil(w0 / step) * step, e0, step):
            px = self.x + (lon - w0) / (e0 - w0) * self.w
            arts += ax.plot([px, px], [self.y, self.y + self.h], color=th.graticule, lw=0.9, zorder=zorder)
            if labels and self.x + 40 < px < self.x + self.w - 40:
                l180 = (lon + 180) % 360 - 180
                s = f"{abs(l180):.0f}°{'E' if l180 > 0 else 'W' if l180 < 0 else ''}"
                self.f.text(px + 4, self.y + self.h - 8, s, 15, colour=th.muted, zorder=15, alpha=0.9)
        for lat in np.arange(np.ceil(s0 / step) * step, n0, step):
            py = self.y + (n0 - lat) / (n0 - s0) * self.h
            arts += ax.plot([self.x, self.x + self.w], [py, py], color=th.graticule, lw=0.9, zorder=zorder)
            if labels and self.y + 30 < py < self.y + self.h - 30:
                s = f"{abs(lat):.0f}°{'N' if lat > 0 else 'S' if lat < 0 else ''}"
                self.f.text(self.x + 6, py - 5, s, 15, colour=th.muted, zorder=15, alpha=0.9)
        self.clip(arts)

    # ------------------------------------------------------------------ data layers
    def raster(self, field, lons, lats, cmap, vmin, vmax, alpha=1.0, step: int = 2, zorder=2.2, levels: int | None = None,
               mask=None):
        """Draw a field given on a regular latitude-longitude grid, coloured with ``cmap``.

        ``lons`` and ``lats`` are the cell centres (regular steps; latitude may run either way). ``levels`` cuts the
        colours into that many flat steps. ``mask`` (same shape as ``field``, True = draw) hides cells. The field is
        sampled on every ``step``-th design pixel. Returns the image artist.
        """
        from scipy.ndimage import map_coordinates

        lons, lats = np.asarray(lons, float), np.asarray(lats, float)
        nx, ny = int(self.w // step), int(self.h // step)
        px = self.x + (np.arange(nx) + 0.5) * step
        py = self.y + (np.arange(ny) + 0.5) * step
        X, Y = np.meshgrid(px, py)
        lo, la = self.lonlat(X, Y)
        dlon, dlat = lons[1] - lons[0], lats[1] - lats[0]
        glob = abs(abs(dlon) * len(lons) - 360.0) < abs(dlon) * 1.5
        ci = ((lo - lons[0]) % 360.0) / dlon if glob else (lo - lons[0]) / dlon
        ri = (la - lats[0]) / dlat
        f = np.asarray(field, float)
        ok = np.isfinite(f)
        val = map_coordinates(np.where(ok, f, 0.0), [ri, ci], order=1, mode="grid-wrap" if glob else "nearest")
        wgt = map_coordinates(ok.astype(float) if mask is None else (ok & np.asarray(mask, bool)).astype(float), [ri, ci],
                              order=1, mode="grid-wrap" if glob else "nearest")
        inside = (ri >= -0.5) & (ri <= len(lats) - 0.5)
        if not glob:
            inside &= (ci >= -0.5) & (ci <= len(lons) - 0.5)
        if self.proj == "polar":
            inside &= np.hypot(X - self.cx, Y - self.cy) <= self.R
        t = np.clip((val - vmin) / (vmax - vmin), 0, 1)
        if levels:
            t = np.minimum(np.floor(t * levels), levels - 1) / (levels - 1)
        rgba = cmap(t)
        rgba[..., 3] = np.where(inside, np.clip(wgt, 0, 1), 0.0) * alpha
        im = self.f.ax.imshow(rgba, extent=(self.x, self.x + nx * step, self.y + ny * step, self.y), interpolation="bilinear",
                              aspect="auto", zorder=zorder)
        self.f.ax.set_xlim(0, self.f.W)
        self.f.ax.set_ylim(self.f.H, 0)
        return im

    def label(self, lon, lat, s, size=20, dx=10, dy=-8, colour=None, dot=True, **kw):
        """A place label with a small dot and a halo in the ground colour."""
        th = self.f.theme
        x, y = self.xy(lon, lat)
        if dot:
            self.f.ax.scatter([x], [y], s=26, color=colour or th.ink, zorder=14, linewidths=0)
        ground = th.land if th.land_style in ("fill", "hatch") else T.mix(th.bg, th.bg2, 0.5)
        return self.f.text(x + dx, y + dy, s, size, colour=colour or th.ink, halo=ground, zorder=15, **kw)


# ------------------------------------------------------------------------------------------------------------ films
def ffmpeg_exe() -> str:
    """The ffmpeg program: the one on the PATH, else the one that ``pip install imageio-ffmpeg`` brings."""
    import shutil

    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


class Film:
    """Write a film frame by frame: each frame goes straight into ffmpeg (H.264, yuv420p, 30 frames a second).

    Parameters
    ----------
    path : path
        The MP4 to write.
    size : (width, height)
        Pixels of the frames that will be added (made even).
    fps : int
    crf : int
        Quality: lower is better and larger (18 to 26 are sensible).
    """

    def __init__(self, path, size, fps: int = 30, crf: int = 20):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.w, self.h = int(size[0]) // 2 * 2, int(size[1]) // 2 * 2
        self.fps, self.n = fps, 0
        self.proc = subprocess.Popen(
            [ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.w}x{self.h}", "-r", str(fps),
             "-i", "-", "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", "-crf", str(crf), "-movflags", "+faststart",
             str(self.path)], stdin=subprocess.PIPE)

    def add(self, rgb: np.ndarray, repeat: int = 1):
        """Add one frame (an RGB array of 8-bit numbers), ``repeat`` times."""
        data = np.ascontiguousarray(rgb[: self.h, : self.w, :3]).tobytes()
        for _ in range(max(1, int(repeat))):
            self.proc.stdin.write(data)
            self.n += 1

    def close(self) -> Path:
        self.proc.stdin.close()
        if self.proc.wait():
            raise RuntimeError(f"ffmpeg could not write {self.path}")
        return self.path

    @property
    def seconds(self) -> float:
        return self.n / self.fps


def gif_from(mp4, gif, max_mb: float = 5.0, width: int = 640, fps: int = 10) -> Path:
    """A GIF of a film, made smaller (fewer frames a second, then narrower) until it is under ``max_mb``."""
    mp4, gif = Path(mp4), Path(gif)
    for w, f, colours in ((width, fps, 128), (width, max(6, fps - 2), 96), (int(width * 0.85), max(6, fps - 3), 80),
                          (int(width * 0.7), 6, 64), (int(width * 0.6), 5, 48), (int(width * 0.5), 4, 32)):
        vf = (f"fps={f},scale={w // 2 * 2}:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors={colours}:stats_mode=diff[p];"
              f"[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(mp4), "-vf", vf, "-loop", "0", str(gif)], check=True)
        if gif.stat().st_size <= max_mb * 1e6:
            break
    return gif


def site_copy(mp4, out, width: int = 1280, crf: int = 27) -> Path:
    """A smaller copy of a film for a web page (narrower, more compressed)."""
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(mp4), "-vf", f"scale={width}:-2:flags=lanczos", "-c:v", "libx264",
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-crf", str(crf), "-movflags", "+faststart", "-an", str(out)], check=True)
    return Path(out)


def thumb(png, jpg, width: int = 640, quality: int = 84) -> Path:
    """A JPEG thumbnail of a picture."""
    from PIL import Image

    im = Image.open(png).convert("RGB")
    im.thumbnail((width, width * 4))
    im.save(jpg, "JPEG", quality=quality, optimize=True)
    return Path(jpg)
