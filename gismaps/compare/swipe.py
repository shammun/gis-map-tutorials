"""gismaps.compare.swipe: the slider film and the slider poster.

A line stands on the map: left of it is one picture (before), right of it the other (after). In the film the line
starts at the right edge (all "before"), sweeps slowly to the left (all "after"), back to the right, and stops in the
middle; each side carries its date in a chip at the top of its half. With a series of pictures (one per year) the line
first steps through them, one sweep per year, back and forth, so that each new year slides in over the one before;
then it compares the first and the last year with the full right -> left -> right -> middle motion.

Every frame is put together with numpy from pictures that are drawn once (each picture with its chip on the left
and on the right side, the page with its panel once per pair of years), so a 25 s film at 1920 x 1080 takes a minute
or two.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..look import mapkit as MK
from ..look import themes as T
from .stage import Stage, chip


@dataclass
class Layer:
    """One picture of the grid and its words.

    picture : float RGB (rows, cols, 3) in 0..1 or uint8, one value per grid cell
    label : the words in its chip ("2017", "Before · 3 Jun 2022")
    note : a longer line for panels (optional); extra : anything the panel function wants (e.g. its numbers)
    """

    picture: np.ndarray
    label: str
    note: str | None = None
    extra: dict = field(default_factory=dict)


def ease(v: float) -> float:
    v = min(1.0, max(0.0, v))
    return 0.5 - 0.5 * math.cos(math.pi * v)


def swipe_path(u: float) -> float:
    """Where the line stands (0 = left edge, 1 = right edge) at time ``u`` from 0 to 1: it starts at the right, sweeps
    slowly to the left, back to the right, and ends in the middle (eased; the collection's swipe motion)."""
    if u < 0.38:
        return 1.0 - ease(u / 0.38)
    if u < 0.76:
        return ease((u - 0.38) / 0.38)
    return 1.0 - 0.5 * ease((u - 0.76) / 0.24)


def sweep_frames(ns: int) -> list[float]:
    """The line's place on each of ``ns`` frames of the full sweep, with frames exactly at both edges and at the end
    (right edge -> left edge -> right edge -> middle), however short the clip."""
    n1 = max(2, int(round(0.38 * ns)))
    n2 = max(2, int(round(0.38 * ns)))
    n3 = max(2, ns - n1 - n2)
    seg1 = [1.0 - ease(i / (n1 - 1)) for i in range(n1)]
    seg2 = [ease(i / (n2 - 1)) for i in range(1, n2)]
    seg3 = [1.0 - 0.5 * ease(i / (n3 - 1)) for i in range(1, n3)]
    return seg1 + seg2 + seg3


TILT = math.radians(12.0)


def _cut_mask(w: int, h: int, u: float, divider: str):
    """Boolean mask (h, w): True = left picture. ``u`` 0..1 is the line's place; diagonal lines lean by 12 degrees."""
    X = np.arange(w)[None, :]
    if divider == "diagonal":
        pad = h / 2 * math.tan(TILT)
        cut = -pad + u * (w + 2 * pad)
        Y = np.arange(h)[:, None] - h / 2
        return X < cut - Y * math.tan(TILT), cut
    cut = u * w
    return np.broadcast_to(X < cut, (h, w)), cut


def _line(img, w: int, h: int, cut: float, divider: str, colour, width: float):
    """Draw the line on the map part of a frame (in place)."""
    c = np.asarray(T.rgb(colour)) * 255
    if divider == "diagonal":
        Y = np.arange(h)[:, None] - h / 2
        X = np.arange(w)[None, :]
        d = np.abs(X - (cut - Y * math.tan(TILT))) * math.cos(TILT)
        a = np.clip(width / 2 + 0.5 - d, 0, 1)[..., None]
        img[:] = img * (1 - a) + c * a
    else:
        x0, x1 = int(round(cut - width / 2)), int(round(cut + width / 2))
        x0, x1 = max(0, x0), min(w, max(x1, x0 + 1))
        if x1 > 0 and x0 < w:
            img[:, x0:x1] = c


def _knob(scale: float, th) -> np.ndarray:
    """The round handle of the line (RGBA uint8) with two small arrows, in the theme's accent."""
    from PIL import Image, ImageDraw

    R = int(round(24 * scale))
    S = 2 * R + 4
    im = Image.new("RGBA", (S * 4, S * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    acc = tuple(int(v * 255) for v in T.rgb(th.accent))
    ring = (255, 255, 255, 255) if th.mood == "dark" else tuple(int(v * 255) for v in T.rgb(th.bg)) + (255,)
    c = S * 2
    d.ellipse([c - 4 * R - 6, c - 4 * R - 6, c + 4 * R + 6, c + 4 * R + 6], fill=ring)
    d.ellipse([c - 4 * R, c - 4 * R, c + 4 * R, c + 4 * R], fill=acc + (255,))
    a = 4 * R * 0.42
    for sgn in (-1, 1):
        tip = c + sgn * 4 * R * 0.72
        d.polygon([(tip, c), (tip - sgn * a, c - a * 0.9), (tip - sgn * a, c + a * 0.9)], fill=ring)
    return np.asarray(im.resize((S, S), Image.LANCZOS))


def _paste(img, sprite, cx: float, cy: float):
    sh, sw = sprite.shape[:2]
    x0, y0 = int(round(cx - sw / 2)), int(round(cy - sh / 2))
    H, W = img.shape[:2]
    a0, b0 = max(0, x0), max(0, y0)
    a1, b1 = min(W, x0 + sw), min(H, y0 + sh)
    if a1 <= a0 or b1 <= b0:
        return
    sp = sprite[b0 - y0:b1 - y0, a0 - x0:a1 - x0].astype("float32")
    al = sp[..., 3:4] / 255.0
    img[b0:b1, a0:a1] = img[b0:b1, a0:a1] * (1 - al) + sp[..., :3] * al


class _Pages:
    """The pictures a slider is put together from, drawn once each."""

    def __init__(self, st: Stage, layers, panel, kind: str, chips: bool = True, chip_size: float = 25):
        self.st, self.layers, self.panel, self.kind, self.chips = st, list(layers), panel, kind, chips
        lay = st.layout("single")
        self.lay = lay
        self.rect = st.fit(lay["maps"], 1)[0]
        self.opts = [dict(north_drop=62 if chips else 0, chips=("tl", "tr") if chips else ())]
        self.page, _ = st.static([self.rect], self.opts)
        self.x, self.y, self.w, self.h = st.px(self.rect)
        self.chip_size = chip_size
        self._maps, self._panels, self.chip_w = {}, {}, {}

    def map(self, i: int, side: str, with_chip: bool = True) -> np.ndarray:
        """Layer i in the map rectangle, with its chip on ``side`` ("l" or "r") or without, as float RGB of output pixels.
        The width the chip takes from its edge (output pixels) is kept in ``self.chip_w[(i, side)]``."""
        key = (i, side, with_chip)
        if key not in self._maps:
            st, x, y, w, h = self.st, self.x, self.y, self.w, self.h
            page = st.compose([self.layers[i].picture], [self.rect], self.opts)
            if self.chips and with_chip:
                fr = st.frame_on(page)
                bx0, _by0, bx1, _by1 = chip(fr, self.rect, self.layers[i].label, "t" + side, size=self.chip_size)
                rx = self.rect[0]
                self.chip_w[(i, side)] = ((bx1 - rx) if side == "l" else (rx + self.rect[2] - bx0)) * st.scale
                page = fr.image()
                fr.close()
            self._maps[key] = page[y:y + h, x:x + w].astype("float32")
        return self._maps[key]

    def _with_chip(self, i: int, side: str, room: float) -> np.ndarray:
        """The map with its chip faded by the room its side has: full when the side is wider than the chip (+ 24 px),
        gone when narrower than the chip; so a chip is never cut by the line."""
        full = self.map(i, side, True)
        if not self.chips:
            return full
        cw = self.chip_w.get((i, side), 0.0)
        a = float(np.clip((room - cw) / (24.0 * self.st.scale + 1e-6), 0.0, 1.0))
        if a >= 1.0:
            return full
        bare = self.map(i, side, False)
        return bare if a <= 0.0 else bare * (1 - a) + full * a

    def panel_page(self, a: int, b: int) -> np.ndarray:
        """The page (everything outside the map) for the pair (a on the left, b on the right)."""
        key = (a, b)
        if key not in self._panels:
            if self.panel is None:
                self._panels[key] = self.page
            else:
                fr = self.st.frame_on(self.page)
                self.panel(fr, dict(kind=self.kind, left=a, right=b, rects=dict(self.lay, maps=self.rect), layers=self.layers))
                self._panels[key] = fr.image()
                fr.close()
        return self._panels[key]

    def frame(self, a: int, b: int, u: float, divider: str, knob: np.ndarray, line_colour, line_w: float) -> np.ndarray:
        out = self.panel_page(a, b).copy()
        m, cut = _cut_mask(self.w, self.h, u, divider)
        top = cut + (self.h / 2) * math.tan(TILT) if divider == "diagonal" else cut      # where the line crosses the chips' row
        L, R = self._with_chip(a, "l", top), self._with_chip(b, "r", self.w - top)
        reg = np.where(m[..., None], L, R)
        if 0.0 < u < 1.0 or divider == "diagonal":
            _line(reg, self.w, self.h, cut, divider, line_colour, line_w)
            if -knob.shape[1] < cut < self.w + knob.shape[1]:
                _paste(reg, knob, cut, self.h / 2)
        out[self.y:self.y + self.h, self.x:self.x + self.w] = np.clip(reg, 0, 255).astype("uint8")
        return out


def timeline(n: int, fps: int, hold: float = 1.0, sweep: float | None = None, step_seconds: float = 1.4, step_hold: float = 0.45,
             end_hold: float = 2.0, max_seconds: float = 30.0, fade: float = 0.6, total: float | None = None) -> list[tuple]:
    """The film's plan: a list of (left, right, u) per frame, or ("fade", frame_a, frame_b, w) for a cross-fade.

    Two pictures: hold, then the full right -> left -> right -> middle sweep (``sweep`` seconds, default 9 s).
    More: a sweep per step (back and forth), then a fade to the first year and the full sweep first vs last."""
    plan = []
    sweep = sweep or (9.0 if n <= 2 else 8.0)
    if total is not None:                         # a clip of a given length: every part shrinks or grows together, so the
        total = max(1.5, float(total))            # sweep always completes and the end still holds at least 0.5 s
        steps = (n - 1) * (step_seconds + step_hold) + fade if n > 2 else 0.0
        k = total / (hold + steps + sweep + end_hold)
        hold, sweep, step_seconds, step_hold, fade = hold * k, sweep * k, step_seconds * k, step_hold * k, fade * k
        end_hold = max(0.5, end_hold * k)
        if hold + steps * k + sweep + end_hold > total + 1e-6:
            sweep = max(0.4, total - end_hold - hold - steps * k)
        max_seconds = 1e9
    if n > 2:
        fixed = hold + fade + sweep + end_hold
        per = step_seconds + step_hold
        if fixed + (n - 1) * per > max_seconds:
            k = max(0.35, (max_seconds - fixed) / ((n - 1) * per))
            step_seconds, step_hold = step_seconds * k, step_hold * k
    plan += [(0, 1 if n > 1 else 0, 1.0)] * int(round(hold * fps))
    if n > 2:
        cur = 0
        for k in range(1, n):
            nn = max(2, int(round(step_seconds * fps)))
            if k % 2 == 1:                      # the new year comes in from the right: line right -> left
                a, b = cur, k
                us = [1.0 - ease(i / (nn - 1)) for i in range(nn)]
                end = 0.0
            else:                               # from the left: line left -> right
                a, b = k, cur
                us = [ease(i / (nn - 1)) for i in range(nn)]
                end = 1.0
            plan += [(a, b, u) for u in us]
            plan += [(a, b, end)] * int(round(step_hold * fps))
            cur = k
        last = plan[-1]
        nf = max(2, int(round(fade * fps)))
        plan += [("fade", last, (0, n - 1, 1.0), (i + 1) / nf) for i in range(nf)]
    ns = max(6, int(round(sweep * fps)))
    a, b = 0, n - 1
    plan += [(a, b, u) for u in sweep_frames(ns)]
    plan += [(a, b, 0.5)] * max(int(round(end_hold * fps)), int(np.ceil(0.5 * fps)))
    return plan


def slider_film(st: Stage, layers, path, panel=None, divider: str = "vertical", fps: int | None = None, hold: float = 1.0, sweep: float | None = None,
                step_seconds: float = 1.4, max_seconds: float = 30.0, end_hold: float = 2.0, crf: int | None = None, gif=None, seconds: float | None = None,
                log=print) -> dict:
    """The swipe film of ``layers`` (two: before/after; more: a series of years). Returns dict(video, gif, seconds, frames).

    ``fps`` defaults to 30 (15 when the stage is a quick half-size page). ``gif`` = a path to also write a GIF (≤ 5 MB)."""
    if divider not in ("vertical", "diagonal"):
        raise ValueError(f"divider must be \"vertical\" or \"diagonal\" (got {divider!r})")
    layers = list(layers)
    if len(layers) < 2:
        raise ValueError("a slider needs at least two pictures")
    fps = fps or (15 if st.scale < 0.75 else 30)
    P = _Pages(st, layers, panel, "film")
    knob = _knob(st.scale, st.th)
    lw = max(2.0, 3.0 * st.scale)
    line_colour = "#ffffff" if st.th.mood == "dark" else st.th.ink
    plan = timeline(len(layers), fps, hold, sweep, step_seconds, end_hold=end_hold, max_seconds=max_seconds, total=seconds)
    tail = 0
    for stp in reversed(plan):                        # the sweep must end in the middle and stay there at least 0.5 s
        if stp[0] == "fade" or abs(stp[2] - 0.5) > 1e-9:
            break
        tail += 1
    assert plan[-1][0] != "fade" and abs(plan[-1][2] - 0.5) < 1e-9 and tail >= 0.5 * fps - 1e-9, "the slider did not finish its sweep"
    assert any(stp[0] != "fade" and stp[2] <= 0.03 for stp in plan) and any(stp[0] != "fade" and stp[2] >= 0.97 for stp in plan[len(plan) // 3:]),         "the slider did not reach both edges"
    H, W = P.page.shape[:2]
    out = MK.Film(path, (W, H), fps=fps, crf=crf or (22 if st.scale < 0.75 else 19))
    cache = {}

    def make(step):
        if step in cache:
            return cache[step]
        img = P.frame(step[0], step[1], step[2], divider, knob, line_colour, lw)
        if len(cache) > 4:
            cache.clear()
        cache[step] = img
        return img

    for step in plan:
        if step[0] == "fade":
            _, fa, fb, wgt = step
            img = (make(fa).astype("float32") * (1 - wgt) + make(fb).astype("float32") * wgt).astype("uint8")
        else:
            img = make(step)
        out.add(img)
    out.close()
    res = dict(video=Path(path), seconds=round(out.seconds, 2), frames=out.n, fps=fps, size=(W, H))
    log(f"slider film: {path} ({out.seconds:.1f} s, {W} x {H}, {len(layers)} pictures)")
    if gif:
        res["gif"] = MK.gif_from(path, gif)
    return res


def slider_poster(st: Stage, left: Layer, right: Layer, path, pos: float = 0.5, panel=None, divider: str = "vertical", layers=None) -> Path:
    """The page of the slider with the line standing at ``pos`` (0 = left edge, 1 = right edge), a date on each side.

    ``layers`` (optional) is the whole series, handed to the panel function (``left``/``right`` are then its first
    and last items)."""
    lay = list(layers) if layers else [left, right]
    a, b = (0, len(lay) - 1) if layers else (0, 1)
    P = _Pages(st, lay, panel, "slider")
    img = P.frame(a, b, float(pos), divider, _knob(st.scale, st.th), "#ffffff" if st.th.mood == "dark" else st.th.ink, max(2.0, 3.0 * st.scale))
    from PIL import Image

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(path, optimize=True)
    return path
