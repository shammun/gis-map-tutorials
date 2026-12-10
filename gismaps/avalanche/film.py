"""gismaps.avalanche.film: the frames of the mountain film, the poster and the views of the layer page.

The film is a list of scenes; every frame is a function of its number alone (``Movie.frame(i)``), so any part of the
film can be made on its own, in any order, by several processes.

=========  ======================================================================================================
scene      what it shows
=========  ======================================================================================================
open       the globe turning to the place, then closing in on it
region     the wider region in 3-D (vertical exaggeration printed); rain and snow of the storm days adding up
mountain   the mountain in 3-D with its peaks, villages and the point of interest
storm      estimated snowfall adding up on the terrain, hour by hour, with a chart for the point
slope      the 30-45 degree band where slab avalanches usually start; an illustrative steepest-descent line
satellite  Sentinel-2 before and after, laid on the terrain, with a swipe
close      the facts with their sources, and a line of remembrance (presets) or the data credits
=========  ======================================================================================================
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .. import credit as _credit
from ..look import themes as T
from . import draw as D
from . import sources as S
from .project import Project, nice_day, split_lines
from .render3d import R_EARTH, Camera, Terrain, ease, mix_camera, render

SCENES = (("open", 4.0), ("region", 6.0), ("mountain", 6.5), ("storm", 8.0), ("slope", 8.0), ("satellite", 7.0), ("close", 5.5))
FADE = 0.5                                                     # seconds of cross-fade between scenes


def _bearing(lat0, lon0, lat1, lon1) -> float:
    dx = (lon1 - lon0) * np.cos(np.radians((lat0 + lat1) / 2))
    return float(np.degrees(np.arctan2(dx, lat1 - lat0)) % 360.0)


def _clock(t, a, b):
    """0 before ``a``, 1 after ``b``, a smooth ramp between (``t`` is the scene's own time in seconds)."""
    return ease((t - a) / max(b - a, 1e-6))


class Movie:
    """The film of a ``Project``.

    size    (width, height) of the frames
    fps     frames per second
    ss      2 = film quality (every frame is worked out twice as large and averaged down), 1 = quick
    author  the name in "Map created by ..."; None leaves the line out
    """

    def __init__(self, project: Project, size=(1920, 1080), fps: int = 30, ss: int = 2, author=_credit.AUTHOR, scenes=None):
        self.P, self.size, self.fps, self.ss = project, (int(size[0]), int(size[1])), int(fps), int(ss)
        self.th = project.theme
        self.author = _credit.author_line(author)
        self.bg = tuple(int(v * 255) for v in T.rgb(self.th.bg))
        self.ground = self._ground_for(self.size)                # what is behind the terrain: a colour, or the theme's ground
        have = {"open", "region", "mountain", "close"}
        if project.gfs is not None and "snow" in project.layers:
            have.add("storm")
        if "slope" in project.layers:
            have.add("slope")
        if project.s2 is not None:
            have.add("satellite")
        self.scenes = [(n, s) for n, s in SCENES if n in have and (scenes is None or n in scenes)]
        self.starts, t = [], 0
        for _, sec in self.scenes:
            self.starts.append(t)
            t += int(round(sec * fps))
        self.n = t
        self._views, self._tex, self._last = {}, {}, {}
        self._cameras()

    # ------------------------------------------------------------------------------------------------- cameras
    def _cameras(self):
        P, sp = self.P, self.P.spec
        Tm = P.T
        ew = sp.box_km[0] * 1000.0
        zmid = float(np.percentile(Tm.z, 55)) * Tm.vertical
        az = _bearing(sp.point[0], sp.point[1], sp.lat, sp.lon) if sp.point else 20.0
        aspect = self.size[0] / self.size[1]
        k = 1.0 if aspect >= 1.2 else 1.9                         # a tall frame needs more distance for the same box
        self.az = az
        self.cam_wide = Camera((0.0, 0.0, zmid), 1.42 * ew * k, az - 34.0, 33.0, 30.0, (0.0, 0.04))
        self.cam_main = Camera((0.0, 0.0, zmid), 0.98 * ew * k, az - 6.0, 28.0, 30.0, (0.0, 0.05))
        if sp.point:
            px, py, pz = Tm.xyz(*sp.point)[0]
            near = float(np.clip(7.0 * P.line["length"], 4500.0, 0.36 * ew)) if P.line is not None else 0.36 * ew
            self.cam_close = Camera((float(px), float(py), float(pz) + 0.03 * near * Tm.vertical), near * k, az + 14.0, 32.0, 30.0, (-0.06, 0.02))
        else:
            self.cam_close = Camera((0.0, 0.0, zmid), 0.6 * ew * k, az + 14.0, 30.0, 30.0)
        R = P.R
        sx, sy = (sp.centre[1] - R.lon0) * R.kx, (sp.centre[0] - R.lat0) * R.ky
        self.site_xy = (float(sx), float(sy))
        self.top_d = 2.0e6 * (1.0 if aspect >= 1.2 else 0.8)
        self.cam_top = Camera((sx, sy, 0.0), self.top_d, 0.0, 89.9, 30.0)
        self.cam_region = Camera((sx, sy + 60e3, 0.0), 1.25e6 * k, 0.0, 47.0, 30.0, (0.0, 0.03))
        self.cam_region_in = Camera((sx, sy, 0.0), 0.42e6 * k, az * 0.25, 40.0, 30.0)

    def view(self, terrain: Terrain, cam: Camera, keep: str | None = None):
        """Render a view; ``keep`` = a name under which a still camera's view is kept for the next frames."""
        if keep and keep in self._views:
            return self._views[keep]
        v = render(terrain, cam, self.size, self.ss)
        if keep:
            self._views[keep] = v
        return v

    def tex(self, name: str):
        """The textures laid on the terrain, each made once."""
        if name in self._tex:
            return self._tex[name]
        P = self.P
        if name == "mountain":
            t = P.relief(P.T)
        elif name == "mountain_fine":                            # the same relief on the finer grid of the slope layer
            t = P.relief(P.fine(2), lo=float(np.percentile(P.T.z, 1)), hi=float(np.percentile(P.T.z, 99.5)))
        elif name == "mountain_grey":
            t = P.relief(P.T, grey=0.55)
        elif name == "slope":
            t = P.slope_texture()
        elif name in ("before", "after"):
            t = P.s2[name]
            gap = t.sum(axis=-1) == 0                            # outside the satellite's swath: the grey relief shows instead
            if gap.any():
                rel = np.asarray(Image.fromarray(P.relief(P.T, grey=0.8)).resize((t.shape[1], t.shape[0]), Image.BILINEAR))
                t = np.where(gap[..., None], rel, t)
        elif name == "region":
            t = self._region_texture()
        elif name == "globe":
            g = P.globe
            t = P.relief(Terrain(g["z"], g["lat"], g["lon"], 1.0), sea=True, lo=0.0, hi=5600.0, shade_x=55.0)
        else:
            raise KeyError(name)
        self._tex[name] = t
        return t

    def _region_texture(self, up: int = 3) -> np.ndarray:
        """Shaded relief of the region, three times finer than its heights, with country borders and the district."""
        P, R = self.P, self.P.R
        base = P.relief(R, sea=True, lo=0.0, hi=5600.0, shade_x=14.0)
        im = Image.fromarray(base).resize((base.shape[1] * up, base.shape[0] * up), Image.BICUBIC).convert("RGBA")
        pen = D.Pen(im, self.th, k=1.0)

        def xy(ln):
            r, c = R.rowcol(ln[:, 1], ln[:, 0])
            return list(zip(c * up, r * up))

        for ln in split_lines(P.admin["borders"]):
            pen.line(xy(ln), self.th.coast, 2.6, 0.9)
        d = P.admin["district_outline"]
        if d.shape[0] > 2:
            pen.line(xy(d), self.th.accent, 2.4, 0.95)
        return D.to_array(im)

    # --------------------------------------------------------------------------------------------------- globe
    def globe(self, lat0: float, lon0: float, radius: float) -> np.ndarray:
        """The Earth seen from far away (an orthographic view) centred on a place; ``radius`` in pixels."""
        w, h = self.size
        tex, g = self.tex("globe"), self.P.globe
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        x = (x - w / 2) / radius
        y = (h / 2 - y) / radius
        rho = np.hypot(x, y)
        on = rho < 1.0
        c = np.arcsin(np.clip(rho, 0, 1))
        p0 = np.radians(lat0)
        with np.errstate(invalid="ignore", divide="ignore"):
            lat = np.arcsin(np.clip(np.cos(c) * np.sin(p0) + np.where(rho > 0, y * np.sin(c) * np.cos(p0) / rho, 0.0), -1, 1))
            lon = np.radians(lon0) + np.arctan2(x * np.sin(c), rho * np.cos(c) * np.cos(p0) - y * np.sin(c) * np.sin(p0))
        lat, lon = np.degrees(lat), (np.degrees(lon) + 180.0) % 360.0 - 180.0
        fr = (g["lat"][0] - lat) / (g["lat"][0] - g["lat"][-1]) * (g["lat"].size - 1)
        fc = (lon - g["lon"][0]) / (g["lon"][-1] - g["lon"][0]) * (g["lon"].size - 1)
        out = np.stack([ndi.map_coordinates(tex[..., k].astype(np.float32), [fr, fc], order=1, mode="nearest") for k in range(3)], axis=-1)
        if radius > 0.9 * h:                                     # close in: the finer regional relief where it exists
            R, rt = self.P.R, self.tex("region")
            rr, cc = R.rowcol(lat, lon)
            ny, nx = R.shape
            inside = (rr > 0) & (rr < ny - 1) & (cc > 0) & (cc < nx - 1) & on
            edge = np.clip(np.minimum.reduce([rr, ny - 1 - rr, cc, nx - 1 - cc]) / 30.0, 0, 1) * inside * float(np.clip((radius / h - 0.9) / 0.6, 0, 1))
            sy, sx = (rt.shape[0] - 1) / (ny - 1), (rt.shape[1] - 1) / (nx - 1)
            fine = np.stack([ndi.map_coordinates(rt[..., k].astype(np.float32), [np.clip(rr, 0, ny - 1) * sy, np.clip(cc, 0, nx - 1) * sx],
                                                 order=1, mode="nearest") for k in range(3)], axis=-1)
            out = out * (1 - edge[..., None]) + fine * edge[..., None]
        limb = np.clip(1.0 - rho, 0, 1) ** 0.35                  # the edge of the ball a little darker
        out = out * (0.72 + 0.28 * limb[..., None])
        bg = np.asarray(self.ground, dtype=np.float32)
        soft = np.clip((1.0 - rho) * radius, 0, 1)[..., None]    # one pixel of soft edge
        return np.clip(out * soft + bg * (1 - soft), 0, 255).astype(np.uint8)

    # -------------------------------------------------------------------------------------------- frame furniture
    def dress(self, rgb, title=None, sub=None, credits=(), kicker=None, alpha=1.0, chip=None) -> Image.Image:
        """Title block (top left), a small chip (bottom left), the data credits and the creator line (bottom)."""
        im = D.to_image(rgb)
        pen = D.Pen(im, self.th)
        k, w, h = pen.k, *self.size
        m = 44 * k
        sp = self.P.spec
        if title:
            kick = (kicker or f"{sp.name} · {self.P.country}").upper()
            tw = min(w - 2 * m, 1080 * k)
            lines = pen.wrap(title, 42, tw, "title")
            subs = pen.wrap(sub, 24, tw, "body") if sub else []
            bh = (38 + 54 * len(lines) + 33 * len(subs) + 16) * k
            bw = max([pen.width(kick, 19, "bold")] + [pen.width(s, 42, "title") for s in lines] + [pen.width(s, 24, "body") for s in subs]) + 44 * k
            pen.panel((m - 20 * k, m - 16 * k, m - 20 * k + bw, m - 16 * k + bh), self.th.bg, 0.84 * alpha)
            pen.text(m, m, kick, 19, "bold", self.th.accent, alpha=alpha)
            y = m + 30 * k
            for s in lines:
                pen.text(m, y, s, 42, "title", self.th.ink, alpha=alpha)
                y += 54 * k
            for s in subs:
                pen.text(m, y + 2 * k, s, 24, "body", self.th.muted, alpha=alpha)
                y += 33 * k
        lines = []
        for c in credits:
            lines += pen.wrap(c, 15.5, w - 2 * m - (pen.width(self.author, 17, "bold") + 40 * k if self.author else 0), "body")
        n = max(len(lines), 1)
        y0 = h - (16 + 22 * n) * k
        pen.panel((0, y0 - 8 * k, w, h + 20), self.th.bg, 0.86, radius=0)
        for i, s in enumerate(lines):
            pen.text(m, y0 + i * 22 * k, s, 15.5, "body", self.th.muted)
        if self.author:
            pen.text(w - m, h - 14 * k, self.author, 17, "bold", self.th.ink, "rs")
        if chip:
            cw = pen.width(chip, 18, "body") + 28 * k
            pen.panel((m - 20 * k, y0 - 54 * k, m - 20 * k + cw, y0 - 18 * k), self.th.bg, 0.84, radius=10)
            pen.text(m - 6 * k, y0 - 36 * k, chip, 18, "body", self.th.muted, "lm")
        self._credit_top = y0 - 8 * k
        return im

    def labels(self, im, view, items, alpha=1.0, avoid=()):
        """Names on the 3-D view: a mark on the ground, a thin leader and the name above it."""
        pen = D.Pen(im, self.th)
        k = pen.k
        taken = [tuple(b) for b in avoid]
        if "labels" not in self.P.layers:                        # the place-label layer is off: only the point of interest stays
            items = [it for it in items if it["kind"] == "point"]
        for it in items:
            px, py, seen = view.place(it["lat"], it["lon"])
            if not seen[0]:
                continue
            x, y = float(px[0]), float(py[0])
            kind = it["kind"]
            name = it["name"]
            if kind in ("summit", "peak") and it.get("ele") == it.get("ele") and it.get("ele"):
                name += f"  {it['ele']:,.0f} m"
            size, role, col = (25, "bold", self.th.ink) if kind == "summit" else (25, "bold", self.th.accent) if kind == "point" else (20, "body", self.th.ink)
            up = (58 if kind in ("summit", "point") else 40) * k
            tw = pen.width(name, size, role)
            tx = float(np.clip(x, tw / 2 + 12 * k, self.size[0] - tw / 2 - 12 * k))
            box = (tx - tw / 2 - 6 * k, y - up - size * k - 8 * k, tx + tw / 2 + 6 * k, y - up + 6 * k)
            if box[1] < 8 * k or box[3] > getattr(self, "_credit_top", self.size[1]) or any(
                    box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in taken):
                continue
            taken.append(box)
            pen.line([(x, y - 6 * k), (tx, y - up + 4 * k)], self.th.bg, 4.0, 0.9 * alpha)
            pen.line([(x, y - 6 * k), (tx, y - up + 4 * k)], col, 1.6, alpha)
            if kind == "point":
                pen.ring(x, y, 13, self.th.accent, 4.0, alpha=alpha)
                pen.ring(x, y, 4, self.th.accent, 2.0, fill=self.th.accent, alpha=alpha)
            elif kind in ("summit", "peak"):
                pen.triangle(x, y, 9 if kind == "summit" else 7, col, self.th.bg)
            else:
                pen.ring(x, y, 5, self.th.ink, 2.0, fill=self.th.bg, alpha=alpha)
            pen.text(tx, y - up, name, size, role, col, "ms", halo=self.th.bg, alpha=alpha)
        return taken

    def chip(self, terrain) -> str:
        return f"3-D terrain · vertical ×{terrain.vertical:g}" + (" (true scale)" if terrain.vertical == 1 else "")

    # --------------------------------------------------------------------------------------------------- scenes
    def frame(self, i: int) -> np.ndarray:
        """Frame number ``i`` of the film (0 ... n - 1) as an (h, w, 3) picture."""
        i = int(np.clip(i, 0, self.n - 1))
        k = max(j for j, s in enumerate(self.starts) if s <= i)
        name, sec = self.scenes[k]
        t = (i - self.starts[k]) / self.fps
        a = D.to_array(getattr(self, "scene_" + name)(t, sec))
        if k > 0 and t < FADE:                                   # cross-fade from the last frame of the scene before
            pn, ps = self.scenes[k - 1]
            if pn not in self._last:
                self._last[pn] = D.to_array(getattr(self, "scene_" + pn)(ps - 1.0 / self.fps, ps))
            a = D.fade(self._last[pn], a, ease(t / FADE))
        return a

    def scene_open(self, t, sec):
        sp, h = self.P.spec, min(self.size[1], self.size[0] * 1.2)
        la, lo = sp.centre
        u = _clock(t, 0.0, sec * 0.62)
        z = _clock(t, sec * 0.45, sec)
        r_end = 1.866 * self.size[1] * R_EARTH / self.top_d                 # the size at which the globe matches the region view
        radius = float(np.exp(np.log(0.40 * h) * (1 - z) + np.log(r_end) * z))
        img = self.globe(la - 12.0 * (1 - u), lo - 34.0 * (1 - u), radius)
        h = self.size[1]
        im = self.dress(img, sp.title or f"{sp.name}, {self.P.country}", sp.subtitle or nice_day(sp.event_day),
                        self.P.credits("etopo"), alpha=1.0 - _clock(t, sec - 0.9, sec - 0.2))
        if z < 0.6:
            pen = D.Pen(im, self.th)
            w, h = self.size
            p0, l0 = np.radians(la - 12.0 * (1 - u)), np.radians(lo - 34.0 * (1 - u))
            p1, l1 = np.radians(la), np.radians(lo)
            x = w / 2 + radius * np.cos(p1) * np.sin(l1 - l0)
            y = h / 2 - radius * (np.cos(p0) * np.sin(p1) - np.sin(p0) * np.cos(p1) * np.cos(l1 - l0))
            a = 1.0 - _clock(z, 0.3, 0.6)
            pen.ring(x, y, 12, self.th.accent, 4.0, alpha=a)
        return im

    def _region_storm(self, f: float):
        """The region texture with the precipitation total up to fraction ``f`` of the weather span laid over it."""
        P = self.P
        tot = P.region_totals()
        x = f * (tot.shape[0] - 1)
        i = int(np.floor(x))
        cur = tot[i] + (tot[min(i + 1, tot.shape[0] - 1)] - tot[i]) * (x - i)
        tex = self.tex("region")
        val = P.gfs_on(cur, P.R)
        val = ndi.zoom(val, (tex.shape[0] / val.shape[0], tex.shape[1] / val.shape[1]), order=1)
        return P.overlay(tex, val, P.rain_stops(), 15.0, self.rain_hi, alpha_hi=0.86), x

    @property
    def rain_hi(self) -> float:
        if not hasattr(self, "_rain_hi"):
            tot = self.P.region_totals()[-1]
            self._rain_hi = float(np.clip(np.ceil(np.percentile(tot, 99.7) / 50.0) * 50.0, 100.0, 600.0))
        return self._rain_hi

    def _when(self, x: float) -> str:
        g = self.P.gfs
        d = self.P.local(g["time"][int(round(np.clip(x, 0, g["time"].size - 1)))])
        return f"{d.day} {d.strftime('%B')} · {d.hour:02d}:{d.minute:02d} {self.P.spec.tz_name}"

    def scene_region(self, t, sec):
        P, sp = self.P, self.P.spec
        tilt = _clock(t, 0.3, 2.1)
        cam = mix_camera(self.cam_top, self.cam_region, tilt)
        still = tilt >= 1.0
        v = self.view(P.R, cam, "region" if still else None)
        storm = P.gfs is not None and "precip" in P.layers
        f = _clock(t, 2.0, sec - 1.3) if storm else 0.0
        if storm and f > 0:
            tex, x = self._region_storm(f)
        else:
            tex, x = self.tex("region"), 0.0
        img = v.drape(tex, self.ground, haze=0.25 * tilt, haze_colour=self.bg)
        d0, d1 = sp.days
        title = f"The storm of {nice_day(d0, False)} to {nice_day(d1)}" if storm else f"Where {sp.name} is"
        sub = "Rain and snow added up hour by hour (weather model analysis, 27-km grid)" if storm else None
        im = self.dress(img, title, sub, P.credits("etopo", "gfs", "borders"), chip=self.chip(P.R), alpha=_clock(t, 0.2, 0.9))
        pen = D.Pen(im, self.th)
        k = pen.k
        names = __import__("json").loads(S.text(P.admin["map_names"])) if "map_names" in P.admin else {"countries": [], "cities": []}
        a = _clock(t, 1.6, 2.4)
        if a > 0:
            px, py, seen = v.place(sp.centre[0], sp.centre[1])
            taken = []
            if seen[0]:
                x0, y0 = float(px[0]), float(py[0])
                pen.ring(x0, y0, 15, self.th.accent, 4.5, alpha=a)
                lab = f"{sp.name}" + (f" · {P.district} district" if P.district else "")
                bx = pen.text(x0 + 24 * k, y0 - 4 * k, lab, 27, "bold", self.th.accent, "lm", halo=self.th.bg, alpha=a)
                taken.append(bx)
            for nm, la, lo in names["countries"]:
                qx, qy, s2 = v.place(la, lo)
                if s2[0]:
                    bx = pen.d.textbbox((float(qx[0]), float(qy[0])), nm, font=pen.font("bold", 24), anchor="mm")
                    if not any(bx[0] < b[2] and b[0] < bx[2] and bx[1] < b[3] and b[1] < bx[3] for b in taken) and bx[1] > 190 * k:
                        pen.text(float(qx[0]), float(qy[0]), nm, 24, "bold", self.th.muted, "mm", halo=self.th.bg, alpha=a * 0.9)
                        taken.append(bx)
            for nm, la, lo in names["cities"]:
                qx, qy, s2 = v.place(la, lo)
                if s2[0]:
                    bx = pen.d.textbbox((float(qx[0]) + 12 * k, float(qy[0])), nm, font=pen.font("body", 20), anchor="lm")
                    if (not any(bx[0] < b[2] + 8 and b[0] < bx[2] + 8 and bx[1] < b[3] + 8 and b[1] < bx[3] + 8 for b in taken)
                            and bx[1] > 190 * k and bx[3] < self._credit_top - 64 * k and bx[2] < self.size[0] - 10 * k):
                        pen.ring(float(qx[0]), float(qy[0]), 4.5, self.th.ink, 2.0, fill=self.th.bg, alpha=a)
                        pen.text(float(qx[0]) + 12 * k, float(qy[0]), nm, 20, "body", self.th.ink, "lm", halo=self.th.bg, alpha=a)
                        taken.append(bx)
        if storm and f > 0:
            w, h = self.size
            bw = 470 * k
            bx0, by0 = w - 44 * k - bw - 40 * k, (44 * k - 16 * k if w >= h else 250 * k)      # a tall frame: below the title
            pen.panel((bx0, by0, w - 24 * k, by0 + 168 * k), self.th.bg, 0.86)
            pen.text(bx0 + 20 * k, by0 + 16 * k, self._when(x), 25, "num", self.th.ink)
            pen.colourbar(bx0 + 20 * k, by0 + 98 * k, bw, P.rain_stops(), 0, self.rain_hi,
                          [0, self.rain_hi / 2, self.rain_hi], "rain + snow so far, mm of water", size=18)
        return im

    def _point_items(self):
        if not hasattr(self, "_items"):
            self._items = self.P.label_points()
        return self._items

    def scene_mountain(self, t, sec):
        P, sp = self.P, self.P.spec
        u = _clock(t, 0.0, sec)
        cam = mix_camera(self.cam_wide, self.cam_main, u)
        v = self.view(P.T, cam, "main" if u >= 1.0 else None)
        img = v.drape(self.tex("mountain"), self.ground, haze=0.3, haze_colour=self.bg)
        ez = f"{P.summit_z:,.0f} m"
        sub = f"{sp.box_km[0]:g} km by {sp.box_km[1]:g} km of the Copernicus 30-m elevation model"
        im = self.dress(img, f"{sp.name}, {ez}", sub, P.credits("dem", "osm"), chip=self.chip(P.T))
        self.labels(im, v, self._point_items(), alpha=_clock(t, 0.7, 1.5), avoid=[self._title_box()])
        return im

    def _title_box(self):
        k = min(self.size[0] / 1920.0, self.size[1] / 1080.0) if self.size[0] >= self.size[1] else self.size[0] / 1080.0
        return (0, 0, 1130 * k, 210 * k)

    def scene_storm(self, t, sec):
        P, sp = self.P, self.P.spec
        v = self.view(P.T, self.cam_main, "main")
        ser = P.series
        tot = P.snow_totals()
        f = _clock(t, 0.8, sec - 1.6)
        x = f * (tot.shape[0] - 1)
        i = int(np.floor(x))
        cur = tot[i].astype(np.float32) + (tot[min(i + 1, tot.shape[0] - 1)].astype(np.float32) - tot[i]) * (x - i)
        hi = self.snow_hi
        tex = P.overlay(self.tex("mountain_grey"), cur, P.snow_stops(), hi * 0.04, hi, alpha_hi=0.74, shade=P.shade()) if f > 0 else self.tex("mountain_grey")
        tex = D.fade(self.tex("mountain"), tex, _clock(t, 0.0, 0.8))
        img = v.drape(tex, self.ground, haze=0.3, haze_colour=self.bg)
        im = self.dress(img, "Snow adding up on the mountain", "An estimate: model precipitation, counted as snow where the air is at or below 1 °C",
                        P.credits("dem", "gfs", "osm"), chip=self.chip(P.T))
        items = [it for it in self._point_items() if it["kind"] in ("summit", "point")]
        self.labels(im, v, items, avoid=[self._title_box(), self._chart_box()])
        self._chart(im, x, f)
        return im

    @property
    def snow_hi(self) -> float:
        if not hasattr(self, "_snow_hi"):
            self._snow_hi = float(max(np.ceil(np.percentile(self.P.snow_totals()[-1].astype(np.float32), 99.5) / 50.0) * 50.0, 50.0))
        return self._snow_hi

    def _chart_box(self):
        w, h = self.size
        k = min(w / 1920.0, h / 1080.0) if w >= h else w / 1080.0
        return (w - 700 * k, h - 560 * k, w - 24 * k, h - 70 * k)

    def _chart(self, im, x: float, f: float, static: bool = False, k: float | None = None):
        """The panel of the storm scene: the clock, the colour bar and the 3-hourly bars of snow and rain at the point."""
        P, sp = self.P, self.P.spec
        pen = D.Pen(im, self.th, k=k)
        k = pen.k
        ser = P.series
        x0, y0, x1, y1 = self._chart_box()
        pen.panel((x0, y0, x1, y1), self.th.bg, 0.9)
        pen.text(x0 + 24 * k, y0 + 18 * k, self._when(x) if not static else f"{nice_day(sp.days[0], False)} to {nice_day(sp.days[1])}", 25, "num", self.th.ink)
        pen.colourbar(x0 + 24 * k, y0 + 96 * k, x1 - x0 - 48 * k, P.snow_stops(), 0, self.snow_hi, [0, self.snow_hi / 2, self.snow_hi],
                      "estimated new snow, mm of water", size=18)
        nb = ser["precip"].size // 3
        snow3 = ser["snow"][: nb * 3].reshape(nb, 3).sum(axis=1)
        rain3 = ser["rain"][: nb * 3].reshape(nb, 3).sum(axis=1)
        run = np.cumsum(snow3 + rain3)
        ticks = []
        for j in range(nb):
            d = P.local(ser["time"][j * 3])
            if d.hour < 3:
                ticks.append((j + (0 - d.hour) / 3.0, f"{d.day} {d.strftime('%b')}"))
        where = sp.point_label or sp.name
        kind = sp.chart if sp.chart in ("timeline", "area_stack") else "bars"
        if kind != "bars":
            self._kit_chart(im, kind, (x0 + 24 * k, y0 + 170 * k, x1 - 24 * k, y1 - 50 * k), snow3, rain3, (x / 3.0 + (1 if f >= 1 else 0)) / nb,
                            f"At {where} ({ser['z']:,.0f} m)", ticks, k)
        else:
            D.bars(pen, (x0 + 70 * k, y0 + 216 * k, x1 - 30 * k, y1 - 84 * k), snow3, rain3, upto=x / 3.0 + (1 if f >= 1 else 0),
                   colours=("#2f7fc1", T.mix(self.th.muted, self.th.bg, 0.35)), title=f"At {where} ({ser['z']:,.0f} m): mm of water per 3 hours", unit="",
                   xticks=ticks[:: max(1, len(ticks) // 6)], size=18)
        done = float(np.interp(x, np.arange(ser["precip"].size), np.cumsum(ser["precip"])))
        pen.text(x0 + 24 * k, y1 - 14 * k, f"{'total' if static else 'so far'} {done:,.0f} mm", 21, "num", self.th.ink, "ls")
        kx = x0 + 250 * k
        for col, word in ((("#2f7fc1", "snow"), (T.mix(self.th.muted, self.th.bg, 0.35), "rain")) if kind == "bars" else ()):
            pen.d.rectangle((kx, y1 - 30 * k, kx + 18 * k, y1 - 16 * k), fill=D.rgb(col) + (255,))
            pen.text(kx + 24 * k, y1 - 14 * k, word, 18, "body", self.th.muted, "ls")
            kx += 96 * k
        pen.text(x1 - 24 * k, y1 - 14 * k, "model cell: about 27 km", 16, "body", self.th.muted, "rs")

    def _kit_chart(self, im, kind, box, snow3, rain3, t, title, ticks, k):
        """A chart of the look kit (``gismaps.look.charts``) in the storm panel: the running total as a line with a
        playhead ("timeline"), or snow and rain as stacked areas ("area_stack"). ``t`` = the share already drawn."""
        import io

        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        from ..look import charts as CH

        x0, y0, x1, y1 = (int(v) for v in box)
        w, h = max(x1 - x0, 40), max(y1 - y0, 40)
        fig = plt.figure(figsize=(w / 100.0, h / 100.0), dpi=100)
        fig.patch.set_alpha(0.0)
        ax = fig.add_axes([0.1, 0.2, 0.86, 0.62])
        ax.patch.set_alpha(0.0)
        x = (np.arange(len(snow3), dtype=float) + 1.0) / 8.0     # days since the start of the weather (eight 3-hour steps a day)
        xt = list(range(1, int(x[-1]) + 1))
        t = float(np.clip(t, 0.02, 1.0))
        if kind == "timeline":
            CH.timeline(ax, x, np.cumsum(np.asarray(snow3) + np.asarray(rain3)), self.th, t=t, title=title + ": mm of water so far", size=15 * k,
                        xticks=xt, xfmt="day {:.0f}", yfmt="{:.0f}")
        else:
            CH.area_stack(ax, x, np.vstack([snow3, rain3]), ["snow", "rain"], self.th, t=t, title=title + ": mm per 3 hours", size=15 * k,
                          xticks=xt, xfmt="day {:.0f}", yfmt="{:.0f}")
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=100, transparent=True)
        plt.close(fig)
        buf.seek(0)
        pic = Image.open(buf).convert("RGBA").resize((w, h))
        im.alpha_composite(pic, (x0, y0))

    def scene_slope(self, t, sec):
        P, sp = self.P, self.P.spec
        move = _clock(t, 2.0, 4.2) if sp.point else 0.0
        cam = mix_camera(self.cam_main, self.cam_close, move)
        v = self.view(P.T, cam, "main" if move <= 0 else "close" if move >= 1 else None)
        tex = D.fade(self.tex("mountain_fine"), self.tex("slope"), _clock(t, 0.2, 1.4))
        img = v.drape(tex, self.ground, haze=0.25, haze_colour=self.bg)
        im = self.dress(img, "Where slab avalanches can start: 30° to 45°",
                        f"{P.band_share * 100:.0f}% of this box is that steep. The map shows where release is possible, not where it happened.",
                        P.credits("dem", "osm"), chip=self.chip(P.T))
        pen = D.Pen(im, self.th)
        k, (w, h) = pen.k, self.size
        kx0, ky0 = w - 330 * k, (44 * k - 16 * k if w >= h else 250 * k)
        pen.panel((kx0, ky0, w - 24 * k, ky0 + 150 * k), self.th.bg, 0.88)
        pen.text(kx0 + 20 * k, ky0 + 14 * k, "slope angle", 19, "bold", self.th.ink)
        pen.key(kx0 + 20 * k, ky0 + 48 * k, [(c, f"{lo:.0f}° to {hi:.0f}°") for lo, hi, c in P.slope_classes()], size=19, gap=31)
        avoid = [self._title_box(), (kx0, ky0, w, ky0 + 150 * k)]
        L = P.line
        if L is not None and move >= 1.0:
            g = _clock(t, 4.3, sec - 1.4)                         # the line draws from its start to its end
            a = float(np.clip((t - 4.2) / 0.5, 0, 1))
            pts = L["path"]
            n = max(2, int(round(g * (len(pts) - 1))) + 1)
            lat = P.T.lat[0] + (P.T.lat[-1] - P.T.lat[0]) * pts[:n, 0] / (P.T.shape[0] - 1)
            lon = P.T.lon[0] + (P.T.lon[-1] - P.T.lon[0]) * pts[:n, 1] / (P.T.shape[1] - 1)
            px, py, seen = v.place(lat, lon, lift=12.0)
            xy = list(zip(px, py))
            if g > 0 and len(xy) > 1:
                pen.line(xy, self.th.bg, 12.0, 0.95)
                pen.line(xy, self.th.ink, 6.0, 1.0)
                pen.ring(xy[-1][0], xy[-1][1], 8, self.th.ink, 3.0, fill=self.th.bg)
            pen.ring(float(px[0]), float(py[0]), 10, self.th.ink, 3.0, fill="#f2c14e", alpha=a)
            nx0, ny0 = 44 * k - 20 * k, h - 300 * k
            pen.panel((nx0, ny0, nx0 + 640 * k, ny0 + 150 * k), self.th.bg, 0.92 * a, outline=self.th.muted if a >= 1 else None)
            pen.text(nx0 + 20 * k, ny0 + 14 * k, "ILLUSTRATION, NOT AN OBSERVATION", 18, "bold", self.th.accent, alpha=a)
            pen.para(nx0 + 20 * k, ny0 + 44 * k, f"The line is the steepest way down from one {L['start_slope']:.0f}° slope above the camp, worked out "
                     f"from the elevation model: {L['drop']:,.0f} m of fall over {L['length']:,.0f} m. Reports do not say where the avalanche released.",
                     18, 600 * k, colour=self.th.ink, gap=1.3, alpha=a)
            avoid.append((nx0, ny0, nx0 + 640 * k, ny0 + 150 * k))
        items = [it for it in self._point_items() if it["kind"] in ("summit", "point")]
        self.labels(im, v, items, avoid=avoid)
        return im

    def scene_satellite(self, t, sec):
        P, sp = self.P, self.P.spec
        v = self.view(P.T, self.cam_main, "main")
        if "sat" not in self._tex:
            self._tex["sat"] = (v.drape(self.tex("before"), self.ground), v.drape(self.tex("after"), self.ground))
        before, after = self._tex["sat"]
        w, h = self.size
        # the swipe line: right -> left -> right -> middle, slow full sweeps
        s = t / sec
        hold = min(0.3, max(0.10, 0.6 / max(sec, 1e-6)))         # the rest in the middle at the end: >= 0.6 s of any clip
        m = (1.0 - hold) / 0.9
        keys = [(0.0, 0.97), (0.10 * m, 0.97), (0.40 * m, 0.03), (0.70 * m, 0.97), (0.90 * m, 0.5), (1.0, 0.5)]
        pos = 0.5
        for (a0, p0), (a1, p1) in zip(keys[:-1], keys[1:]):
            if a0 <= s <= a1:
                pos = p0 + (p1 - p0) * ease((s - a0) / max(a1 - a0, 1e-6))
        if s >= 1.0 - hold + 1e-9:                               # the last >= 0.6 s: the line rests in the middle
            assert abs(pos - 0.5) < 1e-6, f"the swipe did not finish in the middle (at {pos:.3f} of the width)"
        cut = int(round(pos * w))
        img = after.copy()
        img[:, :cut] = before[:, :cut]
        s2 = P.s2
        db, da = S.text(s2["date_before"]), S.text(s2["date_after"])
        im = self.dress(img, "Before and after, from Sentinel-2",
                        f"Snow on {float(s2['snow_before']) * 100:.0f}% of the clear ground on {nice_day(db, False)}, {float(s2['snow_after']) * 100:.0f}% on {nice_day(da)}",
                        P.credits("s2", "dem", "osm"), chip=self.chip(P.T))
        pen = D.Pen(im, self.th)
        k = pen.k
        top, bot = 230 * k, self._credit_top
        pen.line([(cut, top), (cut, bot)], self.th.bg, 7.0, 0.95)
        pen.line([(cut, top), (cut, bot)], self.th.ink, 2.5, 1.0)
        ya = top + 26 * k
        if cut > 330 * k:
            pen.panel((cut - 316 * k, ya - 22 * k, cut - 16 * k, ya + 22 * k), self.th.bg, 0.9, radius=10)
            pen.text(cut - 32 * k, ya, f"before · {nice_day(db)}", 21, "bold", self.th.ink, "rm")
        if cut < w - 330 * k:
            pen.panel((cut + 16 * k, ya - 22 * k, cut + 316 * k, ya + 22 * k), self.th.bg, 0.9, radius=10)
            pen.text(cut + 32 * k, ya, f"after · {nice_day(da)}", 21, "bold", self.th.ink, "lm")
        items = [it for it in self._point_items() if it["kind"] in ("summit", "point")]
        self.labels(im, v, items, avoid=[self._title_box(), (cut - 320 * k, top, cut + 320 * k, ya + 30 * k)])
        return im

    def scene_close(self, t, sec):
        P, sp = self.P, self.P.spec
        w, h = self.size
        if "close_bg" not in self._tex:
            v = self.view(P.T, self.cam_main, "main")
            base = v.drape(self.tex("mountain"), self.ground, haze=0.3, haze_colour=self.bg)
            soft = D.blur(base, 7 * self.size[1] / 1080.0).astype(np.float32)
            self._tex["close_bg"] = (soft * 0.42 + np.asarray(self.bg, np.float32) * 0.58).astype(np.uint8)
        facts = sp.facts or {}
        creds = P.credits("dem", "s2", "gfs", "osm", "borders")
        im = self.dress(self._tex["close_bg"], None, None, creds)
        pen = D.Pen(im, self.th)
        k = pen.k
        x = 150 * k if w >= h else 60 * k
        width = w - 2 * x
        y = 150 * k if w >= h else 200 * k
        pen.text(x, y, f"{sp.name} · {P.country}".upper(), 20, "bold", self.th.accent)
        y += 40 * k
        head = facts.get("headline") or f"{sp.name}, {nice_day(sp.event_day)}"
        for ln in pen.wrap(head, 50, width, "title"):
            pen.text(x, y, ln, 50, "title", self.th.ink)
            y += 64 * k
        y += 14 * k
        lines = facts.get("lines") or [f"{sp.box_km[0]:g} km by {sp.box_km[1]:g} km around {sp.name}; summit {P.summit_z:,.0f} m.",
                                       f"{P.band_share * 100:.0f}% of the box lies between 30° and 45°."]
        show = _clock(t, 0.2, 1.4)
        for j, ln in enumerate(lines):
            a = float(np.clip(show * len(lines) - j, 0, 1))
            if a <= 0:
                break
            pen.d.ellipse((x, y + 15 * k, x + 9 * k, y + 24 * k), fill=D.rgb(self.th.accent) + (int(255 * a),))
            y = pen.para(x + 26 * k, y, ln, 30, width - 26 * k, colour=self.th.ink, alpha=a, gap=1.34) + 12 * k
        y += 10 * k
        if facts.get("remembrance"):
            a = _clock(t, 1.6, 2.6)
            y = pen.para(x, y + 6 * k, facts["remembrance"], 36, width, role="title", colour=self.th.ink, alpha=a, gap=1.3) + 14 * k
        if facts.get("sources"):
            a = _clock(t, 1.2, 2.0)
            pen.para(x, y + 6 * k, "Sources: " + "; ".join(facts["sources"]) + ".", 18, width, colour=self.th.muted, alpha=a, gap=1.32)
        return im

    def _ground_for(self, size):
        """The ground behind the terrain at ``size`` (w, h): the theme's colour, or its ground picture made at exactly that
        size (a poster still is larger than the film's frames, so the picture is made again for it), always RGB."""
        if not self.P.spec.background:
            return self.bg
        g = getattr(self, "ground", None)
        if isinstance(g, np.ndarray) and g.shape[:2] == (int(size[1]), int(size[0])):
            return g
        g = np.asarray(T.background(self.th, int(size[0]), int(size[1])))
        if g.ndim == 2:
            g = g[..., None]
        if g.shape[2] < 3:
            g = np.repeat(g[..., :1], 3, axis=2)
        g = g[..., :3]
        return (np.clip(g, 0, 1) * 255).astype(np.uint8) if g.dtype != np.uint8 else g

    # ------------------------------------------------------------------------------------------- stills
    def still(self, layer: str, cam: Camera | None = None, labels: bool = True, size=None) -> np.ndarray:
        """One 3-D picture of the mountain with a layer on it, without titles: for the poster and the layer page.

        layer  "terrain", "slope", "snow" (the storm's estimated total), "before", "after"
        """
        P = self.P
        old = self.size
        if size:
            self.size = (int(size[0]), int(size[1]))
        v = render(P.T, cam or self.cam_main, self.size, self.ss)
        if layer == "snow":
            tex = P.overlay(self.tex("mountain_grey"), P.snow_totals()[-1].astype(np.float32), P.snow_stops(), self.snow_hi * 0.04, self.snow_hi, alpha_hi=0.74, shade=P.shade())
        else:
            tex = self.tex({"terrain": "mountain"}.get(layer, layer))
        img = v.drape(tex, self._ground_for(self.size), haze=0.0 if layer in ("before", "after") else 0.3, haze_colour=self.bg)
        if labels:
            im = D.to_image(img)
            self._credit_top = self.size[1]
            self.labels(im, v, self._point_items())
            img = D.to_array(im)
        self.size = old
        return img
