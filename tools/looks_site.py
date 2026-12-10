"""Build the pages and the small pictures of the looks section.

    python tools/looks_site.py                 # pictures (themes, charts, grounds) + pages + tiles
    python tools/looks_site.py --pages         # the pages and tiles only (the pictures are there already)
    python tools/looks_site.py --tutorials     # docs/tutorials/08_looks.html, 09_map_studio.html from the executed notebooks

Writes, under ``docs/``:

* ``media/looks/theme_<theme>.jpg``            one sample map (the Bay of Bengal storms) in every theme
* ``media/looks/bg_<theme>_<kind>.jpg``        the eight kinds of ground in every theme
* ``media/looks/chart_<kind>_<theme>.jpg``     every chart kind in every theme (sample numbers)
* ``looks.html``                               the gallery: themes, charts, icons, designs
* ``studio.html``                              the Map Studio: choose, and the code rewrites itself
* ``item-look-<design>.html``                  one page per ready-made design
* ``tiles/looks.json`` and ``../SITE_TILES.json``   the tiles for the front page (which this script does not touch)

The media of the designs (``media/looks/look_<design>.png/.mp4/.gif/.json/_thumb.jpg``) are made by
``python -m gismaps.look make --variant <design> --outputs poster,gif,video --full`` and copied there.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog_looks as L  # noqa: E402

DOCS = ROOT / "docs"
MEDIA = DOCS / "media" / "looks"
E = html.escape


# ------------------------------------------------------------------------------------------------------- the pictures
def pictures(log=print) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from PIL import Image

    from gismaps import studio
    from gismaps.look import charts, themes

    MEDIA.mkdir(parents=True, exist_ok=True)
    for name in themes.names():
        sc = studio.scene("cyclones", area="bay_of_bengal", years="1980-2025", theme=name)
        fr = sc.frame(1.0, 0.5)
        Image.fromarray(fr.image()).save(MEDIA / f"theme_{name}.jpg", quality=84, optimize=True)
        fr.close()
        th = themes.get(name)
        for kind in themes.BACKGROUNDS:
            g = themes.background(themes.get(name, background=kind), 480, 270)[::2, ::2]
            Image.fromarray((g * 255 + 0.5).astype(np.uint8)).save(MEDIA / f"bg_{name}_{kind}.jpg", quality=82, optimize=True)
        for kind in charts.names():
            fig = plt.figure(figsize=(3.84, 3.2), dpi=100)
            fig.patch.set_facecolor(themes.mix(th.bg, th.bg2, 0.5))
            ax = fig.add_axes([0.04, 0.06, 0.92, 0.82])
            ax.set_facecolor("none")
            charts.demo(ax, kind, th, 1.0, size=15)
            fig.canvas.draw()
            Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3]).save(MEDIA / f"chart_{kind}_{name}.jpg", quality=84, optimize=True)
            plt.close(fig)
        log(f"pictures of {name}")


# ----------------------------------------------------------------------------------------------------- shared pieces
CSS = """
:root{--bg:#0b1020;--bg2:#0e1528;--panel:#111a30;--line:#24304f;--ink:#f1ede4;--soft:#d9d4c7;--muted:#9aa3b8;
--amber:#f2b33d;--orange:#e8833a;--teal:#2aa198;--serif:Georgia,"DejaVu Serif","Times New Roman",serif;
--sans:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,"DejaVu Sans",sans-serif;
--mono:Consolas,"SFMono-Regular",Menlo,"DejaVu Sans Mono",monospace}
*{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:16px;line-height:1.6;
-webkit-font-smoothing:antialiased;overflow-wrap:break-word}
img,video{max-width:100%;height:auto}
a{color:var(--amber);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:1240px;margin:0 auto;padding:0 16px}
nav{position:sticky;top:0;z-index:1000;background:rgba(11,16,32,.94);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
nav .wrap{display:flex;align-items:center;gap:6px;min-height:48px}
nav .brand{font-family:var(--serif);font-weight:bold;font-size:17px;color:var(--ink);white-space:nowrap;padding:12px 8px 12px 0}
nav .links{display:flex;gap:2px;margin-left:auto;min-width:0;font-size:15px;overflow-x:auto;white-space:nowrap;scrollbar-width:none}
nav .links::-webkit-scrollbar{display:none}
nav .links a{color:var(--muted);padding:13px 10px;display:inline-block}
nav .links a:hover,nav .links a.on{color:var(--ink);text-decoration:none}
header.hero{padding:40px 0 30px;border-bottom:1px solid var(--line);
background:radial-gradient(1100px 420px at 78% -10%,rgba(242,179,61,.13),transparent 60%),
radial-gradient(900px 380px at 8% 0%,rgba(42,161,152,.10),transparent 60%)}
.eyebrow{font-size:12.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin:0 0 12px}
h1{font-family:var(--serif);font-size:clamp(32px,5.6vw,64px);line-height:1.06;margin:0 0 16px;font-weight:bold;letter-spacing:-.01em}
h1 em{color:var(--orange);font-style:italic}
.lede{font-family:var(--serif);font-style:italic;font-size:clamp(18px,2.1vw,23px);color:var(--soft);max-width:880px;margin:0 0 14px}
.intro{max-width:840px;color:var(--soft);margin:0 0 12px}
section{padding:38px 0 8px}
section h2{font-family:var(--serif);font-size:clamp(25px,3.4vw,38px);margin:0 0 8px;line-height:1.15}
section .sub{color:var(--soft);max-width:860px;margin:0 0 14px}
h3{font-family:var(--serif);font-size:21px;margin:0 0 6px;line-height:1.2}
.grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(min(100%,290px),1fr));margin:18px 0}
.grid.small{grid-template-columns:repeat(auto-fill,minmax(min(100%,210px),1fr))}
.grid.icons{grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:10px}
.cardx{background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:flex;flex-direction:column;min-width:0}
.cardx img,.cardx video{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;background:#05070d}
.cardx.chart img{aspect-ratio:6/5}
.cardx .body{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
.cardx p{margin:0;color:var(--soft);font-size:14.5px}
.cardx .meta{font-size:13px;color:var(--muted)}
a.cardx{color:inherit}
a.cardx:hover{text-decoration:none;border-color:var(--amber)}
.kicker{font-size:12.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--amber);margin:0}
.sw{display:flex;height:16px;border-radius:4px;overflow:hidden;border:1px solid var(--line)}
.sw i{flex:1;display:block}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{font-size:12.5px;border:1px solid var(--line);border-radius:999px;padding:2px 9px;color:var(--muted);white-space:nowrap}
.icon{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 6px 8px;text-align:center;font-size:12.5px;color:var(--muted)}
.icon svg{width:54px;height:54px;display:block;margin:0 auto 6px;fill:var(--ink)}
.icon.acc svg{fill:var(--amber)}
pre{background:#070b16;border:1px solid var(--line);border-radius:8px;padding:12px 14px;overflow-x:auto;font:13.5px/1.55 var(--mono);color:#e7e3d8;margin:8px 0;
white-space:pre;max-width:100%}
code{font-family:var(--mono);font-size:max(.92em,13px);color:#f4d9a0}
pre code{color:inherit;font-size:inherit}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:8px 16px;border-radius:8px;border:1px solid var(--line);
background:var(--panel);color:var(--ink);font:600 15px var(--sans);cursor:pointer;gap:8px}
.btn:hover{border-color:var(--amber);text-decoration:none}
.btn.pri{background:var(--amber);color:#1b1407;border-color:var(--amber)}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:10px 0}
select,input[type=text],input[type=number]{min-height:44px;background:#070b16;color:var(--ink);border:1px solid var(--line);border-radius:8px;
padding:8px 10px;font:15px var(--sans);max-width:100%;width:100%}
label{font-size:14px;color:var(--soft);display:block;margin:0 0 4px}
.note{font-size:14px;color:var(--muted);margin:6px 0}
table{border-collapse:collapse;width:100%;font-size:14.5px;margin:10px 0}
td,th{border-bottom:1px solid var(--line);padding:8px 10px 8px 0;text-align:left;vertical-align:top;color:var(--soft)}
th{color:var(--muted);font-weight:600;font-size:12.5px;letter-spacing:.08em;text-transform:uppercase}
.tablewrap{overflow-x:auto}
.two{display:grid;grid-template-columns:minmax(0,1fr);gap:22px;margin:16px 0}
@media(min-width:980px){.two{grid-template-columns:minmax(0,1.5fr) minmax(0,1fr)}}
.media figure{margin:0 0 14px}
.media img,.media video{width:100%;display:block;border-radius:10px;border:1px solid var(--line);background:#05070d;aspect-ratio:auto}
.media figcaption{font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);margin:0 0 6px}
.under{display:flex;flex-wrap:wrap;gap:0 6px;font-size:14.5px}
.under a{display:inline-flex;align-items:center;min-height:44px;padding:0 10px 0 0}
ul.data{margin:0;padding:0;list-style:none;font-size:15px;color:var(--soft)}
ul.data li{padding:7px 0;border-bottom:1px solid var(--line)}
ul.data small{display:block;color:var(--muted)}
footer{border-top:1px solid var(--line);margin-top:44px;padding:26px 0 40px;color:var(--muted);font-size:14px}
footer b{color:var(--ink)}
"""


def nav(on: str) -> str:
    links = [("index.html", "Gallery"), ("looks.html", "Looks"), ("studio.html", "Map Studio")]
    return ('<nav><div class="wrap"><a class="brand" href="index.html">GIS map tutorials</a><div class="links">'
            + "".join(f'<a href="{h}"{" class=on" if h == on else ""}>{t}</a>' for h, t in links) + "</div></div></nav>")


def footer(extra: str = "") -> str:
    return (f'<footer><div class="wrap"><p><b>{L.AUTHOR}</b>. Code: MIT licence. Fonts on the maps: open fonts under the SIL Open Font '
            f'License 1.1. Land, coast and borders: Natural Earth (public domain). {extra}</p>'
            f'<p><a href="{L.GITHUB}">Repository</a> · <a href="index.html">Gallery</a> · <a href="looks.html">Looks</a> · '
            f'<a href="studio.html">Map Studio</a></p></div></footer>')


def page(title: str, desc: str, body: str, on: str, image: str = "media/looks/theme_paper_atlas.jpg", head: str = "", tail: str = "") -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)} · GIS map tutorials</title>
<meta name="description" content="{E(desc)}">
<meta name="author" content="Shammunul Islam">
<meta property="og:title" content="{E(title)} · GIS map tutorials">
<meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{L.PAGES}/{image}">
<style>{CSS}</style>
{head}
</head>
<body>
{nav(on)}
{body}
{footer()}
{tail}
</body>
</html>
"""


def icon_svgs() -> dict:
    """Every icon as the ``d`` of an SVG path in a 100 x 100 box."""
    from matplotlib.path import Path as MPath

    from gismaps.look import icons

    out = {}
    for name in icons.names():
        p = icons.path(name)
        d = []
        for (x, y), c in zip(p.vertices, p.codes):
            X, Y = 50 + x * 100, 50 - y * 100
            if c == MPath.MOVETO:
                d.append(f"M{X:.1f} {Y:.1f}")
            elif c == MPath.LINETO:
                d.append(f"L{X:.1f} {Y:.1f}")
            elif c == MPath.CLOSEPOLY:
                d.append("Z")
        out[name] = "".join(d)
    return out


def swatch(cols) -> str:
    return '<div class="sw">' + "".join(f'<i style="background:{c}"></i>' for c in cols) + "</div>"


def colab_button(stem: str, text: str = "Open in Colab") -> str:
    """The Colab button of a notebook, followed by the link to its step-by-step web page (docs/tutorials/<name>.html)."""
    return (f'<a class="btn pri" href="{L.colab_url(stem)}" target="_blank" rel="noopener">{text}</a>'
            f'<a class="btn" href="tutorials/{Path(stem).name}.html">Step by step (web page)</a>')


def tutorial_pages() -> None:
    """The two executed looks notebooks as web pages (docs/tutorials/08_looks.html, 09_map_studio.html), made the way
    build_site.py makes the others."""
    import build_site as bs
    import catalog

    keep = dict(catalog.TUTORIALS)
    try:
        catalog.TUTORIALS.clear()
        catalog.TUTORIALS.update(L.TUTORIALS)
        bs.tutorial_pages()
    finally:
        catalog.TUTORIALS.clear()
        catalog.TUTORIALS.update(keep)


# -------------------------------------------------------------------------------------------------------- looks.html
CHALK_STORMS = (("ciaran", "Storm Ciarán, 2 November 2023"), ("remal", "Cyclone Remal, 26 May 2024"), ("haiyan", "Typhoon Haiyan, 7 November 2013"),
                ("ian", "Hurricane Ian, 28 September 2022"), ("amphan", "Cyclone Amphan, 20 May 2020"), ("idai", "Cyclone Idai, 15 March 2019"))


def chalk_cards() -> str:
    """The cards of the storm-lens chalkboard series (thumbnails in media/looks/; each card opens the storm's page)."""
    out = []
    for k, title in CHALK_STORMS:
        if not (DOCS / "media" / "looks" / f"storm_lens_chalkboard_{k}_thumb.jpg").is_file():
            continue
        href = f"{L.PAGES}/item-explore-storm-{k}.html" + ("" if k in ("amphan", "idai") else "#look=chalkboard")   # (the explorers' pages)
        out.append(f'<a class="cardx" href="{href}"><img loading="lazy" src="media/looks/storm_lens_chalkboard_{k}_thumb.jpg" width="480" height="679" '
                   f'alt="{E(title)}: the storm lens in the chalkboard theme"><div class="body"><p class="kicker">storm lens · Chalkboard</p>'
                   f'<h3>{E(title)}</h3><div class="chips"><span class="chip">theme="chalkboard"</span><span class="chip">poster · portrait film · landscape film</span></div></div></a>')
    return "".join(out)


def looks_page() -> str:
    from gismaps.look import charts, icons, themes, variants

    svgs = icon_svgs()
    tcards = []
    for name in themes.names():
        t = themes.get(name)
        c = themes.check(name)
        tcards.append(
            f'<div class="cardx" id="theme-{name}"><img loading="lazy" src="media/looks/theme_{name}.jpg" width="960" height="540" '
            f'alt="The storms of the Bay of Bengal in the theme {E(t.title)}"><div class="body"><h3>{E(t.title)}</h3>'
            f'<p>{E(t.says)}</p><div class="chips"><span class="chip">theme="{name}"</span><span class="chip">{t.mood}</span>'
            f'<span class="chip">ground: {t.bg_kind}</span><span class="chip">{E(t.font_title)}</span></div>'
            f'{swatch([t.bg, t.bg2, t.sea or t.bg, t.land, t.coast, t.ink, t.accent, t.accent2])}{swatch(t.stops("seq"))}'
            f'<p class="meta">Contrast against the ground: type {c["ink"]:.1f}, accent {c["accent"]:.1f}, strongest data colour {c["data_top"]:.1f} '
            f'(WCAG ratio; 21 is the most).</p>'
            f'<a class="btn" href="studio.html?theme={name}">Use it in the Map Studio</a></div></div>')
    ccards = "".join(
        f'<div class="cardx chart"><img loading="lazy" data-chart="{k}" src="media/looks/chart_{k}_nordic_light.jpg" width="384" height="320" '
        f'alt="Chart kind {k.replace("_", " ")} drawn with sample numbers"><div class="body"><h3>{k.replace("_", " ")}</h3><p>{E(charts.SAYS[k])}</p>'
        f'<p class="meta"><code>chart="{k}"</code></p></div></div>' for k in charts.names())
    icards = "".join(f'<div class="icon{" acc" if k.startswith("cyclone") else ""}"><svg viewBox="0 0 100 100" role="img" aria-label="{k}">'
                     f'<path fill-rule="nonzero" d="{svgs[k]}"/></svg>{k.replace("_", " ")}</div>' for k in icons.names())
    vcards = "".join(
        f'<a class="cardx" href="item-look-{k}.html"><img loading="lazy" src="media/looks/look_{k}_thumb.jpg" width="640" height="360" alt="{E(v["title"])}">'
        f'<div class="body"><p class="kicker">{v["explorer"].replace("_", " ")} · {themes.get(v["theme"]).title}</p><h3>{E(v["title"])}</h3>'
        f'<p>{E(v["why"])}</p><div class="chips"><span class="chip">chart: {v.get("chart", "none").replace("_", " ")}</span>'
        f'<span class="chip">icon: {v.get("icon", "none").replace("_", " ")}</span></div></div></a>' for k, v in variants.VARIANTS.items())
    opts = "".join(f'<option value="{n}"{" selected" if n == "nordic_light" else ""}>{E(themes.get(n).title)}</option>' for n in themes.names())
    body = f"""
<header class="hero"><div class="wrap">
<p class="eyebrow">Looks · themes, charts, icons</p>
<h1>One map, <em>many looks</em></h1>
<p class="lede">An old atlas plate, a blueprint, a two-ink print, lights on a night map: thirteen themes, fifteen kinds of chart and
twenty-eight icons that any map of the Map Studio can wear.</p>
<p class="intro">A look has three parts you choose separately: a <b>theme</b> (ground, colours, fonts, frame, and data colours that read on
that ground), a <b>chart</b> beside the map that grows with the film's clock, and an <b>icon</b> on whatever moves. Everything is Python
(matplotlib, numpy, Pillow), needs no key and runs on a free Google Colab.</p>
<div class="row">{colab_button("explorers/08_looks", "Open the looks notebook in Colab")}<a class="btn" href="studio.html">Open the Map Studio</a>
<a class="btn" href="#designs">See the thirteen designs</a></div>
</div></header>
<main class="wrap">
<section id="themes"><h2>The themes</h2>
<p class="sub">The same map in every theme: the tropical cyclones of the Bay of Bengal, 1980 to 2025 (IBTrACS v04r01, NOAA NCEI; land and borders:
Natural Earth). The first strip under each picture is ground, sea, land, coast, type and accents; the second is the colour map of the data,
low to high. No theme uses a rainbow: every data colour map runs one way in lightness.</p>
<div class="grid">{"".join(tcards)}</div>
<p class="note">Two parts of a theme can be replaced on their own: <code>background=</code> (flat, gradient, paper, grid, halftone, wash,
vignette, stars) and <code>palette=</code> ({", ".join(themes.PALETTES)}). The Map Studio shows each as you choose it.</p>
</section>
<section id="charts"><h2>The charts</h2>
<p class="sub">Fifteen kinds, each one function that takes plain arrays, a theme and <code>t</code> from 0 to 1: the part of the chart that is
drawn, so the chart grows with the film. The pictures use <b>sample numbers</b> to show the kinds; on a map a chart shows the map's own data,
and only the kinds that the data can fill are offered.</p>
<div class="row"><div style="min-width:220px;max-width:320px;flex:1"><label for="ct">Show the charts in the theme</label><select id="ct">{opts}</select></div></div>
<div class="grid small">{ccards}</div>
</section>
<section id="icons"><h2>The icons</h2>
<p class="sub">Drawn in this repository from curves and simple shapes, each as one matplotlib path: any size, any colour. Animals, ships and
planes face the way they travel. The cyclone symbol has two forms: <b>cyclone nh</b> turns anticlockwise (Northern Hemisphere, seen from
above) and <b>cyclone sh</b> clockwise (Southern Hemisphere); the right one is chosen from the latitude.</p>
<div class="grid icons">{icards}</div>
</section>
<section id="designs"><h2>Thirteen designs</h2>
<p class="sub">Each is one explorer with a theme, a chart and an icon chosen to fit the subject. Every track in the films draws from its
start to its end with a glowing head. Each page has the poster, the film, the GIF, the one-line command and the full code.</p>
<div class="grid">{vcards}</div>
</section>
<section id="chalkboard-storms"><h2>A look with a series: the storm lens in chalk</h2>
<p class="sub">“One storm, many realities”: three ERA5 lenses of one storm (temperature and water vapour 1.5 km up, sea-level pressure with
the wind) in the <b>chalkboard</b> theme, for six storms. Each has a poster, a portrait film in the poster's own layout and a landscape film
on the <a href="{L.PAGES}/explore-lens-storm.html#chalkboard">storm-lens explorer page</a>. The storm lens takes the look by name:
<code>make_storm_lens(preset="idai", theme="chalkboard", outputs=("poster", "video", "gif"), layout="portrait")</code>, or
<code>python -m gismaps.lens storm --preset idai --outputs poster,video,gif --full --theme chalkboard --layout portrait</code>.</p>
<div class="grid">{chalk_cards()}</div>
</section>
<section id="use"><h2>Use a look</h2>
<p class="sub">Install the package, then name a theme, a chart and an icon in one call. <code>studio.options("cyclones")</code> lists what fits
an explorer; a choice that does not fit stops with a plain message before anything is drawn.</p>
<pre><code>{E(L.PIP)}</code></pre>
<pre><code>from gismaps import studio
from gismaps.look import themes, charts, icons

themes.names()      # the thirteen themes
charts.names()      # the fifteen chart kinds
icons.names()       # the twenty-eight icons

made = studio.studio(explorer="cyclones", area="bay_of_bengal", years="1980-2025",
                     theme="paper_atlas", chart="ridgeline", icon="auto",
                     outputs=("poster", "gif", "video"))</code></pre>
<pre><code>python -m gismaps.look list
python -m gismaps.look make --variant whales_ocean_deep --outputs poster,gif,video
python -m gismaps.studio make --explorer quakes --theme night_satellite --chart beeswarm --outputs poster</code></pre>
<p class="note">The older maps of this site keep their own look. The explorers of the other tutorials (forecast, buildings, lens maps, glass
stack, river epochs, track glow, storm block) are called through the studio with their own look.</p>
<h3>Credits</h3>
<ul class="data"><li>Fonts on the maps: DM Serif Display, Bebas Neue, Space Mono, Poppins, Abril Fatface, Crimson Text, Archivo Black
<small>SIL Open Font License 1.1, from Google Fonts; the licence notes are in <a href="{L.BLOB}/data/fonts/LICENCES.md">data/fonts/LICENCES.md</a></small></li>
<li>Icons <small>drawn for this repository (MIT licence, as the code); no outside icon set</small></li>
<li>Land, coast and borders: Natural Earth <small>public domain</small></li>
<li>Categorical colours: after Okabe and Ito (2008), kept apart for colour-blind readers</li></ul>
</section>
</main>"""
    tail = """<script>
document.getElementById('ct').addEventListener('change',function(){var t=this.value;
document.querySelectorAll('img[data-chart]').forEach(function(im){im.src='media/looks/chart_'+im.dataset.chart+'_'+t+'.jpg';});});
</script>"""
    return page("Looks: themes, charts and icons for every map",
                "Thirteen themes, fifteen kinds of chart and twenty-eight icons for the maps of the Map Studio, with thirteen ready-made designs.",
                body, "looks.html", tail=tail)


# -------------------------------------------------------------------------------------------------------- item pages
def look_rows(key: str) -> list:
    """The ready-made looks of one design with their media (those that are on disk) and their code."""
    from gismaps import studio
    from gismaps.look import themes, variants

    base = {k: v for k, v in variants.choices(key).items() if k not in ("theme", "background", "palette", "chart", "icon")}
    rows = []
    for q in variants.looks(key):
        stem = f"look_{key}" if q["default"] else f"look_{key}__{q['key']}"
        if not (MEDIA / f"{stem}_thumb.jpg").is_file():
            continue
        lk = {k: q[k] for k in ("theme", "background", "palette", "chart", "icon") if q[k] not in ("theme",) or k == "theme"}
        film = (MEDIA / f"{stem}.mp4").is_file()
        has_gif = (MEDIA / f"{stem}.gif").is_file()
        code = studio.code(outputs=("poster", "gif", "video") if film else (("poster", "gif") if has_gif else ("poster",)), fast=False, **base, **lk)
        th = themes.get(q["theme"], background=q["background"], palette=q["palette"])
        full = f"media/looks/{stem}.png" if (MEDIA / f"{stem}.png").is_file() else f"media/looks/{stem}.jpg"
        rows.append(dict(key=q["key"], default=q["default"], title=th.title, ground=th.bg_kind, palette=th.palette,
                         chart=str(q["chart"]).replace("_", " "), icon=str(q["icon"]).replace("_", " "),
                         thumb=f"media/looks/{stem}_thumb.jpg", poster=f"media/looks/{stem}_1280.jpg", full=full,
                         gif=f"media/looks/{stem}.gif" if has_gif else "", mp4=f"media/looks/{stem}.mp4" if film else "", record=f"media/looks/{stem}.json",
                         python=code["python"], cli=code["cli"],
                         one=f"python -m gismaps.look make --variant {key}" + ("" if q["default"] else f" --look {q['key']}")
                             + f" --outputs {'poster,gif,video' if film else ('poster,gif' if has_gif else 'poster')} --full",
                         theme=q["theme"], look={k: q[k] for k in ("theme", "background", "palette", "chart", "icon")}))
    return rows


ITEM_CSS = """
.looksrow{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,150px),1fr));gap:10px;margin:14px 0 6px}
.lookbtn{min-height:44px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--ink);font:14px var(--sans);padding:6px;
cursor:pointer;text-align:left;display:flex;flex-direction:column;gap:4px;min-width:0}
.lookbtn img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:5px;display:block}
.lookbtn small{color:var(--muted);font-size:12.5px}
.lookbtn.on{border-color:var(--amber);box-shadow:0 0 0 1px var(--amber) inset}
"""
ITEM_JS = r"""
(function(){
var R=window.LOOKS, cur=0;
function $(id){return document.getElementById(id);}
function show(i){
 var q=R[i];cur=i;
 document.querySelectorAll('.lookbtn').forEach(function(b,k){b.classList.toggle('on',k===i);b.setAttribute('aria-pressed',k===i?'true':'false');});
 var film=$('filmfig'), gif=$('giffig'), v=$('film');
 if(q.mp4){film.style.display='';gif.style.display='none';v.poster=q.thumb;v.src=q.mp4;v.load();}
 else if(q.gif){film.style.display='none';gif.style.display='';try{v.pause();}catch(e){}$('gifimg').src=q.gif;}
 else{film.style.display='none';gif.style.display='none';try{v.pause();}catch(e){}}
 $('posterimg').src=q.poster;$('posterlink').href=q.full;
 $('l_png').href=q.full;$('l_png').textContent=q.full.slice(-3)==='png'?'Poster (PNG)':'Poster (JPEG)';
 $('l_mp4').style.display=q.mp4?'':'none';if(q.mp4)$('l_mp4').href=q.mp4;
 $('l_gif').style.display=q.gif?'':'none';if(q.gif)$('l_gif').href=q.gif;$('l_json').href=q.record;
 $('code_one').textContent=q.one;$('code_py').textContent=q.python;$('code_cli').textContent=q.cli;
 $('chips').innerHTML=['theme: '+q.title,'ground: '+q.ground,'data colours: '+q.palette,'chart: '+q.chart,'icon: '+q.icon].map(function(t){
  var s=document.createElement('span');s.className='chip';s.textContent=t;return s.outerHTML;}).join('');
 $('lookname').textContent=q.title+(q.default?' (the design\'s own look)':'');
 $('tostudio').href='studio.html?design='+window.DESIGN+'&look='+q.key;
 try{history.replaceState(null,'',i?('?look='+q.key):location.pathname);}catch(e){}
}
document.querySelectorAll('.lookbtn').forEach(function(b,k){b.addEventListener('click',function(){show(k);});});
var want=new URLSearchParams(location.search).get('look'), start=0;
R.forEach(function(q,k){if(q.key===want)start=k;});
show(start);
})();
"""


def item_page(key: str) -> str:
    from gismaps import studio
    from gismaps.look import variants

    v = variants.VARIANTS[key]
    rec = json.loads((MEDIA / f"look_{key}.json").read_text(encoding="utf-8")) if (MEDIA / f"look_{key}.json").is_file() else {}
    rows = look_rows(key)
    d0 = rows[0]
    can = studio.options(v["explorer"])
    srcs = [*L.SOURCES[v["explorer"]], L.NE] if v["explorer"] != "river" else L.SOURCES[v["explorer"]]
    data = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{E(w)}</a><small>{E(lic)}</small></li>' for w, u, lic in srcs)
    credits = "".join(f"<li>{E(c)}</li>" for c in rec.get("credits", []))
    sub = rec.get("subtitle", "")
    btns = "".join(
        f'<button type="button" class="lookbtn{" on" if i == 0 else ""}" aria-pressed="{"true" if i == 0 else "false"}">'
        f'<img loading="lazy" src="{q["thumb"]}" width="640" height="360" alt="{E(v["title"])} in the look {E(q["title"])}">'
        f'<span>{E(q["title"])}</span><small>{E(q["chart"])}{" · film" if q["mp4"] else (" · GIF" if q["gif"] else " · poster")}</small></button>' for i, q in enumerate(rows))
    body = f"""
<header class="hero"><div class="wrap">
<p class="eyebrow">Looks · {v["explorer"].replace("_", " ")}</p>
<h1>{E(v["title"])}</h1>
<p class="lede">{E(sub)}</p>
<p class="intro">{E(v["why"])}</p>
</div></header>
<main class="wrap">
<section style="padding-top:22px"><h2>Choose a look of this map</h2>
<p class="sub">The same map and the same data in {len(rows)} looks. Tap one: the pictures change, and so do the command and the code beside
them. Only the look lines differ.</p>
<div class="looksrow">{btns}</div>
<p class="note">Now showing: <b id="lookname">{E(d0["title"])}</b></p>
<div class="chips" id="chips"></div>
</section>
<div class="two">
<div class="media">
<figure id="filmfig"><figcaption>Film · 1920 × 1080, 30 frames a second</figcaption>
<video id="film" controls muted loop playsinline preload="metadata" poster="{d0["thumb"]}" width="1280" height="720" src="{d0["mp4"]}"></video></figure>
<figure id="giffig" style="display:none"><figcaption>Animation (GIF)</figcaption><img id="gifimg" src="{d0["thumb"]}" width="640" height="360"
alt="{E(v["title"])}: the animation"></figure>
<figure><figcaption>Poster</figcaption><a id="posterlink" href="{d0["full"]}"><img id="posterimg" loading="lazy" src="{d0["poster"]}" width="1280" height="720"
alt="{E(v["title"])}: the poster"></a></figure>
<div class="under"><a id="l_png" href="{d0["full"]}">Poster (PNG)</a><a id="l_mp4" href="{d0["mp4"]}">Film (MP4)</a>
<a id="l_gif" href="{d0["gif"]}">GIF</a><a id="l_json" href="{d0["record"]}">Record of the choices (JSON)</a></div>
</div>
<div>
<p class="kicker">Make it yourself</p>
<h3>1. Install</h3>
<pre><code>{E(L.PIP)}</code></pre>
<h3>2. One line</h3>
<pre><code id="code_one">{E(d0["one"])}</code></pre>
<p class="note">Without <code>--full</code> you get a quick small version (a 1920 × 1080 poster and a 960 × 540 film) in a minute or two.</p>
<h3>3. Or the full call, to change anything</h3>
<pre><code id="code_py">{E(d0["python"])}</code></pre>
<pre><code id="code_cli">{E(d0["cli"])}</code></pre>
<div class="row">{colab_button("explorers/09_map_studio", "Open in Colab (Map Studio)")}<a class="btn" id="tostudio" href="studio.html?design={key}">Change it in the Map Studio</a></div>
<p class="note">On Colab: tap Runtime ▸ Run all, or set the form to the choices above. No key and no account are needed.</p>
<h3>Still other looks</h3>
<p class="note">Charts that fit this data: {", ".join(c.replace("_", " ") for c in can["charts"])}. Icons that fit: {", ".join(c.replace("_", " ") for c in can["icons"])}.
Any of the <a href="looks.html#themes">thirteen themes</a> can be used: change <code>theme=</code> in the call.</p>
<h3>Data</h3>
<ul class="data">{data}</ul>
<h3>Credit lines on the map</h3>
<ul class="data"><li>{E(L.AUTHOR)} <small>the default of <code>author=</code>; put your own name on your own map, or <code>author=None</code> for no line</small></li>{credits}</ul>
</div>
</div>
</main>"""
    tail = (f"<script>window.DESIGN={json.dumps(key)};window.LOOKS={json.dumps(rows, ensure_ascii=False, separators=(',', ':'))};</script>\n"
            f"<script>{ITEM_JS}</script>")
    return page(v["title"], v["why"][:300], body, "looks.html", image=f"media/looks/look_{key}_thumb.jpg", head=f"<style>{ITEM_CSS}</style>", tail=tail)


# ------------------------------------------------------------------------------------------------------ studio.html
def studio_data() -> dict:
    from gismaps import studio
    from gismaps.look import charts, sources, themes, variants

    areas = {"cyclones": ("area", {k: v[1] for k, v in sources.AREAS.items()}),
             "economy": ("region", {k: v[1] for k, v in sources.REGIONS.items()}),
             "quakes": ("region", {k: v[1] for k, v in sources.QUAKE_REGIONS.items() if k != "world"}),
             "population": ("country", {"BGD": (88.0, 92.7, 20.6, 26.7), "NGA": (2.7, 14.7, 4.2, 13.9)})}
    ex = {}
    for name in studio.explorers():
        o = studio.options(name)
        params = []
        for p, spec in o["choices"].items():
            d = spec["default"]
            params.append(dict(name=p, word=next((w for w, own in o["alias"].items() if own == p), None), default=d,
                               type="float" if isinstance(d, float) else "int" if isinstance(d, int) else "str",
                               choices=spec.get("choices"), help=spec["help"]))
        ex[name] = dict(says=o["says"], params=params, charts=o["charts"], default_chart=o["default_chart"], icons=o["icons"],
                        default_icon=o["default_icon"])
        if name in areas:
            ex[name]["area_param"], ex[name]["areas"] = areas[name]
    native = {k: dict(says=v[4], cli=v[3], words=list(v[2]), call=f"{v[0]}.{v[1]}") for k, v in studio.NATIVE.items()}
    th = [dict(name=n, title=themes.get(n).title, mood=themes.get(n).mood, says=themes.get(n).says, bg_kind=themes.get(n).bg_kind,
               palette=themes.get(n).palette) for n in themes.names()]
    pal = {}
    for n in themes.names():
        pal[n] = {p: themes.get(n, palette=p).stops("seq") for p in themes.PALETTES}
    return dict(explorers=ex, native=native, themes=th, backgrounds=list(themes.BACKGROUNDS), palettes=pal, charts=charts.SAYS,
                icons=icon_svgs(), author=studio.AUTHOR,
                designs={k: dict(variants.choices(k), title=variants.VARIANTS[k]["title"],
                                 looks=[dict(q["look"], key=q["key"], title=q["title"], thumb=q["thumb"]) for q in look_rows(k)])
                         for k in variants.names()},
                colab=L.colab_url("explorers/09_map_studio"))


def code_cases() -> list:
    """Choice sets with the code Python gives for them: the page's own code writer must give the same (check_looks.py)."""
    import random

    from gismaps import studio
    from gismaps.look import themes

    rnd = random.Random(11)
    out = []
    for name in studio.explorers():
        o = studio.options(name)
        for k in range(4):
            ch = dict(explorer=name, theme=rnd.choice(themes.names()), chart=rnd.choice(o["charts"]), icon=rnd.choice(o["icons"]),
                      outputs=rnd.choice([("poster",), ("poster", "gif"), ("poster", "gif", "video"), ("video",)]))
            for p, spec in o["choices"].items():
                if spec.get("choices") and k % 2:
                    ch[p] = rnd.choice(spec["choices"])
            if k == 1:
                ch["background"] = rnd.choice(themes.BACKGROUNDS)
                ch["palette"] = rnd.choice(list(themes.PALETTES))
            if k == 2:
                ch["orientation"] = "portrait"
                ch["author"] = "Ada O'Neil"
            if k == 3:
                ch["author"] = ""
            c = studio.code(fast=(k != 2), **ch)
            out.append(dict(choices={**ch, "fast": k != 2}, python=c["python"], cli=c["cli"]))
    return out


STUDIO_CSS = """
.stage{display:grid;grid-template-columns:minmax(0,1fr);gap:22px;margin:18px 0}
@media(min-width:1040px){.stage{grid-template-columns:minmax(0,1.08fr) minmax(0,1fr)}.codecol{position:sticky;top:60px;align-self:start;max-height:calc(100vh - 70px);overflow:auto}}
.step{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 14px 10px;margin:0 0 14px;min-width:0}
.step h3{font-size:19px;margin:0 0 8px}
.step h3 span{display:inline-block;min-width:26px;height:26px;line-height:26px;border-radius:50%;background:var(--amber);color:#1b1407;
font:bold 14px var(--sans);text-align:center;margin-right:8px}
.opts{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,150px),1fr));gap:8px}
.opt{min-height:44px;border:1px solid var(--line);border-radius:8px;background:#070b16;color:var(--ink);font:14.5px var(--sans);padding:8px 10px;
cursor:pointer;text-align:left;display:flex;flex-direction:column;gap:2px;min-width:0}
.opt small{color:var(--muted);font-size:12.5px;line-height:1.3}
.opt.on{border-color:var(--amber);box-shadow:0 0 0 1px var(--amber) inset}
.opt:disabled{opacity:.38;cursor:not-allowed}
.opt img{width:100%;border-radius:5px;display:block;aspect-ratio:16/9;object-fit:cover}
.opt.ch img{aspect-ratio:6/5}
.opt svg{width:34px;height:34px;fill:var(--ink);display:block}
.opts.ic{grid-template-columns:repeat(auto-fill,minmax(84px,1fr))}
.opts.cs{grid-template-columns:repeat(auto-fill,minmax(min(100%,112px),1fr))}
.opts.th{grid-template-columns:repeat(auto-fill,minmax(min(100%,132px),1fr))}
.fields{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,200px),1fr));gap:10px}
#map{height:260px;border-radius:8px;border:1px solid var(--line);margin:10px 0 4px;background:#070b16;z-index:1}
.codebox{position:relative;background:#070b16;border:1px solid var(--line);border-radius:8px;margin:8px 0;overflow:hidden}
.codebox .bar{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:4px 6px 4px 12px;border-bottom:1px solid var(--line);
font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.codebox .bar button{min-height:44px;min-width:64px}
.code{font:13.5px/1.6 var(--mono);color:#e7e3d8;padding:8px 0;overflow-x:auto}
.code div{padding:0 12px;white-space:pre;border-left:4px solid transparent;min-height:1.6em}
.code div.chg{background:rgba(242,179,61,.20);border-left-color:var(--amber)}
.code.wrapl div{white-space:pre-wrap;overflow-wrap:anywhere}
.what{font-size:14px;color:var(--amber);min-height:22px;margin:4px 0}
.prev{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:8px;align-items:start}
.prev img{width:100%;border-radius:8px;border:1px solid var(--line);display:block}
.swrow{display:flex;gap:8px;align-items:center;margin:8px 0;font-size:13px;color:var(--muted)}
.swrow .sw{flex:1}
.checks{display:flex;flex-wrap:wrap;gap:8px}
.checks label{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 12px;border:1px solid var(--line);border-radius:8px;
background:#070b16;margin:0;cursor:pointer;color:var(--ink);font-size:15px}
.checks input{width:18px;height:18px}
.stop{color:#ffb4a8;font-size:14px;margin:6px 0;min-height:20px}
"""

STUDIO_JS = r"""
(function(){
var S=window.STUDIO, st={explorer:'cyclones',params:{},theme:'paper_atlas',background:'theme',palette:'theme',chart:'auto',icon:'auto',
 orientation:'landscape',outputs:['poster','gif'],author:S.author,fast:true}, prev={}, map=null, rects=[];
function $(id){return document.getElementById(id);}
function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e;}
function isNative(){return !!S.native[st.explorer];}
function ex(){return S.explorers[st.explorer];}
function lit(v,type){
 if(Array.isArray(v))return '('+v.map(function(q){return JSON.stringify(q);}).join(', ')+(v.length===1?',':'')+')';
 if(typeof v==='boolean')return v?'True':'False';
 if(type==='float'){var n=Number(v);return Number.isInteger(n)?n.toFixed(1):String(n);}
 if(type==='int')return String(parseInt(v,10));
 return JSON.stringify(String(v));
}
function cliVal(v,type){
 var s=(type==='float')?lit(v,'float'):(type==='int')?lit(v,'int'):String(v);
 return (s.indexOf(' ')>=0||s==='')?'"'+s+'"':s;
}
// The code for a set of choices: the same lines, in the same order, as gismaps.studio.code() gives in Python.
function build(c){
 var lines=[['import','from gismaps import studio'],['blank',''],['open','made = studio.studio(']], cli=[], args=[];
 args.push(['explorer',c.explorer,'str']);
 if(S.native[c.explorer]){
  var nat=S.native[c.explorer];
  nat.words.forEach(function(w){if(c.params[w]!=null&&String(c.params[w])!=='')args.push([w,c.params[w],'str']);});
 }else{
  var e=S.explorers[c.explorer];
  e.params.forEach(function(p){var v=(c.params[p.name]!=null&&String(c.params[p.name])!=='')?c.params[p.name]:p.default;args.push([p.name,v,p.type]);});
  args.push(['theme',c.theme,'str']);
  if(c.background&&c.background!=='theme')args.push(['background',c.background,'str']);
  if(c.palette&&c.palette!=='theme')args.push(['palette',c.palette,'str']);
  args.push(['chart',(c.chart==='auto'||!c.chart)?e.default_chart:c.chart,'str']);
  args.push(['icon',c.icon||'auto','str']);
  if(c.orientation&&c.orientation!=='landscape')args.push(['orientation',c.orientation,'str']);
 }
 args.push(['outputs',c.outputs,'tuple']);
 if(c.author!==S.author)args.push(['author',c.author,'str']);
 if(c.fast===false)args.push(['fast',false,'bool']);
 if(S.native[c.explorer]){
  var words={area:'',dataset:'',years:''};args.forEach(function(a){words[a[0]]=a[1];});
  cli=[S.native[c.explorer].cli.replace(/\{(\w+)\}/g,function(m,k){return words[k]!=null?words[k]:'';}),'--outputs '+c.outputs.join(',')];
 }else{
  cli=['python -m gismaps.studio make'];
  args.forEach(function(a){var flag='--'+a[0].replace(/_/g,'-');
   if(a[0]==='outputs')cli.push(flag+' '+a[1].join(','));
   else if(a[0]==='fast')cli.push('--full');
   else if(a[0]==='author'&&!a[1])cli.push('--no-author');
   else cli.push(flag+' '+cliVal(a[1],a[2]));});
 }
 args.forEach(function(a){lines.push([a[0],'    '+a[0]+'='+lit(a[1],a[2])+',']);});
 lines.push(['close',')']);lines.push(['show','print(made["poster"] or made["video"] or made["gif"])']);
 return {lines:lines,python:lines.map(function(l){return l[1];}).join('\n'),cli:cli.join(' ')};
}
window.StudioCode=build;
function choices(){return {explorer:st.explorer,params:st.params,theme:st.theme,background:st.background,palette:st.palette,chart:st.chart,
 icon:st.icon,orientation:st.orientation,outputs:st.outputs.slice(),author:st.author,fast:st.fast};}
function fitsChart(k){return isNative()?false:ex().charts.indexOf(k)>=0;}
function fitsIcon(k){return isNative()?false:(k==='auto'||k==='none'||ex().icons.indexOf(k)>=0);}
function render(first){
 var c=choices(), out=build(c), box=$('py'), changed=[];
 box.innerHTML='';
 out.lines.forEach(function(l){var d=el('div',null,l[1]);if(!first&&l[0]!=='blank'&&prev[l[0]]!==l[1]){d.className='chg';
  if(['import','open','close','show'].indexOf(l[0])<0)changed.push(l[0]);}box.appendChild(d);});
 Object.keys(prev).forEach(function(k){if(!out.lines.some(function(l){return l[0]===k;})&&changed.indexOf(k)<0)changed.push(k+' (removed)');});
 prev={};out.lines.forEach(function(l){prev[l[0]]=l[1];});
 var cl=$('cli');cl.innerHTML='';var d=el('div',(!first&&cl.dataset.last!==out.cli)?'chg':null,out.cli);cl.appendChild(d);cl.dataset.last=out.cli;
 $('what').textContent=first?'Change a choice: the line that changes lights up.':(changed.length?'Changed: '+changed.join(', '):'');
 $('stop').textContent=st.outputs.length?'':'STOP - tick at least one output';
 if(st._design&&S.designs[st._design]){var dn=S.designs[st._design].looks.filter(function(l){return l.theme===st.theme&&(l.chart||'auto')===st.chart;})[0];
  pick('olook',dn?dn.key:'');}
 preview();
 try{history.replaceState(null,'','?'+query());}catch(e){}
}
function query(){var q=['explorer='+st.explorer,'theme='+st.theme,'chart='+st.chart,'icon='+st.icon];
 Object.keys(st.params).forEach(function(k){if(String(st.params[k])!=='')q.push(k+'='+encodeURIComponent(st.params[k]));});
 if(st.background!=='theme')q.push('background='+st.background);if(st.palette!=='theme')q.push('palette='+st.palette);return q.join('&');}
function preview(){
 var nat=isNative();
 $('lookwrap').style.display=nat?'none':'';
 $('natnote').style.display=nat?'':'none';
 if(nat){$('natnote').textContent='This explorer keeps its own look: theme, background, palette, chart and icon do not apply. Its call is '+S.native[st.explorer].call+'().';return;}
 var chart=(st.chart==='auto')?ex().default_chart:st.chart;
 $('pv_theme').src='media/looks/'+(st.background==='theme'?'theme_'+st.theme:'bg_'+st.theme+'_'+st.background)+'.jpg';
 $('pv_theme').alt='Sample map in the theme '+st.theme;
 $('pv_chart').style.display=(chart==='none')?'none':'';
 if(chart!=='none'){$('pv_chart').src='media/looks/chart_'+chart+'_'+st.theme+'.jpg';$('pv_chart').alt='Chart kind '+chart+' with sample numbers';}
 var t=S.themes.filter(function(q){return q.name===st.theme;})[0], pal=(st.palette==='theme')?t.palette:st.palette;
 $('pv_pal').innerHTML=S.palettes[st.theme][pal].map(function(c){return '<i style="background:'+c+'"></i>';}).join('');
 $('pv_txt').textContent=t.title+' · ground: '+(st.background==='theme'?t.bg_kind:st.background)+' · data colours: '+pal+' · chart: '+chart.replace(/_/g,' ')+' · icon: '+st.icon.replace(/_/g,' ');
}
function pick(group,val){document.querySelectorAll('[data-g="'+group+'"]').forEach(function(b){b.classList.toggle('on',b.dataset.v===val);});}
function buttons(host,group,items,onpick){
 host.innerHTML='';
 items.forEach(function(it){var b=el('button','opt'+(it.cls?' '+it.cls:''));b.type='button';b.dataset.g=group;b.dataset.v=it.v;
  if(it.html)b.innerHTML=it.html;b.appendChild(el('span',null,it.t));if(it.s)b.appendChild(el('small',null,it.s));
  if(it.off){b.disabled=true;b.title=it.off;}
  b.addEventListener('click',function(){onpick(it.v);pick(group,it.v);render();});host.appendChild(b);});
}
function dataFields(){
 var host=$('fields');host.innerHTML='';st.params={};
 if(isNative()){
  S.native[st.explorer].words.forEach(function(w){var d=el('div');var lb=el('label',null,w);var inp=el('input');inp.type='text';inp.id='p_'+w;
   inp.placeholder=(w==='area')?'a country, a city or a region':(w==='dataset')?'which data':'the years';lb.htmlFor=inp.id;
   inp.addEventListener('input',function(){st.params[w]=inp.value;render();});d.appendChild(lb);d.appendChild(inp);host.appendChild(d);});
  $('mapwrap').style.display='none';return;
 }
 ex().params.forEach(function(p){
  var d=el('div'), lb=el('label',null,p.name+(p.word?' (the general word: '+p.word+')':'')), inp;
  if(p.choices){inp=el('select');p.choices.forEach(function(c){var o=el('option',null,String(c));o.value=String(c);if(String(c)===String(p.default))o.selected=true;inp.appendChild(o);});}
  else{inp=el('input');inp.type='text';inp.value=String(p.default);if(p.type!=='str')inp.inputMode='decimal';}
  inp.id='p_'+p.name;lb.htmlFor=inp.id;inp.title=p.help;
  inp.addEventListener(p.choices?'change':'input',function(){st.params[p.name]=inp.value;if(p.name===ex().area_param)drawAreas();render();});
  d.appendChild(lb);d.appendChild(inp);d.appendChild(el('div','note',p.help));host.appendChild(d);});
 $('mapwrap').style.display=ex().areas?'':'none';
 if(ex().areas)setTimeout(drawAreas,0);
}
function areaNow(){var e=ex();return st.params[e.area_param]||String(e.params.filter(function(p){return p.name===e.area_param;})[0].default);}
function norm(l){return ((l+180)%360+360)%360-180;}
function drawAreas(){
 if(typeof L==='undefined'){$('map').textContent='The map could not be loaded (no connection to the map library). Use the list above: it holds the same areas.';$('map').style.padding='12px';return;}
 if(!map){map=L.map('map',{worldCopyJump:true,scrollWheelZoom:false}).setView([10,60],1);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:8,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
  map.on('click',function(ev){var e=ex();if(!e.areas)return;var best=null,size=1e9,lon=norm(ev.latlng.lng),lat=ev.latlng.lat;
   Object.keys(e.areas).forEach(function(k){var b=e.areas[k];[lon,lon+360,lon-360].forEach(function(x){
    if(x>=b[0]&&x<=b[1]&&lat>=b[2]&&lat<=b[3]){var a=(b[1]-b[0])*(b[3]-b[2]);if(a<size){size=a;best=k;}}});});
   if(best){st.params[e.area_param]=best;$('p_'+e.area_param).value=best;drawAreas();render();$('maphint').textContent='Chosen on the map: '+best;}
   else{$('maphint').textContent='No area of this explorer covers that point. The boxes show the areas there are.';}});}
 rects.forEach(function(r){map.removeLayer(r);});rects=[];
 var e=ex(), cur=areaNow(), fit=null;
 Object.keys(e.areas).forEach(function(k){var b=e.areas[k];var r=L.rectangle([[b[2],b[0]],[b[3],b[1]]],{color:k===cur?'#f2b33d':'#56B4E9',weight:k===cur?3:1,
  fillOpacity:k===cur?0.18:0.04,interactive:false}).addTo(map);rects.push(r);if(k===cur)fit=r.getBounds();});
 map.invalidateSize();if(fit)map.fitBounds(fit.pad(0.6));
}
function lookButtons(){
 buttons($('themes'),'theme',S.themes.map(function(t){return {v:t.name,t:t.title,cls:'th',html:'<img loading="lazy" alt="" src="media/looks/theme_'+t.name+'.jpg" width="960" height="540">'};}),function(v){st.theme=v;});
 pick('theme',st.theme);
 var nat=isNative();
 var cs=[{v:'auto',t:'auto',s:nat?'':'the usual: '+ex().default_chart.replace(/_/g,' ')},{v:'none',t:'none',s:'no chart'}];
 Object.keys(S.charts).forEach(function(k){cs.push({v:k,t:k.replace(/_/g,' '),cls:'ch',html:'<img loading="lazy" alt="" src="media/looks/chart_'+k+'_nordic_light.jpg" width="384" height="320">',
  off:fitsChart(k)?null:'This data cannot fill this chart'});});
 if(st.chart!=='auto'&&st.chart!=='none'&&!fitsChart(st.chart))st.chart='auto';
 buttons($('charts'),'chart',cs,function(v){st.chart=v;});pick('chart',st.chart);
 var is=[{v:'auto',t:'auto',s:nat?'':'its own: '+String(ex().default_icon).replace(/_/g,' ')},{v:'none',t:'none',s:'no icon'}];
 Object.keys(S.icons).forEach(function(k){is.push({v:k,t:k.replace(/_/g,' '),html:'<svg viewBox="0 0 100 100" aria-hidden="true"><path d="'+S.icons[k]+'"/></svg>',
  off:fitsIcon(k)?null:'This icon does not fit this explorer'});});
 if(!fitsIcon(st.icon))st.icon='auto';
 buttons($('icons'),'icon',is,function(v){st.icon=v;});pick('icon',st.icon);
}
function otherLooks(){
 var d=st._design?S.designs[st._design]:null, on=!!(d&&d.explorer===st.explorer);
 $('otherwrap').style.display=on?'':'none';
 if(!on)return;
 $('othername').textContent=d.title;
 buttons($('otherlooks'),'olook',d.looks.map(function(l){return {v:l.key,t:l.title,s:String(l.chart).replace(/_/g,' '),cls:'th',
  html:'<img loading="lazy" alt="" src="'+l.thumb+'" width="640" height="360">'};}),function(v){
   var l=d.looks.filter(function(x){return x.key===v;})[0];
   st.theme=l.theme;st.chart=l.chart||'auto';st.icon=l.icon||'auto';st.background=l.background||'theme';st.palette=l.palette||'theme';
   $('background').value=st.background;$('palette').value=st.palette;pick('theme',st.theme);pick('chart',st.chart);pick('icon',st.icon);});
 var now=d.looks.filter(function(l){return l.theme===st.theme&&(l.chart||'auto')===st.chart;})[0];
 pick('olook',now?now.key:'');
}
function useDesign(des,lookKey){
 var d=S.designs[des];if(!d)return;
 var l=d.looks.filter(function(x){return x.key===lookKey;})[0]||d.looks[0]||d;
 st._design=des;st.explorer=d.explorer;st.theme=l.theme;st.chart=l.chart||'auto';st.icon=l.icon||'auto';
 st.background=l.background||'theme';st.palette=l.palette||'theme';st._preset=d;
}
function applyPreset(){
 if(st._preset&&!isNative()){ex().params.forEach(function(p){if(st._preset[p.name]!=null){st.params[p.name]=String(st._preset[p.name]);
  var i=$('p_'+p.name);if(i)i.value=String(st._preset[p.name]);}});}
}
function init(){
 var q=new URLSearchParams(location.search), des=q.get('design');
 var ds=$('design');var o0=el('option',null,'no: I choose everything myself');o0.value='';ds.appendChild(o0);
 Object.keys(S.designs).forEach(function(k){var o=el('option',null,S.designs[k].title);o.value=k;ds.appendChild(o);});
 ds.addEventListener('change',function(){if(!ds.value){st._design=null;otherLooks();return;}
  useDesign(ds.value,null);pick('explorer',st.explorer);dataFields();applyPreset();lookButtons();
  $('background').value=st.background;$('palette').value=st.palette;if(ex().areas)setTimeout(drawAreas,0);otherLooks();render();});
 if(des&&S.designs[des]){useDesign(des,q.get('look'));ds.value=des;}
 if(q.get('explorer')&&(S.explorers[q.get('explorer')]||S.native[q.get('explorer')]))st.explorer=q.get('explorer');
 if(q.get('theme')&&S.themes.some(function(t){return t.name===q.get('theme');}))st.theme=q.get('theme');
 ['chart','icon','background','palette'].forEach(function(k){if(q.get(k))st[k]=q.get(k);});
 var exs=Object.keys(S.explorers).map(function(k){return {v:k,t:k.replace(/_/g,' '),s:S.explorers[k].says};});
 buttons($('explorers'),'explorer',exs,function(v){st.explorer=v;setExplorer();});
 var nats=Object.keys(S.native).map(function(k){return {v:k,t:k.replace(/_/g,' '),s:S.native[k].says};});
 buttons($('natives'),'explorer',nats,function(v){st.explorer=v;setExplorer();});
 pick('explorer',st.explorer);
 var bs=$('background'), ps=$('palette');
 ['theme'].concat(S.backgrounds).forEach(function(k){var o=el('option',null,k==='theme'?"the theme's own":k);o.value=k;bs.appendChild(o);});
 ['theme'].concat(Object.keys(S.palettes[st.theme])).forEach(function(k){var o=el('option',null,k==='theme'?"the theme's own":k);o.value=k;ps.appendChild(o);});
 bs.value=st.background;ps.value=st.palette;
 bs.addEventListener('change',function(){st.background=bs.value;render();});ps.addEventListener('change',function(){st.palette=ps.value;render();});
 $('orientation').addEventListener('change',function(){st.orientation=this.value;render();});
 $('author').value=S.author;$('author').addEventListener('input',function(){st.author=this.value.trim();render();});
 $('full').addEventListener('change',function(){st.fast=!this.checked;render();});
 document.querySelectorAll('input[data-out]').forEach(function(cb){cb.addEventListener('change',function(){
  st.outputs=['poster','gif','video'].filter(function(k){return document.querySelector('input[data-out="'+k+'"]').checked;});render();});});
 document.querySelectorAll('button[data-copy]').forEach(function(b){b.addEventListener('click',function(){
  var txt=(b.dataset.copy==='py')?build(choices()).python:build(choices()).cli;
  function done(){var o=b.textContent;b.textContent='Copied';setTimeout(function(){b.textContent=o;},1400);}
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).then(done,function(){fallback();});}else{fallback();}
  function fallback(){var ta=el('textarea');ta.value=txt;document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done();}catch(e){}document.body.removeChild(ta);}});});
 $('wrapbtn').addEventListener('click',function(){$('py').classList.toggle('wrapl');$('cli').classList.toggle('wrapl');});
 setExplorer(true);
 applyPreset();
 q.forEach(function(v,k){var i=$('p_'+k);if(i){i.value=v;st.params[k]=v;}});
 if(!isNative()&&ex().areas)setTimeout(drawAreas,0);
 otherLooks();
 render(true);
}
function setExplorer(first){dataFields();lookButtons();if(!first){otherLooks();render();}}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
"""


def studio_page() -> str:
    data = studio_data()
    body = f"""
<header class="hero"><div class="wrap">
<p class="eyebrow">Map Studio</p>
<h1>Choose a map. <em>Watch the code write itself.</em></h1>
<p class="lede">Pick the kind of map, its data, the place and the years, then a theme, a chart and an icon. The Python call and the one-line
command for exactly those choices are written beside the form, and the line you just changed lights up.</p>
<p class="intro">Copy the code into a notebook or a terminal, or open the Map Studio notebook on Google Colab and set its form to the same
choices: it prints the same code, runs it and shows the poster, the GIF and the video. No key and no account are needed.</p>
<div class="row">{colab_button("explorers/09_map_studio", "Open the Map Studio notebook in Colab")}<a class="btn" href="looks.html">See every theme, chart and icon</a></div>
</div></header>
<main class="wrap">
<div class="stage">
<div>
<div class="step"><h3><span>1</span>The kind of map</h3>
<div class="fields" style="margin-bottom:10px"><div><label for="design">start from a ready-made map (optional)</label><select id="design"></select></div></div>
<div class="opts" id="explorers"></div>
<p class="note">These explorers of the other tutorials keep their own look. The studio passes the call on to them:</p>
<div class="opts" id="natives"></div></div>
<div class="step"><h3><span>2</span>The data, the place, the years</h3>
<div class="fields" id="fields"></div>
<div id="mapwrap"><div id="map" role="application" aria-label="Map of the areas of this explorer"></div>
<p class="note" id="maphint">Tap the map inside a box to choose that area (the list above holds the same areas).</p></div></div>
<div id="lookwrap">
<div class="step" id="otherwrap" style="display:none"><h3>Other looks of this map</h3>
<p class="note">Looks already made for <b id="othername"></b>. Tap one to take its theme, chart and icon; the code follows.</p>
<div class="opts th" id="otherlooks"></div></div>
<div class="step"><h3><span>3</span>The theme</h3><div class="opts th" id="themes"></div>
<div class="fields" style="margin-top:10px"><div><label for="background">background (the kind of ground)</label><select id="background"></select></div>
<div><label for="palette">palette (the data colours)</label><select id="palette"></select></div></div></div>
<div class="step"><h3><span>4</span>The chart beside the map</h3><div class="opts cs" id="charts"></div>
<p class="note">Greyed kinds cannot be filled by this explorer's data (a wind rose needs directions; a bump chart needs ranks over time).</p></div>
<div class="step"><h3><span>5</span>The icon</h3><div class="opts ic" id="icons"></div></div>
</div>
<p class="note step" id="natnote" style="display:none"></p>
<div class="step"><h3><span>6</span>The outputs</h3>
<div class="checks"><label><input type="checkbox" data-out="poster" checked> poster (PNG)</label><label><input type="checkbox" data-out="gif" checked> GIF</label>
<label><input type="checkbox" data-out="video"> video (MP4)</label><label><input type="checkbox" id="full"> full size</label></div>
<div class="fields" style="margin-top:10px"><div><label for="orientation">orientation</label><select id="orientation"><option value="landscape">landscape 16:9</option>
<option value="portrait">portrait 9:16</option></select></div>
<div><label for="author">author (the name in "Map created by ..."; empty = no line)</label><input type="text" id="author" autocomplete="name"></div></div>
<p class="stop" id="stop"></p></div>
</div>
<div class="codecol">
<div class="step"><h3>Your code</h3>
<p class="what" id="what" aria-live="polite"></p>
<div class="codebox"><div class="bar"><span>Python</span><span><button class="btn" type="button" id="wrapbtn">Wrap</button> <button class="btn" type="button" data-copy="py">Copy</button></span></div>
<div class="code" id="py" aria-label="Python code for your choices"></div></div>
<div class="codebox"><div class="bar"><span>Terminal</span><button class="btn" type="button" data-copy="cli">Copy</button></div>
<div class="code wrapl" id="cli" aria-label="Command line for your choices"></div></div>
<pre><code>{E(L.PIP)}</code></pre>
<div class="row">{colab_button("explorers/09_map_studio")}<a class="btn" href="{L.BLOB}/tutorials/explorers/09_map_studio.ipynb" target="_blank" rel="noopener">The notebook, executed</a></div>
<p class="note">In the notebook, set the form to these choices and tap Runtime ▸ Run all, or paste the Python code into a new cell after the setup cell.</p>
</div>
<div class="step"><h3>What the look is like</h3>
<div class="prev"><img id="pv_theme" src="media/looks/theme_paper_atlas.jpg" width="960" height="540" alt="Sample map in the chosen theme">
<img id="pv_chart" src="media/looks/chart_ridgeline_paper_atlas.jpg" width="384" height="320" alt="The chosen chart with sample numbers"></div>
<div class="swrow"><span>data colours, low to high</span><div class="sw" id="pv_pal"></div></div>
<p class="note" id="pv_txt"></p>
<p class="note">A preview of the look only: the sample map is the storms of the Bay of Bengal (IBTrACS v04r01, NOAA NCEI; Natural Earth) and the
chart uses sample numbers. Your own map is drawn when you run the code.</p>
</div>
</div>
</div>
<section><h2>What the choices mean</h2>
<div class="tablewrap"><table><tr><th>Choice</th><th>What it is</th></tr>
<tr><td><code>explorer</code></td><td>the kind of map. Eleven are drawn by the studio in any theme; seven others keep their own look.</td></tr>
<tr><td><code>dataset</code>, <code>area</code>, <code>years</code></td><td>the general words for which data, where and when. Each explorer has its own words (shown in step 2); both are accepted.</td></tr>
<tr><td><code>theme</code></td><td>the look: ground, colours, fonts, frame, data colours.</td></tr>
<tr><td><code>background</code>, <code>palette</code></td><td>replace the theme's kind of ground, or its data colours, and keep the rest.</td></tr>
<tr><td><code>chart</code></td><td>the chart beside the map; <code>auto</code> is the explorer's usual one.</td></tr>
<tr><td><code>icon</code></td><td>the icon on what moves and in the key; <code>auto</code> is the explorer's own (the cyclone symbol turns the right way for its hemisphere).</td></tr>
<tr><td><code>outputs</code></td><td>any of poster, gif, video. Without <code>fast=False</code> they are quick small versions.</td></tr>
<tr><td><code>author</code></td><td>the name in "Map created by ...". The data credits always stay on the map.</td></tr></table></div>
</section>
</main>"""
    head = ('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">\n'
            f"<style>{STUDIO_CSS}</style>")
    tail = ('<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>\n'
            f"<script>window.STUDIO={json.dumps(data, ensure_ascii=False, separators=(',', ':'))};</script>\n<script>{STUDIO_JS}</script>")
    return page("Map Studio: choose a map and get its code",
                "Pick the kind of map, the data, the place, the years, a theme, a chart and an icon: the Python code and the command for those choices are written live.",
                body, "studio.html", head=head, tail=tail)


# -------------------------------------------------------------------------------------------------------------- tiles
def tiles() -> tuple[list, dict]:
    from gismaps.look import themes, variants

    flat = [dict(href="studio.html", img="media/looks/theme_blueprint.jpg", title="Map Studio",
                 sub="Choose the kind of map, the data, the place, the years, a theme, a chart and an icon: the code for your choices is written as you choose.",
                 kicker="Explorer", id="studio"),
            dict(href="looks.html", img="media/looks/theme_paper_atlas.jpg", title="Looks: themes, charts, icons",
                 sub="Thirteen themes, fifteen kinds of chart and twenty-eight icons for every map of the studio.", kicker="Gallery", id="looks")]
    presets = []
    for k, v in variants.VARIANTS.items():
        t = themes.get(v["theme"]).title
        flat.append(dict(href=f"item-look-{k}.html", img=f"media/looks/look_{k}_thumb.jpg", title=v["title"],
                         sub=f"{t} · {v.get('chart', 'none').replace('_', ' ')}" + (f" · {v['icon'].replace('_', ' ')} icon" if v.get("icon") else ""),
                         kicker=f"Looks · {v['explorer'].replace('_', ' ')}", id=f"item-look-{k}"))
        presets.append(dict(kind="preset", id=f"look-{k}", title=v["title"], subtitle=v["why"], kicker=f"Looks · {t}",
                            thumbnail=f"media/looks/look_{k}_thumb.jpg", poster=f"media/looks/look_{k}_1280.jpg", video=f"media/looks/look_{k}.mp4",
                            gif=f"media/looks/look_{k}.gif", link=f"item-look-{k}.html", colab=L.colab_url("explorers/09_map_studio"),
                            command=f"python -m gismaps.look make --variant {k} --outputs poster,gif,video",
                            explorer=v["explorer"], theme=v["theme"], chart=v.get("chart", "none"), icon=v.get("icon", "none")))
    site = dict(
        about="Tiles of the looks section (Map Studio, the looks gallery and thirteen designs) for docs/index.html. Paths are relative to docs/.",
        section=dict(id="looks", title="Looks and the Map Studio",
                     subtitle="The same data as an atlas plate, a blueprint, a two-ink print or lights on a night map: thirteen themes, fifteen "
                              "kinds of chart, twenty-eight icons, and a studio that writes the code for the combination you choose.",
                     link="looks.html", thumbnail="media/looks/theme_paper_atlas.jpg"),
        tiles=[dict(kind="explorer", id="studio", title="Map Studio",
                    subtitle="Choose the kind of map, the data, the place, the years, a theme, a chart and an icon: the code for your choices is written as you choose.",
                    thumbnail="media/looks/theme_blueprint.jpg", link="studio.html", colab=L.colab_url("explorers/09_map_studio"),
                    notebook="tutorials/explorers/09_map_studio.ipynb",
                    command="python -m gismaps.studio make --explorer cyclones --area bay_of_bengal --theme paper_atlas --chart ridgeline --outputs poster,gif,video",
                    chooser=["explorer: animals, cyclones, storm, population, economy, vortex, quakes, air, river, pressure, sea ice",
                             "dataset, area (list or a tap on the map), years", "theme (13), background (8), palette (11)", "chart (15 kinds; only those that fit)",
                             "icon (28)", "landscape 16:9 or portrait 9:16", "poster, GIF, video"],
                    presets=[f"item-look-{k}.html" for k in variants.names()]),
               dict(kind="gallery", id="looks", title="Looks: themes, charts, icons",
                    subtitle="Every theme on one sample map, every chart kind and the icon sheet.", thumbnail="media/looks/theme_paper_atlas.jpg",
                    link="looks.html", colab=L.colab_url("explorers/08_looks"), notebook="tutorials/explorers/08_looks.ipynb",
                    command="python -m gismaps.look list"),
               *presets])
    return flat, site


def collect(src, log=print) -> None:
    """Copy the media of the designs from a render folder into ``docs/media/looks`` (the film as its smaller web copy,
    the poster as PNG plus a 1280-pixel JPEG) ."""
    import shutil

    from PIL import Image

    from gismaps.look import variants

    src = Path(src)
    MEDIA.mkdir(parents=True, exist_ok=True)
    for k in variants.names():
        if not (src / f"look_{k}.png").is_file():
            log(f"missing: {k}")
            continue
        shutil.copyfile(src / f"look_{k}.png", MEDIA / f"look_{k}.png")
        shutil.copyfile(src / f"look_{k}_web.mp4", MEDIA / f"look_{k}.mp4")
        for end in (".gif", ".json", "_thumb.jpg"):
            shutil.copyfile(src / f"look_{k}{end}", MEDIA / f"look_{k}{end}")
        im = Image.open(src / f"look_{k}.png").convert("RGB")
        im.thumbnail((1280, 1280))
        im.save(MEDIA / f"look_{k}_1280.jpg", quality=86, optimize=True)
        for q in variants.looks(k)[1:]:                       # the other looks: JPEG posters (the PNGs are large), GIF, record, film
            stem = f"look_{k}__{q['key']}"
            if not (src / f"{stem}.png").is_file():
                continue
            im = Image.open(src / f"{stem}.png").convert("RGB")
            big = im.copy()
            big.thumbnail((2560, 2560))
            big.save(MEDIA / f"{stem}.jpg", quality=88, optimize=True)
            im.thumbnail((1280, 1280))
            im.save(MEDIA / f"{stem}_1280.jpg", quality=86, optimize=True)
            for end in (".gif", ".json", "_thumb.jpg"):
                if (src / f"{stem}{end}").is_file():              # (most other looks are posters only: render budget)
                    shutil.copyfile(src / f"{stem}{end}", MEDIA / f"{stem}{end}")
            if (src / f"{stem}_web.mp4").is_file():
                shutil.copyfile(src / f"{stem}_web.mp4", MEDIA / f"{stem}.mp4")
    log("media collected")


def write_pages(log=print) -> None:
    from gismaps.look import variants

    (DOCS / "looks.html").write_text(looks_page(), encoding="utf-8")
    (DOCS / "studio.html").write_text(studio_page(), encoding="utf-8")
    for k in variants.names():
        (DOCS / f"item-look-{k}.html").write_text(item_page(k), encoding="utf-8")
    flat, site = tiles()
    (DOCS / "tiles").mkdir(exist_ok=True)
    (DOCS / "tiles" / "looks.json").write_text(json.dumps(flat, indent=1, ensure_ascii=False), encoding="utf-8")
    (ROOT / "SITE_TILES.json").write_text(json.dumps(site, indent=1, ensure_ascii=False), encoding="utf-8")
    (DOCS / "data").mkdir(exist_ok=True)
    (DOCS / "data" / "studio_code_cases.json").write_text(json.dumps(code_cases(), indent=0, ensure_ascii=False), encoding="utf-8")
    log(f"pages: looks.html, studio.html, {len(variants.names())} item pages; tiles: docs/tiles/looks.json, SITE_TILES.json")


if __name__ == "__main__":
    if "--tutorials" in sys.argv:
        tutorial_pages()
        raise SystemExit
    if "--collect" in sys.argv:
        collect(sys.argv[sys.argv.index("--collect") + 1])
    if "--pages" not in sys.argv:
        pictures()
    write_pages()
