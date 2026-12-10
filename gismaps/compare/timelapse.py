"""gismaps.compare.timelapse: a year-by-year animation of a series of maps (the film of a small-multiples poster).

One large map shows each year in turn. When a new year comes in, the cells that changed since the year before flash
(a bright ring colour) and then settle into their new colour; the panel beside the map (big year label, an area
counter, a chart that draws itself) is drawn by the caller's ``panel(fr, info)`` with ``info["kind"] == "timelapse"``,
``info["year_index"]`` and ``info["t"]`` (0..1 through the change into that year).

    from gismaps import compare as C
    C.timelapse_film(st, layers, "out/x_timelapse.mp4", changed=[None, m1, m2, ...], panel=draw, gif="out/x_timelapse.gif")

Every clip ends on the last year and holds it at least 0.5 s, however short ``seconds`` is.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from ..look import mapkit as MK
from ..look import themes as T
from .stage import Stage, chip


def plan(n: int, fps: int, per_year: float = 1.6, first_hold: float = 1.0, end_hold: float = 1.5, seconds: float | None = None) -> list[tuple]:
    """(year_index, t) per frame: hold the first year, then for each next year a flash-and-settle (t 0..1) and a hold."""
    if seconds is not None:
        total = first_hold + (n - 1) * per_year + end_hold
        k = max(0.05, float(seconds)) / total
        first_hold, per_year, end_hold = first_hold * k, per_year * k, max(0.5, end_hold * k)
    out = [(0, 1.0)] * max(1, int(round(first_hold * fps)))
    for y in range(1, n):
        nt = max(3, int(round(per_year * 0.62 * fps)))
        out += [(y, (i + 1) / nt) for i in range(nt)]
        out += [(y, 1.0)] * max(1, int(round(per_year * 0.38 * fps)))
    out += [(n - 1, 1.0)] * max(int(math.ceil(0.5 * fps)), int(round(end_hold * fps)))
    return out


def _mask_px(mask, w: int, h: int) -> np.ndarray:
    from PIL import Image

    m = Image.fromarray((np.asarray(mask, bool) * 255).astype("uint8"))
    return np.asarray(m.resize((w, h), Image.NEAREST), "float32")[..., None] / 255.0


def timelapse_film(st: Stage, layers, path, changed=None, panel=None, fps: int | None = None, per_year: float = 1.6, first_hold: float = 1.0,
                   end_hold: float = 1.5, seconds: float | None = None, flash: str | None = None, gif=None, crf: int | None = None, log=print) -> dict:
    """The year-by-year film of ``layers`` (one per year). ``changed[k]`` (bool grid) = cells that changed into year k
    (None = no flash). Returns dict(video, gif, seconds, frames)."""
    layers = list(layers)
    if len(layers) < 2:
        raise ValueError("a time-lapse needs at least two pictures")
    fps = fps or (15 if st.scale < 0.75 else 30)
    lay = st.layout("single")
    rect = st.fit(lay["maps"], 1)[0]
    opts = [dict(north_drop=62, chips=("tl",))]
    page0, _ = st.static([rect], opts)
    x, y, w, h = st.px(rect)
    flash_rgb = np.asarray(T.rgb(flash or ("#fff3a0" if st.th.mood == "dark" else "#ffe14d")), "float32") * 255
    maps, chips = {}, {}

    def year_map(k):
        if k not in maps:
            pg = st.compose([layers[k].picture], [rect], opts)
            fr = st.frame_on(pg)
            bx0, by0, bx1, by1 = chip(fr, rect, layers[k].label, "tl", size=34)
            chips[k] = (int(by0 * st.scale) - y - 2, int(by1 * st.scale) - y + 3, int(bx0 * st.scale) - x - 2, int(bx1 * st.scale) - x + 3)
            maps[k] = fr.image()[y:y + h, x:x + w].astype("float32")
            fr.close()
        return maps[k]

    masks = {}
    P = plan(len(layers), fps, per_year, first_hold, end_hold, seconds)
    assert P[-1] == (len(layers) - 1, 1.0) and sum(1 for p in reversed(P) if p == P[-1]) >= 0.5 * fps - 1e-9, "the time-lapse did not end on the last year"
    H, W = page0.shape[:2]
    out = MK.Film(path, (W, H), fps=fps, crf=crf or (22 if st.scale < 0.75 else 19))
    cache = {}
    for k, t in P:
        key = (k, round(t, 3))
        if key not in cache:
            cur = year_map(k)
            if k > 0 and t < 1.0:
                prev = year_map(k - 1)
                if changed is not None and changed[k] is not None:
                    if k not in masks:
                        masks[k] = _mask_px(changed[k], w, h)
                    m = masks[k]
                    a = math.sin(math.pi * min(1.0, t / 0.55)) if t < 0.55 else 0.0          # flash up and down
                    s = min(1.0, t / 0.55)                                                    # changed cells take the new colour
                    reg = prev * (1 - m * s) + cur * (m * s)
                    reg = reg * (1 - m * a * 0.85) + flash_rgb * (m * a * 0.85)
                    reg = reg * (1 - (1 - m) * min(1.0, t * 1.5)) + cur * ((1 - m) * min(1.0, t * 1.5))
                else:
                    reg = prev * (1 - t) + cur * t
            else:
                reg = cur
            if k > 0 and t < 1.0:                     # the year chip switches with the label, on the first frame of the year
                for kk in (k - 1, k):
                    r0, r1, c0, c1 = chips[kk]
                    r0, c0 = max(0, r0), max(0, c0)
                    reg[r0:r1, c0:c1] = cur[r0:r1, c0:c1]
            img = page0.copy()
            img[y:y + h, x:x + w] = np.clip(reg, 0, 255).astype("uint8")
            if panel:
                fr = st.frame_on(img)
                panel(fr, dict(kind="timelapse", year_index=k, t=t, left=k, right=k, rects=dict(lay, maps=rect), layers=layers))
                img = fr.image()
                fr.close()
            if len(cache) > 6:
                cache.clear()
            cache[key] = img
        out.add(cache[key])
    out.close()
    res = dict(video=Path(path), seconds=round(out.seconds, 2), frames=out.n, fps=fps, size=(W, H))
    log(f"time-lapse film: {path} ({out.seconds:.1f} s, {W} x {H}, {len(layers)} years)")
    if gif:
        res["gif"] = MK.gif_from(path, gif)
    return res
