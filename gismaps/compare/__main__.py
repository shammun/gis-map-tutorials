"""python -m gismaps.compare demo --out out/compare_demo [--theme nordic_light] [--full]

Draws every kind of comparison page from made-up pictures (no download), so the kit can be tried and tested on
its own: a slider film (two pictures and a series of five), the slider poster, side by side with a Sankey panel and
small multiples with a chart. The pages are stamped "ILLUSTRATIVE — synthetic data".
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from .. import credit

CLASSES = ["Water", "Trees", "Crops", "Built-up", "Bare ground"]
COLOURS = ["#419bdf", "#397d49", "#e49635", "#c51b7d", "#a59b8f"]


def synthetic(g: dict, n: int = 5, seed: int = 3) -> list[np.ndarray]:
    """Made-up class grids: a town that grows over farmland year by year, a river, a forest."""
    from scipy.ndimage import gaussian_filter

    rng = np.random.default_rng(seed)
    ny, nx = g["shape"]
    Y, X = np.mgrid[0:ny, 0:nx] / max(nx, ny)
    noise = gaussian_filter(rng.standard_normal((ny, nx)), 6)
    noise /= noise.std()
    out = []
    for k in range(n):
        c = np.full((ny, nx), 2, "int16")                                   # crops
        c[(X < 0.25) & (noise > -0.2)] = 1                                   # forest in the west
        r = np.hypot(X - 0.55, Y - 0.45)
        c[r < 0.12 + 0.05 * k + 0.03 * noise] = 3                            # the town grows
        c[np.abs(Y - 0.75 - 0.05 * np.sin(X * 9)) < 0.025] = 0               # a river
        c[(noise > 2.0) & (c == 2)] = 4
        out.append(c)
    return out


def picture(c: np.ndarray) -> np.ndarray:
    from ..look import themes as T

    pal = np.stack([T.rgb(h) for h in COLOURS])
    return pal[np.clip(c, 0, len(COLOURS) - 1)].astype("float32")


def demo(out="out/compare_demo", theme="nordic_light", fast=True, log=print) -> dict:
    from . import Layer, Stage, from_to_bars, grid, key, locate, sankey, series_chart, side_by_side, slider_film, slider_poster, small_multiples, transitions
    from .stats import areas

    out = Path(out)
    where = locate(box=(90.30, 23.65, 90.55, 23.90))
    g = grid(where["box"], max_cells=2.5e5)
    cs = synthetic(g)
    years = [2017 + 2 * k for k in range(len(cs))]
    layers = [Layer(picture(c), str(y)) for c, y in zip(cs, years)]
    A = np.array([areas(c, len(CLASSES), g) for c in cs])
    M = transitions(cs[0], cs[-1], len(CLASSES), g)
    scale = 0.5 if fast else 1.0
    credits = ["ILLUSTRATIVE — synthetic data (made-up classes to show the layout)"]

    def stage(**kw):
        return Stage(where, g, theme=theme, scale=kw.pop("scale", scale), title="A town grows (made-up example)",
                     subtitle="ILLUSTRATIVE — synthetic data. The comparison kit's pages: slider, side by side, small multiples.",
                     credits=credits, author=credit.AUTHOR, boundaries="none", cities=False, locator=True, log=log, **kw)

    def panel(fr, info):
        r = info["rects"]
        a, b = sorted((info["left"], info["right"]))
        bx, by, bw, bh = r["big"]
        d = A[b, 3] - A[a, 3]
        fr.fit_text(bx, by + 88, f"{'+' if d >= 0 else '−'}{abs(d):,.1f} km²", 92, bw, role="num", colour=fr.theme.accent)
        fr.text(bx + 2, by + 126, f"built-up, {years[a]} to {years[b]}", 21, colour=fr.theme.muted)
        if info["kind"] in ("film", "multiples"):
            series_chart(fr, r["chart"], years, A, CLASSES, COLOURS, now=years[max(a, b)], title="AREA OF EACH CLASS (km²)")
        elif info["kind"] == "pair":
            sankey(fr, r["chart"], M, CLASSES, COLOURS, left=str(years[0]), right=str(years[-1]), title="WHAT BECAME WHAT (km²)")
        else:
            from_to_bars(fr, r["chart"], A[0], A[-1], CLASSES, COLOURS, left=str(years[0]), right=str(years[-1]), title="AREA BEFORE AND AFTER")
        key(fr, r["key"], list(zip(COLOURS, CLASSES)), cols=2 if info["kind"] != "pair" else 1, size=18)

    made = {}
    st = stage()
    made["film_pair"] = slider_film(st, [layers[0], layers[-1]], out / "demo_slider_pair.mp4", panel=panel, log=log)["video"]
    made["film_series"] = slider_film(st, layers, out / "demo_slider_series.mp4", panel=panel, log=log)["video"]
    made["film_diagonal"] = slider_film(st, [layers[0], layers[-1]], out / "demo_slider_diagonal.mp4", panel=panel, divider="diagonal", sweep=5, log=log)["video"]
    made["slider_poster"] = slider_poster(st, layers[0], layers[-1], out / "demo_slider_poster.png", panel=panel)
    diff = np.where(cs[-1] != cs[0], 1.0, 0.0)
    chg = picture(cs[-1]) * diff[..., None] + 0.88 * (1 - diff[..., None])
    made["pair"] = side_by_side(st, [layers[0], layers[-1], Layer(chg.astype("float32"), "Changed cells")], out / "demo_side_by_side.png", panel=panel)
    made["multiples"] = small_multiples(st, layers, out / "demo_small_multiples.png", panel=panel)
    stp = Stage(where, g, theme=theme, orientation="portrait", scale=scale, title="A town grows (made-up example)", subtitle="ILLUSTRATIVE — synthetic data.",
                credits=credits, boundaries="none", cities=False, log=log)
    made["portrait_pair"] = side_by_side(stp, [layers[0], layers[-1]], out / "demo_side_by_side_portrait.png", panel=panel)
    for k, v in made.items():
        log(f"{k}: {v}")
    return made


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m gismaps.compare", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="every kind of page from made-up pictures")
    d.add_argument("--out", default="out/compare_demo")
    d.add_argument("--theme", default="nordic_light")
    d.add_argument("--full", action="store_true", help="full size (1920 x 1080 films) instead of the quick half size")
    a = ap.parse_args(argv)
    if a.cmd == "demo":
        demo(a.out, a.theme, fast=not a.full)


if __name__ == "__main__":
    main()
