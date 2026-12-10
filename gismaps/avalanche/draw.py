"""gismaps.avalanche.draw: the lettering and the small furniture of a frame (titles, labels with halos, credits,
colour bars, a bar chart), drawn with Pillow in the colours and fonts of a ``gismaps.look`` theme.

All sizes are given for a 1920 x 1080 frame and are multiplied by ``Pen.k`` for other sizes.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ..look import themes as T


@lru_cache(maxsize=None)
def _font_file(name: str, kind: str) -> str:
    p = T._font_path(name)                                   # a shipped open font, if the file is there
    if p is not None:
        return str(p)
    import matplotlib

    fb = {"serif": "DejaVuSerif", "mono": "DejaVuSansMono"}.get(kind, "DejaVuSans")
    bold = any(w in name for w in ("Bold", "Semi", "Black", "Display", "Fatface"))
    return str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / f"{fb}{'-Bold' if bold else ''}.ttf")


@lru_cache(maxsize=None)
def _font(file: str, px: int):
    return ImageFont.truetype(file, px)


def rgb(c) -> tuple:
    c = str(c).lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


class Pen:
    """Draws on one frame. ``Pen(image, theme)``; ``pen.k`` is the size factor (1 for a 1080-pixel-high landscape frame)."""

    def __init__(self, im: Image.Image, theme, k: float | None = None):
        self.im, self.th = im, theme
        self.w, self.h = im.size
        self.k = k if k is not None else min(self.w / 1920.0, self.h / 1080.0) if self.w >= self.h else self.w / 1080.0
        self.d = ImageDraw.Draw(im, "RGBA")

    # ------------------------------------------------------------------ lettering
    def font(self, role: str, size: float):
        th = self.th
        name = {"title": th.font_title, "body": th.font_body, "num": th.font_num, "bold": T._BOLD.get(th.font_body, th.font_body)}[role]
        return _font(_font_file(name, th.font_kind), max(8, int(round(size * self.k))))

    def width(self, s: str, size: float, role: str = "body") -> float:
        return self.d.textlength(s, font=self.font(role, size))

    def text(self, x, y, s, size=24, role="body", colour=None, anchor="la", halo=None, halo_w=3.0, alpha=1.0):
        """Text at (x, y). ``anchor`` as in Pillow ("la" left-top, "ma" middle-top, "ra" right-top, "ls" left-baseline, ...).
        ``halo`` = a colour drawn around the letters so they stay readable on a picture."""
        f = self.font(role, size)
        col = rgb(colour or self.th.ink) + (int(255 * alpha),)
        if halo is not None:
            self.d.text((x, y), s, font=f, fill=col, anchor=anchor, stroke_width=max(1, int(round(halo_w * self.k))),
                        stroke_fill=rgb(halo) + (int(235 * alpha),))
        self.d.text((x, y), s, font=f, fill=col, anchor=anchor)
        return self.d.textbbox((x, y), s, font=f, anchor=anchor)

    def wrap(self, s: str, size: float, width: float, role: str = "body") -> list[str]:
        """Break a sentence into lines no wider than ``width`` pixels."""
        lines, cur = [], ""
        for word in s.split():
            trial = (cur + " " + word).strip()
            if self.width(trial, size, role) <= width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def para(self, x, y, s, size=24, width=600, role="body", colour=None, gap=1.32, halo=None, alpha=1.0, anchor="la") -> float:
        """A wrapped paragraph; returns the y below it."""
        for line in (s if isinstance(s, (list, tuple)) else [s]):
            for ln in self.wrap(line, size, width, role):
                self.text(x, y, ln, size, role, colour, anchor, halo, alpha=alpha)
                y += size * self.k * gap
        return y

    # ------------------------------------------------------------------ shapes
    def panel(self, box, fill=None, alpha=0.86, radius=14, outline=None):
        """A soft rounded panel behind text, so that lettering never sits on a busy picture."""
        x0, y0, x1, y1 = box
        col = rgb(fill or self.th.bg) + (int(255 * alpha),)
        self.d.rounded_rectangle((x0, y0, x1, y1), radius=int(radius * self.k), fill=col,
                                 outline=(rgb(outline) + (255,)) if outline else None, width=max(1, int(1.5 * self.k)))

    def line(self, pts, colour=None, width=3.0, alpha=1.0):
        pts = [(float(x), float(y)) for x, y in pts]
        if len(pts) > 1:
            self.d.line(pts, fill=rgb(colour or self.th.ink) + (int(255 * alpha),), width=max(1, int(round(width * self.k))), joint="curve")

    def ring(self, x, y, r=14, colour=None, width=4.0, fill=None, alpha=1.0):
        r *= self.k
        self.d.ellipse((x - r, y - r, x + r, y + r), outline=rgb(colour or self.th.accent) + (int(255 * alpha),),
                       width=max(1, int(round(width * self.k))), fill=(rgb(fill) + (int(255 * alpha),)) if fill else None)

    def triangle(self, x, y, r=9, colour=None, halo=None):
        r *= self.k
        pts = [(x, y - r), (x - r * 0.9, y + r * 0.7), (x + r * 0.9, y + r * 0.7)]
        if halo:
            self.d.polygon(pts, fill=rgb(halo) + (255,), outline=rgb(halo) + (255,), width=max(2, int(4 * self.k)))
        self.d.polygon(pts, fill=rgb(colour or self.th.ink) + (255,))

    def colourbar(self, x, y, w, stops, lo, hi, ticks, label, h=14, size=19, fmt="{:g}"):
        """A horizontal colour bar with its numbers below and its label above."""
        from matplotlib.colors import LinearSegmentedColormap

        cm = LinearSegmentedColormap.from_list("bar", stops)
        strip = (cm(np.linspace(0, 1, max(2, int(w))))[:, :3] * 255).astype(np.uint8)
        hh = max(4, int(h * self.k))
        self.im.paste(Image.fromarray(np.repeat(strip[None, :, :], hh, axis=0)), (int(x), int(y)))
        self.d.rectangle((x, y, x + w, y + hh), outline=rgb(self.th.muted) + (255,), width=1)
        self.text(x, y - 8 * self.k, label, size, "body", self.th.ink, "ls")
        for t in ticks:
            tx = x + (t - lo) / (hi - lo) * w
            self.d.line([(tx, y + hh), (tx, y + hh + 5 * self.k)], fill=rgb(self.th.muted) + (255,), width=max(1, int(1.5 * self.k)))
            self.text(tx, y + hh + 7 * self.k, fmt.format(t), size * 0.9, "num", self.th.muted, "ma")

    def key(self, x, y, entries, size=20, sw=26, gap=34):
        """A legend: coloured squares with their words; returns the y below it."""
        for colour, word in entries:
            s = sw * self.k
            self.d.rounded_rectangle((x, y, x + s, y + s * 0.72), radius=int(3 * self.k), fill=rgb(colour) + (255,),
                                     outline=rgb(self.th.muted) + (255,), width=1)
            self.text(x + s + 10 * self.k, y + s * 0.36, word, size, "body", self.th.ink, "lm")
            y += gap * self.k
        return y


def to_image(a) -> Image.Image:
    return Image.fromarray(np.asarray(a)[..., :3].astype(np.uint8)).convert("RGBA")


def to_array(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("RGB"))


def blur(a: np.ndarray, radius: float) -> np.ndarray:
    return np.asarray(Image.fromarray(a).filter(ImageFilter.GaussianBlur(radius)))


def fade(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    """Cross-fade from picture ``a`` to picture ``b``: t = 0 gives a, t = 1 gives b."""
    t = float(np.clip(t, 0, 1))
    if t <= 0:
        return a
    if t >= 1:
        return b
    return (a.astype(np.float32) * (1 - t) + b.astype(np.float32) * t).astype(np.uint8)


def bars(pen: Pen, box, values, parts=None, upto: float | None = None, colours=None, ymax=None, title="", unit="", xticks=(),
         size=19, line=None, line_label="", line_max=None):
    """A small bar chart that can grow with a film's clock.

    box      (x0, y0, x1, y1) of the plot area
    values   one bar per step; ``parts`` = a second list drawn on top of the first (stacked)
    upto     how many bars are already drawn (fractions allowed: the last bar grows); None = all
    xticks   [(position in bars, text)]
    line     a running total drawn as a line on a second scale (``line_max``), with ``line_label`` at its end
    """
    th = pen.th
    x0, y0, x1, y1 = box
    n = len(values)
    tot = np.asarray(values, dtype=float) + (np.asarray(parts, dtype=float) if parts is not None else 0.0)
    ymax = ymax or max(float(tot.max()) * 1.1, 1e-6)
    upto = n if upto is None else float(upto)
    bw = (x1 - x0) / n
    c1, c2 = (colours or (th.accent2, th.muted))[:2]
    pen.d.line([(x0, y1), (x1, y1)], fill=rgb(th.muted) + (255,), width=max(1, int(1.5 * pen.k)))
    for frac in (0.5, 1.0):
        yy = y1 - (y1 - y0) * frac
        pen.d.line([(x0, yy), (x1, yy)], fill=rgb(th.graticule) + (255,), width=1)
        pen.text(x0 - 8 * pen.k, yy, f"{ymax * frac:.0f}", size * 0.85, "num", th.muted, "rm")
    for i in range(n):
        g = float(np.clip(upto - i, 0, 1))
        if g <= 0:
            break
        a = float(values[i]) * g
        b = float(parts[i]) * g if parts is not None else 0.0
        xa, xb = x0 + i * bw + bw * 0.12, x0 + (i + 1) * bw - bw * 0.12
        ya = y1 - (y1 - y0) * a / ymax
        if a > 0:
            pen.d.rectangle((xa, ya, xb, y1), fill=rgb(c1) + (255,))
        if b > 0:
            pen.d.rectangle((xa, ya - (y1 - y0) * b / ymax, xb, ya), fill=rgb(c2) + (255,))
    for pos, word in xticks:
        xx = x0 + pos * bw
        pen.d.line([(xx, y1), (xx, y1 + 6 * pen.k)], fill=rgb(th.muted) + (255,), width=max(1, int(1.5 * pen.k)))
        pen.text(xx, y1 + 9 * pen.k, word, size * 0.85, "body", th.muted, "ma")
    if line is not None:
        lm = line_max or max(float(np.max(line)), 1e-6)
        k = int(np.floor(upto))
        pts = [(x0 + (i + 1) * bw, y1 - (y1 - y0) * float(line[i]) / lm) for i in range(min(k, n))]
        if k < n and upto > k:
            prev = float(line[k - 1]) if k > 0 else 0.0
            pts.append((x0 + upto * bw, y1 - (y1 - y0) * (prev + (float(line[k]) - prev) * (upto - k)) / lm))
        if len(pts) > 1:
            pen.line([(x0, y1)] + pts, th.ink, 3.0)
        if pts and line_label:
            pen.text(min(pts[-1][0] + 8 * pen.k, x1 - 4 * pen.k), pts[-1][1] - 6 * pen.k, line_label, size, "num", th.ink, "rs" if pts[-1][0] > x1 - 120 * pen.k else "ls",
                     halo=th.bg)
    if title:
        pen.text(x0, y0 - 16 * pen.k, title, size, "bold", th.ink, "ls")
    if unit:
        pen.text(x0 - 8 * pen.k, y0 - 16 * pen.k, unit, size * 0.85, "body", th.muted, "rs")
