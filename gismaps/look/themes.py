"""gismaps.look.themes: named looks for a map frame.

A theme is one full specification of how a frame looks: the background (flat, gradient, paper grain, grid, halftone,
wash, vignette, stars), the colours of land, sea, coast, borders, graticule, type and accent, the fonts, the frame
ornament, the style of the credit band, and the colour maps of the data, chosen so the data reads on that ground.

    from gismaps.look import themes
    themes.names()                               # every theme
    th = themes.get("paper_atlas")               # one theme
    th = themes.get("paper_atlas", background="grid", palette="sea")     # the bundle, two parts replaced
    img = themes.background(th, 1920, 1080)      # the ground as an RGB array (floats 0..1)
    cm = th.cmap("seq")                          # the sequential colour map of the data on this ground
    themes.check(th)                             # contrast of type, accent and data colours against the ground

The fonts are open fonts (SIL Open Font License 1.1) from Google Fonts; they are in ``data/fonts`` with their licence
notes in ``data/fonts/LICENCES.md``. Where a font file cannot be found, the DejaVu fonts of matplotlib are used.
No theme uses a rainbow colour map; every sequential map runs one way in lightness and the categorical colours are
the Okabe-Ito set or a subset of it, re-ordered per theme, so they stay apart for colour-blind readers.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np

#: categorical colours safe for colour-blind readers (Okabe and Ito 2008), for light grounds
OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]
#: the same hues lifted for dark grounds
OKABE_ITO_DARK = ["#56B4E9", "#E69F00", "#2FD3A4", "#FF8A4C", "#E8A2C8", "#F0E442", "#9CC9FF", "#FFFFFF"]

#: sequential palettes, each a list of stops from LIGHT to DARK (one direction in lightness, no rainbow).
#: On a dark ground the list is used reversed-in-role: low values sit near the ground, high values are bright.
PALETTES = {
    "ember": ["#fff3c4", "#fdd37a", "#f9a03f", "#e8602c", "#b62a2a", "#6b1530"],
    "sea": ["#eaf6f2", "#b9e3dc", "#74c4cf", "#3b97c2", "#2a62a8", "#1f2f6e"],
    "moss": ["#f4f3c9", "#cfe08f", "#8fc56c", "#4a9e62", "#1f7360", "#124552"],
    "ink": ["#f2efe8", "#d2cdc3", "#a39f99", "#74726f", "#454446", "#1a1a1e"],
    "sepia": ["#f6e9cf", "#e6c99a", "#cf9f6a", "#ac7446", "#7c4b2c", "#472818"],
    "plum": ["#fbe9e7", "#f3bfc6", "#e08fb0", "#b8639f", "#7f4190", "#40246b"],
    "blueprint": ["#ffffff", "#cfe6ff", "#9cc9ff", "#6aa7f0", "#3f7fd0", "#1f4f9e"],
    "terracotta": ["#fbead2", "#f3c99c", "#e69f6b", "#cf7246", "#a64a30", "#6b2a22"],
    "viridis": ["#fde725", "#90d743", "#35b779", "#21918c", "#31688e", "#443983", "#440154"],
    "cividis": ["#fee838", "#d3c164", "#a59c74", "#7d7c78", "#575d6d", "#2a3f6d", "#00224e"],
    "mako": ["#def5e5", "#8ad9b1", "#40b7ad", "#348fa7", "#37659e", "#413d7b", "#2b1c35"],
}
#: diverging palettes (low, middle, high); the middle is replaced by the ground-near neutral of the theme
DIVERGING = {
    "blue_orange": ["#1f4f9e", "#6aa7f0", "#f2efe8", "#f2a65a", "#b3470f"],
    "teal_brown": ["#0b6e6e", "#7cc7c0", "#f2efe8", "#d9a86c", "#7a4a16"],
    "purple_green": ["#5b2a86", "#b79bd6", "#f2efe8", "#9ccf8a", "#1f6b3a"],
}
#: temperature ramps, coldest first, one per mood of the ground. Every temperature field of every look uses them
#: (``Theme.cmap("temp")``), whatever the look's own sequential palette: cold is always a cool hue (dark blue for the
#: coldest), warm always a warm hue (yellow to orange), so cold air or water is never drawn in red or brown. On a dark
#: ground the blues are lifted so that the coldest air still stands out from a navy or black background.
TEMPERATURE = {
    "light": ["#1b2f80", "#2f5fb3", "#6a9bd6", "#bcd3ea", "#f6d58e", "#f3a447", "#d9661f"],
    "dark": ["#3a6ee8", "#5b93f2", "#93bdf7", "#d3e2f2", "#ffd77a", "#ffaa45", "#ff7f2a"],
    # a blue ground (blueprint): the cold blues are pale ice blues, or they would vanish into the ground
    "blue_ground": ["#eaf3ff", "#bcd8ff", "#8fbcf5", "#efe3b8", "#ffd75e", "#ffab3d", "#ff7f2a"],
}
#: looks whose ground is itself blue use the "blue_ground" temperature ramp
TEMPERATURE_GROUND = {"blueprint": "blue_ground"}
BACKGROUNDS = ("flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars")
_FONT_FILES = {
    "DM Serif Display": "DMSerifDisplay-Regular.ttf", "Bebas Neue": "BebasNeue-Regular.ttf",
    "Space Mono": "SpaceMono-Regular.ttf", "Space Mono Bold": "SpaceMono-Bold.ttf",
    "Poppins": "Poppins-Regular.ttf", "Poppins SemiBold": "Poppins-SemiBold.ttf",
    "Abril Fatface": "AbrilFatface-Regular.ttf", "Crimson Text": "CrimsonText-Regular.ttf",
    "Crimson Text SemiBold": "CrimsonText-SemiBold.ttf", "Archivo Black": "ArchivoBlack-Regular.ttf",
}
_FALLBACK = {"serif": "DejaVu Serif", "sans": "DejaVu Sans", "mono": "DejaVu Sans Mono"}


@dataclass(frozen=True)
class Theme:
    """One look. Colours are hex strings; sizes are design pixels of a 1920 x 1080 frame.

    Attributes
    ----------
    name, title, mood : the key, the display name, "light" or "dark"
    says : one line on what the look is for
    bg, bg2, bg_kind : the two ground colours and the kind of ground (one of ``BACKGROUNDS``)
    sea, land, coast, border, graticule : the map colours (``sea`` None = the ground shows through)
    ink, muted, accent, accent2 : type, secondary type, the accent of numbers and playheads, a second accent
    panel : fill of the chart panel (None = no panel)
    font_title, font_body, font_num : font names (keys of the shipped open fonts)
    font_kind : the fallback family ("serif", "sans", "mono")
    upper : titles in capitals
    title_scale : size factor of the title (condensed fonts are set larger)
    frame : the frame ornament: "none", "neatline", "double", "ticks", "corners", "rule"
    credit : the credit band: "line" (plain lines), "band" (a filled band), "box" (a ruled box)
    land_style : how land is drawn: "fill", "outline", "hatch", "offset" (two-ink misregistration), "wash"
    coast_rings : number of water lines drawn around the coast (old atlases)
    glow : tracks and points add light (dark grounds)
    palette, diverging : names in ``PALETTES`` and ``DIVERGING``
    cat : categorical colours in order of use
    track : colour of a track line; ``head`` colour of its moving head
    """

    name: str
    title: str
    mood: str
    says: str
    bg: str
    bg2: str
    bg_kind: str
    sea: str | None
    land: str
    coast: str
    border: str
    graticule: str
    ink: str
    muted: str
    accent: str
    accent2: str
    panel: str | None
    font_title: str
    font_body: str
    font_num: str
    font_kind: str = "sans"
    upper: bool = False
    title_scale: float = 1.0
    frame: str = "none"
    credit: str = "line"
    land_style: str = "fill"
    coast_rings: int = 0
    glow: bool = False
    palette: str = "ember"
    diverging: str = "blue_orange"
    cat: tuple = field(default_factory=lambda: tuple(OKABE_ITO))
    track: str = "#000000"
    head: str = "#ffffff"

    # ------------------------------------------------------------------ colour maps
    def stops(self, kind: str = "seq") -> list[str]:
        """The colour stops of the data colour map, low value first, as they are used on this ground.

        ``kind`` "seq" (the look's own palette), "div" (centred) or "temp" (temperature: blue for cold, orange for warm,
        the same hues in every look; see ``TEMPERATURE``)."""
        if kind == "temp":
            return list(TEMPERATURE[TEMPERATURE_GROUND.get(self.name, "dark" if self.mood == "dark" else "light")])
        if kind == "div":
            d = list(DIVERGING[self.diverging])
            d[2] = _mix(self.land, self.bg, 0.35) if self.mood == "dark" else "#f4f1ea"
            if self.mood == "dark":                    # brighter ends on a dark ground
                d = [_mix(d[0], "#ffffff", 0.25), _mix(d[1], "#ffffff", 0.1), d[2], d[3], _mix(d[4], "#ffffff", 0.25)]
            return d
        s = list(PALETTES[self.palette])
        return s[::-1] if self.mood == "dark" else s

    def cmap(self, kind: str = "seq", n: int = 256):
        """A matplotlib colour map of the data for this ground: ``kind`` "seq" (low to high), "div" (centred) or
        "temp" (temperature, cold blue to warm orange: use it for every temperature field)."""
        from matplotlib.colors import LinearSegmentedColormap

        return LinearSegmentedColormap.from_list(f"{self.name}_{kind}", self.stops(kind), N=n)

    def colour(self, i: int) -> str:
        """The i-th categorical colour (wraps around)."""
        return self.cat[i % len(self.cat)]

    # ------------------------------------------------------------------ fonts
    def font(self, role: str = "body"):
        """A ``matplotlib.font_manager.FontProperties`` for "title", "body", "bold" or "num"."""
        name = {"title": self.font_title, "body": self.font_body, "num": self.font_num,
                "bold": _BOLD.get(self.font_body, self.font_body)}[role]
        return font(name, self.font_kind if role != "num" or "Mono" not in name else "mono",
                    bold=(role == "bold" and name == self.font_body))


_BOLD = {"Poppins": "Poppins SemiBold", "Crimson Text": "Crimson Text SemiBold", "Space Mono": "Space Mono Bold"}


def _t(name, title, mood, says, **kw) -> Theme:
    return Theme(name=name, title=title, mood=mood, says=says, **kw)


THEMES: dict[str, Theme] = {t.name: t for t in [
    _t("classic_dark", "Classic dark", "dark", "The navy ground of the first maps of this site: light on dark.",
       bg="#0b1020", bg2="#111a30", bg_kind="flat", sea="#111a30", land="#1c2742", coast="#6c7da8", border="#4b5a80",
       graticule="#26314f", ink="#f1ede4", muted="#9aa3b8", accent="#f2b33d", accent2="#56B4E9", panel=None,
       font_title="DM Serif Display", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       glow=True, palette="ember", cat=tuple(OKABE_ITO_DARK), track="#f2b33d", head="#ffffff"),
    _t("paper_atlas", "Paper atlas", "light", "Cream paper, sepia ink, water lines along the coast: an old school atlas.",
       bg="#f3e9d2", bg2="#e7d7b5", bg_kind="paper", sea="#e3ddc6", land="#f7efdc", coast="#6b4a2b", border="#a58a66",
       graticule="#c9b592", ink="#3b2a1a", muted="#7a644a", accent="#a8321f", accent2="#1f5c7a", panel=None,
       font_title="DM Serif Display", font_body="Crimson Text", font_num="Crimson Text SemiBold", font_kind="serif",
       frame="double", credit="line", coast_rings=3, palette="sepia", diverging="teal_brown",
       cat=("#a8321f", "#1f5c7a", "#b8860b", "#3d6b45", "#7a3b69", "#3b2a1a"), track="#a8321f", head="#3b2a1a"),
    _t("ocean_deep", "Ocean deep", "dark", "A navy gradient that gets darker with depth; data in sea-light.",
       bg="#0a2a4a", bg2="#03101f", bg_kind="gradient", sea=None, land="#12324a", coast="#5fa8c7", border="#2f5a78",
       graticule="#143a5c", ink="#e8f4fa", muted="#8fb3c9", accent="#ffd166", accent2="#5ee0d0", panel=None,
       font_title="Poppins SemiBold", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       glow=True, palette="mako", cat=("#5ee0d0", "#ffd166", "#ff8a4c", "#9cc9ff", "#e8a2c8", "#f0e442"),
       track="#5ee0d0", head="#ffffff"),
    _t("blueprint", "Blueprint", "dark", "White line work on engineer's blue with a drawing grid.",
       bg="#17458f", bg2="#103a7d", bg_kind="grid", sea=None, land="#1c4f9f", coast="#eaf3ff", border="#9cc0f0",
       graticule="#3d6fbd", ink="#f4f8ff", muted="#b5cdf0", accent="#ffe14d", accent2="#ffffff", panel=None,
       font_title="Space Mono Bold", font_body="Space Mono", font_num="Space Mono Bold", font_kind="mono",
       upper=True, title_scale=0.82, frame="ticks", credit="box", land_style="outline", palette="blueprint",
       cat=("#ffffff", "#ffe14d", "#ffb07a", "#9de3d0", "#f0b8d8", "#b5cdf0"), track="#ffffff", head="#ffe14d"),
    _t("risograph", "Risograph", "light", "Two or three spot inks, slightly out of register, with print grain.",
       bg="#f4efe4", bg2="#ece5d6", bg_kind="halftone", sea=None, land="#ffd23f", coast="#1f3fbf", border="#1f3fbf",
       graticule="#d9d0bd", ink="#1f2a8a", muted="#5b5f8f", accent="#e0243a", accent2="#1f3fbf", panel=None,
       font_title="Bebas Neue", font_body="Poppins", font_num="Bebas Neue", font_kind="sans",
       upper=True, title_scale=1.18, frame="none", credit="band", land_style="offset", palette="plum",
       cat=("#e0243a", "#1f3fbf", "#00a88f", "#f29100", "#7a3fa0", "#1f2a8a"), track="#e0243a", head="#1f2a8a"),
    _t("pastel_morning", "Pastel morning", "light", "A soft dawn gradient, white land, gentle colours.",
       bg="#fde8e0", bg2="#dfe9fb", bg_kind="gradient", sea=None, land="#fffdf8", coast="#9aa6c4", border="#c3c9dd",
       graticule="#e6dfe6", ink="#33385a", muted="#646a8c", accent="#c93862", accent2="#3f7fbf", panel="#ffffff",
       font_title="Poppins SemiBold", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       credit="line", palette="plum", diverging="purple_green",
       cat=("#3f7fbf", "#c93862", "#2f9e8f", "#d98a1f", "#8a5fbf", "#33385a"), track="#c93862", head="#33385a"),
    _t("nordic_light", "Nordic light", "light", "Cool white, slate and one red: calm and spare.",
       bg="#f2f5f7", bg2="#e3eaef", bg_kind="vignette", sea="#dfe8ee", land="#fbfcfc", coast="#5c6f80", border="#a9b7c2",
       graticule="#cfd9e0", ink="#1d2b3a", muted="#607080", accent="#c8102e", accent2="#1d4e89", panel=None,
       font_title="Poppins SemiBold", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       frame="rule", credit="line", palette="sea",
       cat=("#1d4e89", "#c8102e", "#2a9d8f", "#e09f3e", "#6d597a", "#1d2b3a"), track="#c8102e", head="#1d2b3a"),
    _t("sand_terracotta", "Sand & terracotta", "light", "Warm sand, baked clay and a dusty teal for water.",
       bg="#f1dfc3", bg2="#e8cfa9", bg_kind="paper", sea="#bfd3cc", land="#f6e8d0", coast="#8a4b2f", border="#b98a66",
       graticule="#d8c19c", ink="#4a2a1c", muted="#86604a", accent="#c2542d", accent2="#1f6f78", panel=None,
       font_title="DM Serif Display", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       frame="neatline", credit="line", palette="terracotta", diverging="teal_brown",
       cat=("#c2542d", "#1f6f78", "#d9a441", "#5a7d3a", "#8a4f7d", "#4a2a1c"), track="#c2542d", head="#4a2a1c"),
    _t("night_satellite", "Night satellite", "dark", "Almost black, a few stars, and the data as points of light.",
       bg="#05070c", bg2="#0b0f1a", bg_kind="stars", sea=None, land="#12161f", coast="#3a4356", border="#2a3142",
       graticule="#141a26", ink="#eef0f4", muted="#8a93a6", accent="#ffb347", accent2="#7fd4ff", panel=None,
       font_title="Poppins SemiBold", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       glow=True, palette="ember", cat=tuple(OKABE_ITO_DARK), track="#ffcf7a", head="#ffffff"),
    _t("mono_newspaper", "Mono newspaper", "light", "Newsprint, black ink, hatching instead of colour.",
       bg="#f1eee6", bg2="#e6e2d8", bg_kind="paper", sea=None, land="#e4e0d6", coast="#1a1a1a", border="#555555",
       graticule="#d0ccc2", ink="#141414", muted="#5a5a5a", accent="#141414", accent2="#8a1c1c", panel=None,
       font_title="Abril Fatface", font_body="Crimson Text", font_num="Crimson Text SemiBold", font_kind="serif",
       frame="rule", credit="box", land_style="hatch", palette="ink",
       cat=("#141414", "#8a1c1c", "#6f6f6f", "#a8a8a8", "#3d3d3d", "#c9c9c9"), track="#141414", head="#8a1c1c"),
    _t("tropical", "Tropical", "light", "Lagoon turquoise, leaf green, hibiscus coral.",
       bg="#d6f1ee", bg2="#a9dfe0", bg_kind="gradient", sea=None, land="#f7f3dc", coast="#1f7a6b", border="#7fbfae",
       graticule="#bfe3df", ink="#0f3d3a", muted="#33686a", accent="#cf2e3c", accent2="#0b7285", panel=None,
       font_title="Archivo Black", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       title_scale=0.88, credit="band", palette="moss",
       cat=("#cf2e3c", "#0b7285", "#f29e1f", "#2f9e44", "#9c36b5", "#0f3d3a"), track="#cf2e3c", head="#0f3d3a"),
    _t("ink_wash", "Ink & wash", "light", "Soft grey washes on rice paper with one seal-red accent.",
       bg="#f5f2ea", bg2="#dcd8cd", bg_kind="wash", sea=None, land="#cfcbc1", coast="#4a4a4a", border="#8f8b84",
       graticule="#dedad0", ink="#222222", muted="#6c6a66", accent="#b3261e", accent2="#3b5b6b", panel=None,
       font_title="Crimson Text SemiBold", font_body="Crimson Text", font_num="Crimson Text SemiBold",
       font_kind="serif", title_scale=1.06, credit="line", land_style="wash", palette="ink",
       cat=("#222222", "#b3261e", "#3b5b6b", "#8a7a52", "#6c6a66", "#9a4a6a"), track="#222222", head="#b3261e"),
    _t("chalkboard", "Chalkboard", "dark", "Chalk lines on a green-grey board.",
       bg="#24362f", bg2="#1b2a25", bg_kind="vignette", sea=None, land="#2c4239", coast="#e9ecdf", border="#9fb0a2",
       graticule="#334a40", ink="#f3f3e6", muted="#a9b8aa", accent="#ffd972", accent2="#ff9e9e", panel=None,
       font_title="Poppins SemiBold", font_body="Poppins", font_num="Poppins SemiBold", font_kind="sans",
       frame="corners", land_style="outline", palette="cividis",
       cat=("#ffd972", "#ff9e9e", "#9ee6cf", "#a9c8ff", "#f3f3e6", "#e0b0ff"), track="#f3f3e6", head="#ffd972"),
]}
DEFAULT = "classic_dark"


def names() -> list[str]:
    """The names of all themes, the default look first."""
    return list(THEMES)


def get(name=None, background: str | None = None, palette: str | None = None, diverging: str | None = None,
        accent: str | None = None, **changes) -> Theme:
    """One theme, optionally with parts replaced.

    Parameters
    ----------
    name : str or Theme or None
        A theme name (``names()``); None or "default" gives the default look ("classic_dark").
    background : str, optional
        Replace the kind of ground: one of ``BACKGROUNDS``.
    palette, diverging : str, optional
        Replace the sequential / diverging data colours: a key of ``PALETTES`` / ``DIVERGING``.
    accent : str, optional
        Replace the accent colour (hex).
    **changes
        Any other field of ``Theme``.

    Returns
    -------
    Theme
    """
    if isinstance(name, Theme):
        th = name
    else:
        key = DEFAULT if name in (None, "", "default") else str(name).strip().lower().replace(" ", "_").replace("-", "_")
        if key not in THEMES:
            raise ValueError(f"no theme named {name!r}; the themes are {', '.join(THEMES)}")
        th = THEMES[key]
    if background not in (None, "", "theme"):
        if background not in BACKGROUNDS:
            raise ValueError(f"background must be one of {', '.join(BACKGROUNDS)} (got {background!r})")
        changes["bg_kind"] = background
    if palette not in (None, "", "theme"):
        if palette not in PALETTES:
            raise ValueError(f"palette must be one of {', '.join(PALETTES)} (got {palette!r})")
        changes["palette"] = palette
    if diverging not in (None, "", "theme"):
        if diverging not in DIVERGING:
            raise ValueError(f"diverging must be one of {', '.join(DIVERGING)} (got {diverging!r})")
        changes["diverging"] = diverging
    if accent:
        changes["accent"] = accent
    return replace(th, **changes) if changes else th


# ----------------------------------------------------------------------------------------------------------- colours
def rgb(c) -> np.ndarray:
    """A colour (hex string or 3 numbers) as three floats 0..1."""
    from matplotlib.colors import to_rgb

    return np.asarray(to_rgb(c), np.float32)


def _mix(a, b, t: float) -> str:
    from matplotlib.colors import to_hex

    return to_hex(rgb(a) * (1 - t) + rgb(b) * t)


def mix(a, b, t: float) -> str:
    """The colour a fraction ``t`` of the way from ``a`` to ``b`` (hex)."""
    return _mix(a, b, t)


def luminance(c) -> float:
    """Relative luminance of a colour (WCAG 2 definition), 0 (black) to 1 (white)."""
    v = rgb(c).astype(float)
    v = np.where(v <= 0.03928, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2])


def contrast(a, b) -> float:
    """WCAG contrast ratio of two colours, 1 (same) to 21 (black on white)."""
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def check(theme) -> dict:
    """Contrast of a theme's type, accent, track and data colours against its ground.

    Returns
    -------
    dict
        ``{"ink", "muted", "accent", "track", "data_top", "monotonic", "ok"}``: contrast ratios against the ground
        (``data_top`` is the strongest end of the sequential map), whether the sequential map runs one way in
        lightness, and ``ok`` (ink >= 7, muted >= 3.5, accent, track and data_top >= 3, monotonic).
    """
    th = get(theme)
    ground = _mix(th.bg, th.bg2, 0.5)
    lum = [luminance(c) for c in th.stops("seq")]
    d = np.diff(lum)
    out = dict(ink=contrast(th.ink, ground), muted=contrast(th.muted, ground), accent=contrast(th.accent, ground),
               track=contrast(th.track, ground), data_top=contrast(th.stops("seq")[-1], ground),
               monotonic=bool(np.all(d > 0) or np.all(d < 0)))
    out["ok"] = bool(out["ink"] >= 7 and out["muted"] >= 3.5 and out["accent"] >= 3 and out["track"] >= 3
                     and out["data_top"] >= 3 and out["monotonic"])
    return out


# ------------------------------------------------------------------------------------------------------------- fonts
@lru_cache(maxsize=None)
def _font_path(name: str):
    from .. import data as D

    fn = _FONT_FILES.get(name)
    if not fn:
        return None
    try:
        return D.path("fonts", fn, log=lambda *_: None)
    except (FileNotFoundError, OSError):
        return None


def font(name: str, kind: str = "sans", bold: bool = False):
    """``FontProperties`` of a shipped open font by name; the DejaVu font of ``kind`` if the file is not found."""
    from matplotlib.font_manager import FontProperties

    p = _font_path(name)
    if p is not None:
        return FontProperties(fname=str(p))
    return FontProperties(family=_FALLBACK.get(kind, "DejaVu Sans"), weight="bold" if bold or "Bold" in name or "Black" in name
                          or "Fatface" in name or "Semi" in name else "normal")


# -------------------------------------------------------------------------------------------------------- backgrounds
def _noise(h: int, w: int, seed: int, blur: float = 0.0) -> np.ndarray:
    """Noise in -1..1, optionally smoothed over ``blur`` pixels (and stretched back to -1..1)."""
    rng = np.random.default_rng(seed)
    if blur <= 0:
        return rng.uniform(-1, 1, (h, w)).astype(np.float32)
    from scipy.ndimage import zoom

    k = max(2, int(blur))
    small = rng.uniform(-1, 1, (h // k + 3, w // k + 3)).astype(np.float32)
    big = zoom(small, k, order=3)[:h, :w]
    return big / (np.abs(big).max() + 1e-6)


def background(theme, w: int = 1920, h: int = 1080, seed: int = 7) -> np.ndarray:
    """The ground of a frame as an RGB array.

    Parameters
    ----------
    theme : str or Theme
    w, h : int
        Size in pixels.
    seed : int
        Seed of the grain, so a film has the same paper in every frame.

    Returns
    -------
    numpy.ndarray
        ``(h, w, 3)`` floats 0..1. Kinds: "flat" one colour; "gradient" top to bottom from ``bg`` to ``bg2``;
        "paper" fibre grain and soft stains; "grid" a drawing grid; "halftone" print dots and grain; "wash" large
        soft blots; "vignette" darker corners; "stars" a few faint points.
    """
    th = get(theme)
    a, b = rgb(th.bg), rgb(th.bg2)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / max(w - 1, 1), yy / max(h - 1, 1)
    s = max(w, h) / 1920.0
    kind = th.bg_kind
    if kind == "flat":
        t = np.zeros((h, w), np.float32)
    elif kind == "gradient":
        t = v
    elif kind == "vignette":
        t = np.clip(((u - 0.5) ** 2 + (v - 0.5) ** 2) * 2.2, 0, 1)
    elif kind == "paper":
        t = 0.35 + 0.35 * _noise(h, w, seed, 220 * s) + 0.10 * _noise(h, w, seed + 1, 3 * s) + 0.05 * _noise(h, w, seed + 2)
        t += 0.25 * np.clip(((u - 0.5) ** 2 + (v - 0.5) ** 2) * 2.0, 0, 1)
    elif kind == "wash":
        t = 0.5 + 0.5 * _noise(h, w, seed, 300 * s) + 0.18 * _noise(h, w, seed + 1, 60 * s) + 0.04 * _noise(h, w, seed + 2)
        t = t * 0.75
    elif kind == "grid":
        step, big = 24 * s, 120 * s
        fine = (np.minimum(xx % step, yy % step) < max(1.0, s)).astype(np.float32)
        bold = (np.minimum(xx % big, yy % big) < max(1.0, 1.6 * s)).astype(np.float32)
        t = 0.55 * np.clip(((u - 0.5) ** 2 + (v - 0.5) ** 2) * 2.0, 0, 1)
        img = a * (1 - t[..., None]) + b * t[..., None]
        line = rgb(th.graticule)
        img = img * (1 - 0.30 * fine[..., None]) + line * 0.30 * fine[..., None]
        img = img * (1 - 0.55 * bold[..., None]) + line * 0.55 * bold[..., None]
        return np.clip(img, 0, 1).astype(np.float32)
    elif kind == "halftone":
        step = 9 * s
        cx, cy = (xx % step) - step / 2, ((yy + (xx // step % 2) * step / 2) % step) - step / 2
        dots = (np.hypot(cx, cy) < step * (0.16 + 0.14 * v)).astype(np.float32)
        t = 0.55 * dots + 0.10 * _noise(h, w, seed) + 0.15 * _noise(h, w, seed + 1, 160 * s)
    elif kind == "stars":
        t = 0.6 * v + 0.2 * _noise(h, w, seed, 260 * s)
        img = a * (1 - np.clip(t, 0, 1)[..., None]) + b * np.clip(t, 0, 1)[..., None]
        rng = np.random.default_rng(seed)
        n = int(w * h / 5200)
        sx, sy = rng.integers(0, w, n), rng.integers(0, h, n)
        img[sy, sx] += (rng.uniform(0.08, 0.45, n) ** 2)[:, None]
        return np.clip(img, 0, 1).astype(np.float32)
    else:
        raise ValueError(f"unknown background kind {kind!r}")
    t = np.clip(t, 0, 1)[..., None]
    return np.clip(a * (1 - t) + b * t, 0, 1).astype(np.float32)


def describe(theme) -> dict:
    """A plain dict of a theme (for a JSON record or a web page)."""
    th = get(theme)
    d = {k: getattr(th, k) for k in th.__dataclass_fields__}
    d["cat"] = list(th.cat)
    d["seq"] = th.stops("seq")
    d["div"] = th.stops("div")
    return d
