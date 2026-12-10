"""The land-cover, land-cover change and flood before/after explorers on the site.

    python tools/landcover_site.py --media DIR      # full-size outputs of DIR -> docs/media/explore/ (web copies)
    python tools/landcover_site.py                  # docs/explore-landcover*.html, explore-flood-before-after.html, item pages, tiles
    python tools/landcover_site.py --notebooks [31|32|33] [--no-exec]   # tutorials/explorers/3[123]_*.ipynb (+ Colab twins)
    python tools/landcover_site.py --pages          # docs/tutorials/3[123]_*.html (the notebooks as pages)

``DIR`` holds per preset ``<explorer>_<key>.*`` and per look ``<explorer>_<key>_<theme>.*`` as written by
``python -m gismaps.landcover`` / ``python -m gismaps.floodchange`` with ``--name``. Numbers on the pages come from
the JSON records. ``docs/index.html`` is not touched.
"""
from __future__ import annotations

import html
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MEDIA = DOCS / "media" / "explore"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import catalog as cat  # noqa: E402

PIP = 'pip install "gismaps @ git+https://github.com/shammun/gis-map-tutorials" pystac-client planetary-computer rasterio earthengine-api'
EXTRA = "pystac-client planetary-computer rasterio earthengine-api"
THEMES = ["classic_dark", "paper_atlas", "ocean_deep", "blueprint", "risograph", "pastel_morning", "nordic_light", "sand_terracotta", "night_satellite",
          "mono_newspaper", "tropical", "ink_wash", "chalkboard"]

X = {
    "landcover": dict(
        page="explore-landcover.html", name="Land cover of any place", nav="Land cover", stem="explorers/31_landcover", custom="explorers/31_landcover_custom",
        kicker="Land cover", default="bangladesh",
        sub="Any country, region or point: what covers the land in the newest year, in eight classes, with the area of each.",
        entry=dict(n="Explorer 31", title="Land cover and land use", pip=EXTRA,
                   one="Maps the land cover of a country, a region or a point and radius for one year (the newest by default) from Esri | Impact Observatory, "
                       "ESA WorldCover, Dynamic World, MODIS or ESA CCI, in eight common classes, with the area of each class; every step shown."),
        centry=dict(n="Explorer 31b", title="Land cover · make your own", pip=EXTRA,
                    one="The workshop of the land-cover explorer: place, product, year and look in a form; it prints the code and the command, runs them and shows the map.")),
    "landchange": dict(
        page="explore-landcover-change.html", name="Land cover change over time", nav="Land cover change", stem="explorers/32_landcover_change",
        custom="explorers/32_landcover_change_custom", kicker="Land cover change", default="dhaka",
        sub="A slider through the years, the years side by side with the change map, small multiples and a Sankey of what became what.",
        entry=dict(n="Explorer 32", title="Land cover change over time", pip=EXTRA,
                   one="Compares the land cover of a place through the years: a slider film (one sweep per year, then first against last), a slider poster, "
                       "the first and last year side by side with the change map and a Sankey of what became what, and small multiples."),
        centry=dict(n="Explorer 32b", title="Land cover change · make your own", pip=EXTRA,
                    one="The workshop of the change explorer: place, product, years, the class to follow and the look in a form; it prints the code and runs it.")),
    "floodchange": dict(
        page="explore-flood-before-after.html", name="A flood before and after", nav="Flood before/after", stem="explorers/33_flood_before_after",
        custom="explorers/33_flood_before_after_custom", kicker="Flood · before and after", default="sylhet_2022",
        sub="Sentinel-1 radar or Sentinel-2 pictures from before and after a flood: a slider film, and before | after | flood extent side by side.",
        entry=dict(n="Explorer 33", title="A flood before and after", pip=EXTRA,
                   one="Shows a flood with a slider (before left of the line, after right of it) and as a static poster (before, after and the flood extent "
                       "side by side, km² per district), from Sentinel-1 radar change detection or Sentinel-2 with a water index."),
        centry=dict(n="Explorer 33b", title="A flood before and after · make your own", pip=EXTRA,
                    one="The workshop: a flood from the open databases or your own place and dates, radar or optical, the look; it prints the code and runs it.")),
}
READ = {
    "landcover": ["Each colour is one of eight common classes (the key); the bars give the area of each class and its share of the map.",
                  "The classes come from a machine-learning classification of satellite pictures: right for most cells, wrong for some (a field after harvest can be called bare ground).",
                  "Cells are larger than the product's 10 m when the map is large (the grid size is printed): small features merge into their neighbours.",
                  "Each product has its own classes; the table in notebook 31 says how they were joined. Compare years of the same product, never across products."],
    "landchange": ["In the film and on the slider poster the left of the line is the earlier year and the right the later year; the chips name them.",
                   "On the side-by-side poster the third map keeps only the cells that changed class, in their new colour; everything else is pale.",
                   "The Sankey joins each class of the first year (left) to the classes of the same cells in the last year (right); ribbon width = area. Pale ribbons kept their class.",
                   "Every year is classified on its own, so some cells flip between similar classes even where nothing changed: trust trends over several years more than one year's jump."],
    "floodchange": ["Left of the line: before; right of the line: after. The chips give the dates of the pictures.",
                    "Orange is new water (for Derna: the scar of the flood); pale blue is water that was already there before; deep blue is permanent water (JRC Global Surface Water).",
                    "Radar sees through cloud but not water under trees or between buildings; optical pictures see colours but not through cloud: the area 'seen' is printed.",
                    "New water includes seasonal water (rice fields, wetlands filling) that was not there in the picture before: it is not a count of damage."],
}
SRC_LAND = [("Esri | Impact Observatory 10 m annual land use / land cover", "https://livingatlas.arcgis.com/landcoverexplorer", "CC BY 4.0; Karra et al. (2021)"),
            ("ESA WorldCover 10 m (2020 v100, 2021 v200)", "https://esa-worldcover.org", "CC BY 4.0; © ESA WorldCover project, contains modified Copernicus Sentinel data"),
            ("Dynamic World V1 (Google, World Resources Institute)", "https://dynamicworld.app", "CC BY 4.0; Brown et al. (2022)"),
            ("MODIS MCD12Q1 v6.1 land cover (NASA LP DAAC)", "https://doi.org/10.5067/MODIS/MCD12Q1.061", "NASA open data; Friedl and Sulla-Menashe (2022)"),
            ("ESA CCI Land Cover 1992-2020 (via Microsoft Planetary Computer)", "https://www.esa-landcover-cci.org", "ESA CCI / C3S licence, free with citation"),
            ("Microsoft Planetary Computer (no-key route)", "https://planetarycomputer.microsoft.com", "STAC catalogue, anonymous reading"),
            ("Google Earth Engine (optional route)", "https://earthengine.google.com", "free for noncommercial use with a registered Cloud project")]
SRC_FLOOD = [("Sentinel-1 (ESA, Copernicus): RTC on the Planetary Computer, GRD in Earth Engine", "https://sentinels.copernicus.eu/web/sentinel/missions/sentinel-1",
              "free, full and open; \"Contains modified Copernicus Sentinel data <year>\""),
             ("Sentinel-2 Level-2A (ESA, Copernicus) on the Planetary Computer", "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a",
              "free, full and open; \"Contains modified Copernicus Sentinel data <year>\""),
             ("JRC Global Surface Water v1.4", "https://global-surface-water.appspot.com/", "\"Source: EC JRC/Google\"; Pekel et al. (2016)"),
             ("Copernicus DEM GLO-30", "https://dataspace.copernicus.eu", "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the EU and ESA"),
             ("Flood events: GDACS, DFO Flood Observatory, Copernicus EMS (via gismaps.sar.catalogue)", "https://www.gdacs.org/", "each source's own terms")]
NE = ("Natural Earth (coast, borders); geoBoundaries (district lines and names)", "https://www.geoboundaries.org/", "Natural Earth: public domain; geoBoundaries: each country's layer under its licence, printed on the map")


def esc(t) -> str:
    return html.escape(str(t), quote=True)


def module(kind):
    if kind == "floodchange":
        from gismaps.floodchange import explore
    else:
        from gismaps.landcover import explore
    return explore


def presets(kind) -> dict:
    E = module(kind)
    if kind == "floodchange":
        return {k: E.preset_choices(k) for k in E.PRESETS}
    want = "map" if kind == "landcover" else "change"
    return {k: v for k, v in E.PRESETS.items() if v["kind"] == want}


def prefix(kind) -> str:
    return "floodchange" if kind == "floodchange" else "landcover"


def stem_of(kind, key, theme=None) -> str:
    return f"{prefix(kind)}_{key}" + (f"_{theme}" if theme else "")


def facts(kind, key, theme=None):
    f = MEDIA / f"{stem_of(kind, key, theme)}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def colab(kind, custom=False) -> str:
    return f"{cat.COLAB}/tutorials/{X[kind]['custom' if custom else 'stem']}_colab.ipynb"


def ffmpeg() -> str:
    from gismaps.look.mapkit import ffmpeg_exe

    return ffmpeg_exe()


# ----------------------------------------------------------------------------------------------------------- media
def import_media(src: Path) -> None:
    """Full-size outputs -> web copies: main poster JPG (2560 + 800 px; looks 1600 + 800), extra posters, a 16:10
    thumbnail, a 1280 px MP4, the GIF, the record, the interactive page with its pictures."""
    from PIL import Image

    MEDIA.mkdir(parents=True, exist_ok=True)
    for kind in X:
        E = module(kind)
        for key in presets(kind):
            for theme in [None] + list(E.VARIANTS.get(key, ())):
                s = stem_of(kind, key, theme)
                base = src / s
                if not base.with_suffix(".json").exists():
                    print("no", s)
                    continue
                main = base.with_suffix(".png") if (base.with_suffix(".png")).exists() else src / f"{s}_slider_poster.png"
                if not main.exists():
                    print("no poster", s)
                    continue
                im = Image.open(main).convert("RGB")
                w, h = im.size
                big = 1600 if theme else 2560
                im.resize((big, round(big * h / w)), Image.LANCZOS).save(MEDIA / f"{s}.jpg", quality=87, optimize=True)
                im.resize((800, round(800 * h / w)), Image.LANCZOS).save(MEDIA / f"{s}_800.jpg", quality=86, optimize=True)
                k = w / 1920
                im.crop((round(110 * k), round(214 * k), round((110 + 1030) * k), round((214 + 644) * k))).resize((480, 300), Image.LANCZOS).save(
                    MEDIA / f"{s}_thumb.jpg", quality=84, optimize=True)
                for extra in ("pair", "multiples", "slider_poster"):
                    p = src / f"{s}_{extra}.png"
                    if p.exists() and p != main:
                        e = Image.open(p).convert("RGB")
                        e.resize((big, round(big * e.size[1] / e.size[0])), Image.LANCZOS).save(MEDIA / f"{s}_{extra}.jpg", quality=86, optimize=True)
                        e.resize((800, round(800 * e.size[1] / e.size[0])), Image.LANCZOS).save(MEDIA / f"{s}_{extra}_800.jpg", quality=86, optimize=True)
                mp4 = src / f"{s}_slider.mp4"
                if mp4.exists():
                    subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", str(mp4), "-vf", "scale=1280:-2:flags=lanczos", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                                    "-crf", "26", "-preset", "slow", "-movflags", "+faststart", "-an", str(MEDIA / f"{s}.mp4")], check=True)
                tl = src / f"{s}_timelapse.mp4"
                if tl.exists():
                    subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", str(tl), "-vf", "scale=1280:-2:flags=lanczos", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                                    "-crf", "26", "-preset", "slow", "-movflags", "+faststart", "-an", str(MEDIA / f"{s}_timelapse.mp4")], check=True)
                    if tl.with_suffix(".gif").exists():
                        (MEDIA / f"{s}_timelapse.gif").write_bytes(tl.with_suffix(".gif").read_bytes())
                gif = src / f"{s}_slider.gif"
                if gif.exists():
                    (MEDIA / f"{s}.gif").write_bytes(gif.read_bytes())
                (MEDIA / f"{s}.json").write_bytes(base.with_suffix(".json").read_bytes())
                page = base.with_suffix(".html")
                if page.exists():
                    text = page.read_text(encoding="utf-8")
                    for pic in src.glob(f"{s}_*"):
                        if pic.suffix in (".png", ".jpg") and pic.name in text:
                            im2 = Image.open(pic).convert("RGB")
                            if im2.width > 1600:
                                im2 = im2.resize((1600, round(1600 * im2.height / im2.width)), Image.LANCZOS)
                            nm = pic.stem + "_web.jpg" if pic.suffix == ".png" else pic.name
                            im2.save(MEDIA / nm, quality=88, optimize=True)
                            text = text.replace(pic.name, nm)
                    (MEDIA / f"{s}_view.html").write_text(text, encoding="utf-8", newline="\n")
                print(f"media: {s}: " + " ".join(f"{p.name.split(s)[-1] or p.suffix} {p.stat().st_size / 1e6:.2f} MB" for p in sorted(MEDIA.glob(f"{s}.*"))))


# ------------------------------------------------------------------------------------------------------------ pages
def head(title, desc, image) -> str:
    css = (ROOT / "tools" / "landcover_page.css").read_text(encoding="utf-8")
    nav = "".join(f'<a href="{x["page"]}">{x["nav"]}</a>' for x in X.values())
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · GIS map tutorials</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="Shammunul Islam">
<meta property="og:title" content="{esc(title)} · GIS map tutorials">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{cat.PAGES}/{image}">
<style>
{css}
.xvals{{position:relative}}.xvals .btn{{position:absolute;top:8px;right:8px;min-height:44px;padding:0 14px;font-size:14px}}
.xvals pre{{padding-right:86px;white-space:pre-wrap;overflow-wrap:anywhere}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}
.hint{{font-size:14.5px;color:var(--muted);margin:6px 0 0}}.card.wide{{display:block}}.card.wide .media{{max-width:none;margin-bottom:18px}}
.card.wide .media video,.card.wide .media img.poster{{width:100%;height:auto}}
.looks{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:12px 0 4px}}@media (min-width:720px){{.looks{{grid-template-columns:repeat(4,minmax(0,1fr))}}}}
.look{{display:block;padding:0;min-height:44px;border:2px solid var(--line);border-radius:10px;background:var(--bg2);color:var(--ink);overflow:hidden;cursor:pointer;text-align:left;font:inherit}}
.look img{{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover}}.look span{{display:block;padding:7px 10px 9px;font-size:14px}}
.look em{{font-style:normal;color:var(--muted);font-size:12.5px;margin-left:4px}}.look.on{{border-color:var(--amber);box-shadow:0 0 0 2px var(--amber)}}
iframe.view{{width:100%;height:min(78vh,820px);min-height:520px;border:1px solid var(--line);border-radius:10px;background:#fff}}
.guide li{{margin:6px 0}}
</style>
</head>
<body>
<nav><div class="wrap"><a class="brand" href="index.html">GIS map tutorials</a>
<div class="links"><a href="index.html">Home</a>{nav}<a href="{cat.GITHUB}" target="_blank" rel="noopener">GitHub</a></div></div></nav>
"""


FOOT = f"""<footer id="about"><div class="wrap">
<p><strong>Map created by Shammunul Islam.</strong> All maps, videos and code on this site are my own work on open data.</p>
<p>Code: MIT licence. Data: each source keeps its own licence; the source line on every picture names the data it used.</p>
<p><a href="index.html" style="display:inline-flex;align-items:center;min-height:44px;margin-right:18px">← Back to the gallery</a><a href="{cat.GITHUB}" style="display:inline-flex;align-items:center;min-height:44px">github.com/shammun/gis-map-tutorials</a></p>
</div></footer>
</body>
</html>
"""

COPY_JS = """document.querySelectorAll("[data-copy]").forEach(function(b){ b.addEventListener("click", function(){
  var el = document.getElementById(b.getAttribute("data-copy")), t = el.textContent;
  (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function(){ b.textContent = "Copied"; },
    function(){ var r = document.createRange(); r.selectNodeContents(el); var s = getSelection(); s.removeAllRanges(); s.addRange(r); b.textContent = "Selected"; });
  setTimeout(function(){ b.textContent = "Copy"; }, 2500); }); });"""


def data_list(kind) -> str:
    rows = (SRC_FLOOD if kind == "floodchange" else SRC_LAND) + [NE]
    return '<ul class="data">' + "".join(f'<li><a href="{esc(u)}" target="_blank" rel="noopener">{esc(n)}</a><span class="lic">{esc(lic)}</span></li>' for n, u, lic in rows) + "</ul>"


def number_rows(kind, J) -> list:
    N = J["numbers"]
    if kind == "floodchange":
        rows = [(f"{J.get('measured', 'new water').capitalize()} on {N['after_date']}", f"{N['flooded_km2']:,.1f} km²"), ("Seen on both dates inside the map", f"{N['seen_km2']:,.0f} km²"),
                ("Pictures before", ", ".join(N["before_dates"])), ("Picture after", N["after_date"]), ("Size of a counted cell", f"{N['cell_m']:g} m")]
        rows += [(r["name"], f"{r['km2']:,.1f} km² ({100 * r['share']:.0f} % of the part seen)") for r in N["detail"].get("districts", [])[:6] if r["km2"] >= 0.1]
        return rows
    ys = N["years"]
    rows = [("Product", N["product"]), ("Years", ", ".join(map(str, ys))), ("Size of a counted cell", f"{N['cell_m']:g} m"), ("Area mapped", f"{N['mapped_km2']:,.0f} km²")]
    if N.get("years_left_out"):
        rows.append(("Left out (the product had no complete map yet)", ", ".join(map(str, N["years_left_out"]))))
    last = N["areas_km2"][str(ys[-1])]
    first = N["areas_km2"][str(ys[0])]
    hidden = set(N.get("hidden_classes") or [])
    for name in sorted(last, key=lambda n: -last[n]):
        if (last[name] > 0 or first[name] > 0) and name not in hidden:
            rows.append((name, f"{last[name]:,.0f} km² in {ys[-1]}" + (f" (was {first[name]:,.0f} km² in {ys[0]})" if len(ys) > 1 else "")))
    if N.get("hidden_note"):
        rows.append(("Not in the key", N["hidden_note"].split(": ", 1)[-1]))
    if N.get("changed_km2") is not None:
        rows.append((f"Cells that changed class, {ys[0]} to {ys[-1]}", f"{N['changed_km2']:,.0f} km²"))
    return rows


def py_call(kind, key, theme) -> str:
    mod = "floodchange" if kind == "floodchange" else "landcover"
    return f"from gismaps.{mod} import explore\n\nmade = explore.make(preset=\"{key}\"" + (f", theme=\"{theme}\"" if theme else "") + ", fast=False)"


def film_cmd(kind, key, theme) -> str:
    if kind == "floodchange":
        return f"python -m gismaps.floodchange --preset {key} --theme {theme} --outputs slider --full"
    if kind == "landcover":
        return f"python -m gismaps.landcover change --preset {key} --years 2017,latest --theme {theme} --outputs slider --full"
    return f"python -m gismaps.landcover change --preset {key} --theme {theme} --outputs slider --full"


def item_page(kind, key) -> str:
    J = facts(kind, key)
    x = X[kind]
    E = module(kind)
    from gismaps.look import themes as T

    looks = [(None, J["parameters"]["theme"])] + [(t, t) for t in E.VARIANTS.get(key, ()) if facts(kind, key, t)]
    V = []
    for tkey, tname in looks:
        s = stem_of(kind, key, tkey)
        V.append(dict(theme=tname, stem=s, title=T.get(tname).title, mood=T.get(tname).mood, video=(MEDIA / f"{s}.mp4").exists(), gif=(MEDIA / f"{s}.gif").exists(),
                      pair=(MEDIA / f"{s}_pair_800.jpg").exists(), multiples=(MEDIA / f"{s}_multiples_800.jpg").exists(), cli=facts(kind, key, tkey)["command"],
                      py=py_call(kind, key, tkey), film=film_cmd(kind, key, tname), default=tkey is None))
    v0 = V[0]
    # an <img> is never written without a src (the site check counts it as broken): a figure whose asset no look has
    # is left out; one that only other looks have starts hidden with the first such look's picture
    anyv = {k: (v0 if v0[k] else next((v for v in V if v[k]), None)) for k in ("pair", "multiples", "gif")}

    def fig_img(k, fid, iid, lid, cap, suffix, full, w=800, h=450):
        v = anyv[k]
        if v is None:
            return ""
        img = f'<img id="{iid}" class="poster" loading="lazy" width="{w}" height="{h}" src="media/explore/{v["stem"]}{suffix}" alt="{esc(J["title"])}: {cap.lower()}">'
        inner = f'<a id="{lid}" href="media/explore/{v["stem"]}{full}">{img}</a>' if lid else img
        return f'<figure id="{fid}"{"" if v0[k] else " hidden"}><figcaption>{cap}</figcaption>{inner}</figure>'

    table ="".join(f"<tr><td>{esc(a)}</td><td>{esc(b)}</td></tr>" for a, b in number_rows(kind, J))
    cells = "".join(f'<button type="button" class="look{" on" if i == 0 else ""}" data-i="{i}" aria-label="Look {esc(v["title"])}"><img loading="lazy" width="800" height="450" '
                    f'src="media/explore/{v["stem"]}_800.jpg" alt="{esc(J["title"])} in the look {esc(v["title"])}"><span>{esc(v["title"])} <em>{v["mood"]}'
                    f'{" · film" if v["video"] else ""}{" · default" if v["default"] else ""}</em></span></button>' for i, v in enumerate(V))
    picker = ('<h4>The same map in other looks</h4><p class="hint">Tap a picture: the posters (and the film, where one exists) change to that look, and so do the code and the '
              'command below (the only change is <code>theme=</code>).</p>' + f'<div class="looks" id="variants">{cells}</div>') if len(V) > 1 else ""
    viewer = ""
    if (MEDIA / f"{v0['stem']}_view.html").exists():
        viewer = (f'<h4>Drag the line yourself</h4><iframe class="view" loading="lazy" title="Interactive before/after of {esc(J["title"])}" src="media/explore/{v0["stem"]}_view.html"></iframe>'
                  f'<p class="hint"><a href="media/explore/{v0["stem"]}_view.html">Open the interactive page on its own</a></p>')
    facts_html = ""
    if J.get("facts"):
        facts_html = "<h4>Reported at the time</h4><ul class=\"data\">" + "".join(
            f'<li>{esc(f["text"])}<span class="lic"><a href="{esc(f["url"])}" target="_blank" rel="noopener">{esc(f["source"])}</a></span></li>' for f in J["facts"]) + "</ul>"
    method = ""
    if J.get("method_steps"):
        method = "<h4>How it was made</h4><ol class=\"steps\">" + "".join(f"<li>{esc(s)}</li>" for s in J["method_steps"]) + "</ol>"
    note = f'<p class="note">{esc(J["note"])}</p>' if J.get("note") else ""
    main_cap = "The poster" if kind == "landcover" else "The slider poster (the line in the middle)"
    body = f"""<div class="wrap"><div class="crumbs"><a href="index.html">Gallery</a><span>›</span><a href="{x['page']}">{esc(x['name'])}</a><span>›</span><span>{esc(J['title'])}</span></div></div>
<main><section style="padding-top:8px"><div class="wrap">
<article class="card wide" id="{kind}-{key}">
  <div class="media">
    <figure id="fig_video"{'' if v0['video'] else ' hidden'}><figcaption>The slider film</figcaption><video id="m_video" controls playsinline muted loop preload="metadata" width="1280" height="720" poster="media/explore/{v0['stem']}_800.jpg"{f' src="media/explore/{v0["stem"]}.mp4"' if v0['video'] else ''}></video></figure>
    <figure><figcaption>{main_cap} (tap for full size)</figcaption><a id="m_link" href="media/explore/{v0['stem']}.jpg"><img id="m_poster" class="poster" loading="lazy" width="800" height="450" src="media/explore/{v0['stem']}_800.jpg" alt="{esc(J['title'])}: the poster"></a></figure>
    {fig_img("pair", "fig_pair", "m_pair", "p_link", "Without a slider: side by side", "_pair_800.jpg", "_pair.jpg")}
    {f'<figure><figcaption>Year by year: the cells that changed flash, then settle</figcaption><video controls playsinline muted loop preload="metadata" width="1280" height="720" poster="media/explore/{v0["stem"]}_multiples_800.jpg" src="media/explore/{v0["stem"]}_timelapse.mp4"></video></figure>' if (MEDIA / f"{v0['stem']}_timelapse.mp4").exists() else ''}
    {fig_img("multiples", "fig_mult", "m_mult", "u_link", "Small multiples: one map per year", "_multiples_800.jpg", "_multiples.jpg")}
    {fig_img("gif", "fig_gif", "m_gif", None, "The GIF", ".gif", ".gif", 640, 360)}
    <div class="under"><a id="d_poster" href="media/explore/{v0['stem']}.jpg">Poster (JPG)</a><a id="d_video" href="{f"media/explore/{v0['stem']}.mp4" if v0['video'] else '#'}"{'' if v0['video'] else ' hidden'}>Video (MP4)</a><a id="d_json" href="media/explore/{v0['stem']}.json">Record (JSON)</a></div>
  </div>
  <div class="text">
    <p class="kicker">{esc(x['kicker'])}</p>
    <h3>{esc(J['title'])}</h3>
    <p class="what">{esc(J.get('story') or '')}</p>
    <p class="note">{esc(J['subtitle'])}</p>{note}
    {picker}
    <div class="btns"><a class="btn primary" href="{colab(kind)}" target="_blank" rel="noopener">Reproduce this (Colab)</a>
    <a class="btn" href="{colab(kind, True)}" target="_blank" rel="noopener">Make your own (Colab)</a>
    <a class="btn" href="{x['page']}#make">Choose your own place</a>
    <a class="btn" href="tutorials/{Path(x['stem']).name}.html">Read the notebook</a></div>
    <p class="hint">"Reproduce this" opens the notebook: set <code>PRESET = &quot;{key}&quot;</code> in its Settings cell, then Runtime ▸ Run all. It uses the newest data, looked up when you run it (land cover: <code>DATA = &quot;latest&quot;</code>; <code>&quot;recorded&quot;</code> for the years shown here). No key needed for the radar and Sentinel-2 routes and for Esri up to 2023; Earth Engine (free) gives the newest land-cover years.</p>
    {viewer}
    <h4>The numbers</h4>
    <div class="tablewrap"><table style="min-width:0"><tbody>{table}</tbody></table></div>
    {facts_html}
    <h4>How to read it</h4>
    <ol class="steps">{''.join(f'<li>{esc(s)}</li>' for s in READ[kind])}
    <li>"Map created by Shammunul Islam" says who made the map; the lines beside it name the data. Make your own with <code>author=</code> or the <code>AUTHOR</code> box of the notebook.</li></ol>
    {method}
    <h4>The film of this map, in any look</h4>
    <p class="what" style="font-size:15px">Films are made for a few maps only; any other map and look gets its film with one command (leave out <code>--full</code> for a quick one), or with the cell "Make the video for any combination" of the notebooks:</p>
    <div class="xvals"><pre id="c_film">{esc(v0['film'])}</pre><button class="btn" type="button" data-copy="c_film">Copy</button></div>
    <h4>Make this one again</h4>
    <p class="what" style="font-size:15px">1 · Install (Python 3.10 or newer):</p><pre>{esc(PIP)}</pre>
    <p class="what" style="font-size:15px;margin-top:10px">2 · The command recorded with the map (every parameter; data versions are in the JSON record):</p>
    <div class="xvals"><pre id="c_cli">{esc(v0['cli'])}</pre><button class="btn" type="button" data-copy="c_cli">Copy</button></div>
    <p class="what" style="font-size:15px;margin-top:10px">The same in Python:</p>
    <div class="xvals"><pre id="c_py">{esc(v0['py'])}</pre><button class="btn" type="button" data-copy="c_py">Copy</button></div>
    <h4>Data and credits</h4>{data_list(kind)}
    <h4>Tools</h4><p class="tools">numpy · scipy · rasterio · pystac-client · planetary-computer · shapely · matplotlib · pillow · ffmpeg · earthengine-api (optional)</p>
  </div>
</article>
<div class="btns back" style="margin-top:26px"><a class="btn" href="{x['page']}">← {esc(x['name'])}</a><a class="btn" href="index.html">← Back to the gallery</a></div>
</div></section></main>
<script>
(function(){{
  var V = {json.dumps([{k: v[k] for k in ("stem", "video", "gif", "pair", "multiples", "cli", "py", "film")} for v in V])};
  var $ = function(id){{ return document.getElementById(id); }}, B = "media/explore/";
  function pick(i){{ var v = V[i];
    $("m_poster").src = B + v.stem + "_800.jpg"; $("m_link").href = $("d_poster").href = B + v.stem + ".jpg"; $("d_json").href = B + v.stem + ".json";
    if ($("fig_pair")) {{ $("fig_pair").hidden = !v.pair; if (v.pair) {{ $("m_pair").src = B + v.stem + "_pair_800.jpg"; $("p_link").href = B + v.stem + "_pair.jpg"; }} }}
    if ($("fig_mult")) {{ $("fig_mult").hidden = !v.multiples; if (v.multiples) {{ $("m_mult").src = B + v.stem + "_multiples_800.jpg"; $("u_link").href = B + v.stem + "_multiples.jpg"; }} }}
    if ($("fig_gif")) {{ $("fig_gif").hidden = !v.gif; if (v.gif) $("m_gif").src = B + v.stem + ".gif"; }}
    $("fig_video").hidden = !v.video; $("d_video").hidden = !v.video; if (v.video) {{ $("m_video").poster = B + v.stem + "_800.jpg"; $("m_video").src = B + v.stem + ".mp4"; $("d_video").href = B + v.stem + ".mp4"; }} else {{ $("m_video").removeAttribute("src"); }}
    $("c_cli").textContent = v.cli; $("c_py").textContent = v.py; $("c_film").textContent = v.film;
    document.querySelectorAll("#variants .look").forEach(function(b){{ b.classList.toggle("on", +b.getAttribute("data-i") === i); }}); }}
  document.querySelectorAll("#variants .look").forEach(function(b){{ b.addEventListener("click", function(){{ pick(+b.getAttribute("data-i")); }}); }});
  {COPY_JS}
}})();
</script>
"""
    return head(J["title"], (J.get("story") or J["subtitle"])[:150], f"media/explore/{v0['stem']}_800.jpg") + body + FOOT


def cards(kind) -> str:
    out = ""
    E = module(kind)
    for key, P in presets(kind).items():
        J = facts(kind, key)
        if not J:
            continue
        n = 1 + sum(1 for t in E.VARIANTS.get(key, ()) if facts(kind, key, t))
        out += (f'<a class="pcard" href="item-explore-{kind}-{key}.html"><img loading="lazy" width="480" height="300" src="media/explore/{stem_of(kind, key)}_thumb.jpg" '
                f'alt="{esc(J["title"])}"><div class="b"><p class="k">{esc(X[kind]["kicker"])} · {n} looks</p><h3>{esc(J["title"])}</h3><p>{esc(P.get("label", ""))}</p></div></a>')
    return out


def _opts(items, chosen=None) -> str:
    return "".join(f'<option value="{esc(v)}"{" selected" if v == chosen else ""}>{esc(t)}</option>' for v, t in items)


def style_picker(kind) -> str:
    from gismaps.look import themes as T

    E = module(kind)
    key = X[kind]["default"]
    P = presets(kind)[key]
    ts = [P["theme"]] + list(E.VARIANTS.get(key, ()))
    cells = "".join(f'<button type="button" class="look" data-theme="{t}" aria-label="Theme {esc(T.get(t).title)}"><img loading="lazy" width="480" height="270" '
                    f'src="media/explore/{stem_of(kind, key, None if t == P["theme"] else t)}_800.jpg" alt="{esc(T.get(t).title)}"><span>{esc(T.get(t).title)} <em>{T.get(t).mood}</em></span></button>'
                    for t in ts if (MEDIA / f"{stem_of(kind, key, None if t == P['theme'] else t)}_800.jpg").exists())
    return (f'<p class="sub" style="margin-top:14px">Pick a look by its picture (the gallery map in each look); the code below follows. All 13 themes are in the list.</p><div class="looks" id="looks">{cells}</div>'
            if cells else "")


GEE_GUIDE = """<h2 style="margin-top:34px" id="gee">First time with Google Earth Engine? (optional)</h2>
<p class="sub">The flood maps and Esri land cover up to 2023 run with no key. Earth Engine gives the newest Esri years, Dynamic World and MODIS. To use it:</p>
<ol class="steps guide">
<li>Make a free Google Cloud project at <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noopener">console.cloud.google.com/projectcreate</a> and note its <strong>Project ID</strong>.</li>
<li>Register it for Earth Engine at <a href="https://console.cloud.google.com/earth-engine/configuration" target="_blank" rel="noopener">console.cloud.google.com/earth-engine</a>: Register → Unpaid usage → your kind of work (noncommercial use is free).</li>
<li>Enable the Earth Engine API at <a href="https://console.cloud.google.com/apis/library/earthengine.googleapis.com" target="_blank" rel="noopener">its API page</a>.</li>
<li>Put the ID into <code>PROJECT_ID</code> in the notebook and run. On Colab a pop-up asks to use your Google credentials (Allow), then for the account and the permissions (Continue).</li>
<li>If a red box appears, it says what to do; the notebook goes on with the no-key route.</li></ol>"""


def explorer_page(kind) -> str:
    x = X[kind]
    flood = kind == "floodchange"
    change = kind == "landchange"
    pins = []
    for key, P in presets(kind).items():
        b = P.get("box")
        if b:
            pins.append([P.get("label", key), round((b[1] + b[3]) / 2, 3), round((b[0] + b[2]) / 2, 3), key])
    if flood:
        what = f"""<h4 class="s">2 · When and how</h4>
<div class="xform">
  <div><label class="t" for="f_before">Before (from:to)</label><input type="text" id="f_before" value="2024-06-20:2024-08-15"></div>
  <div><label class="t" for="f_after">After (from:to)</label><input type="text" id="f_after" value="2024-08-22:2024-09-02"></div>
  <div><label class="t" for="f_method">Satellite</label><select id="f_method">{_opts([("s1", "Sentinel-1 radar (through cloud)"), ("s2", "Sentinel-2 optical (true/false colour)")])}</select></div>
  <div><label class="t" for="f_view">Colours (Sentinel-2)</label><select id="f_view">{_opts([("true", "true colour"), ("false", "false colour (SWIR, NIR, red)")])}</select></div>
  <div><label class="t" for="f_target">Find (Sentinel-2)</label><select id="f_target">{_opts([("water", "new standing water"), ("mud", "the scar of a flash flood (mud)")])}</select></div>
</div>"""
    else:
        what = f"""<h4 class="s">2 · Which map and which years</h4>
<div class="xform">
  <div><label class="t" for="f_source">Product</label><select id="f_source">{_opts([("esri", "Esri | IO 10 m (2017 on)"), ("worldcover", "ESA WorldCover 10 m (2020, 2021)"), ("dynamicworld", "Dynamic World 10 m (Earth Engine)"), ("modis", "MODIS 500 m (2001 on, Earth Engine)"), ("cci", "ESA CCI 300 m (1992-2020)")])}</select></div>
  <div><label class="t" for="f_years">Years</label><input type="text" id="f_years" value="{'2017-latest' if change else 'latest'}"></div>
  {'<div><label class="t" for="f_focus">Follow the class</label><select id="f_focus">' + _opts([(c, c) for c in ["Built-up", "Crops", "Trees", "Water", "Shrub and grass", "Flooded vegetation", "Bare ground", "auto"]]) + '</select></div>' if change else ''}
</div>"""
    outs = (["slider", "slider_poster", "pair", "page"] if flood else ["slider", "slider_poster", "pair", "multiples", "page"] if change else ["poster", "page"])
    ticks = "".join(f'<label><input type="checkbox" class="o" value="{o}" checked> {o.replace("_", " ")}</label>' for o in outs)
    body = f"""<div class="wrap"><div class="crumbs"><a href="index.html">Gallery</a><span>›</span><span>{esc(x['name'])}</span></div></div>
<main><section><div class="wrap">
<h1 style="font-size:clamp(30px,5vw,54px)">{esc(x['name'])}</h1>
<p class="sub">{esc(x['entry']['one'])}</p>
<p class="sub">Choose below. The page writes the Python call and the command line as you choose; the notebooks make the maps (no key for the default routes).</p>
<h4 class="s" id="make">1 · Where</h4>
<div class="xform">
  <div><label class="t" for="f_where">Place by</label><select id="f_where">{_opts([("region", "a country and a region"), ("point", "a point and a radius (tap the map)"), ("country", "a whole country")])}</select></div>
  <div><label class="t" for="f_country">Country</label><input type="text" id="f_country" value="Bangladesh"></div>
  <div><label class="t" for="f_region">Region / district</label><input type="text" id="f_region" value="{'Feni' if flood else 'Dhaka'}"></div>
  <div class="wide"><label class="t" for="f_radius">Radius round the point: <span id="f_radiusval">25 km</span></label><input type="range" id="f_radius" min="2" max="300" step="1" value="25"></div>
</div>
<div id="f_map" class="xmap" aria-label="Map to choose the place"></div>
<div class="xform">
  <div><label class="t" for="f_lat">Latitude</label><input type="text" inputmode="decimal" id="f_lat" placeholder="e.g. 23.78"></div>
  <div><label class="t" for="f_lon">Longitude</label><div class="row"><input type="text" inputmode="decimal" id="f_lon" placeholder="e.g. 90.40"><button class="btn" id="f_go" type="button">Use</button></div></div>
</div>
<p id="f_say" class="xsay" aria-live="polite"></p>
{what}
<h4 class="s">3 · How it looks</h4>
{style_picker(kind)}
<div class="xform">
  <div><label class="t" for="f_theme">Theme</label><select id="f_theme">{_opts([(t, t.replace("_", " ")) for t in THEMES], presets(kind)[x['default']]['theme'])}</select></div>
  <div><label class="t" for="f_orient">Shape</label><select id="f_orient">{_opts([("landscape", "landscape (16:9)"), ("portrait", "portrait (9:16, phone)")])}</select></div>
  {'' if kind == 'landcover' else '<div><label class="t" for="f_div">Slider line</label><select id="f_div">' + _opts([("vertical", "vertical"), ("diagonal", "diagonal")]) + '</select></div>'}
  <div><label class="t" for="f_author">Map created by (empty = no such line)</label><input type="text" id="f_author" value="Shammunul Islam" autocomplete="off"></div>
  <div><label class="t">Outputs</label><div class="ticks">{ticks}<label><input type="checkbox" id="o_full"> full size (slower)</label></div></div>
</div>
<h4 class="s">Run it</h4>
<div class="btns"><a class="btn primary" href="{colab(kind, True)}" target="_blank" rel="noopener">Make your own (Colab)</a><a class="btn" href="{colab(kind)}" target="_blank" rel="noopener">Reproduce the gallery (Colab)</a><a class="btn" href="tutorials/{Path(x['custom']).name}.html">Read the make-your-own notebook</a><a class="btn" href="tutorials/{Path(x['stem']).name}.html">Read how it works</a></div>
<p class="sub" style="margin-top:18px">Python:</p>
<div class="xvals"><pre id="pycode"></pre><button class="btn" type="button" data-copy="pycode">Copy</button></div>
<p class="sub" style="margin-top:18px">Command line (<code>{esc(PIP)}</code>):</p>
<div class="xvals"><pre id="clicmd"></pre><button class="btn" type="button" data-copy="clicmd">Copy</button></div>
</div></section>
<section><div class="wrap">
<h2>Ready-made maps</h2>
<p class="sub">Each with its posters (and film, for some) in several looks, the numbers, how to read it and the exact command.</p>
<div class="pgrid four" id="presets">{cards(kind)}</div>
</div></section>
<section><div class="wrap">
<h2>How to read these maps</h2>
<ol class="steps">{''.join(f'<li>{esc(s)}</li>' for s in READ[kind])}</ol>
{GEE_GUIDE}
<h2 style="margin-top:34px">The data</h2>{data_list(kind)}
<div class="btns back" style="margin-top:26px">{''.join(f'<a class="btn" href="{y["page"]}">{esc(y["name"])} →</a>' for k, y in X.items() if k != kind)}<a class="btn" href="index.html">← Back to the gallery</a></div>
</div></section></main>
<script>
(function(){{
  var KIND = "{kind}", PINS = {json.dumps(pins)}, $ = function(id){{ return document.getElementById(id); }};
  var map = null, circ = null, st = {{lat:null, lon:null}};
  function q(s){{ return '"' + s.replace(/"/g, '') + '"'; }}
  function show(){{
    var where = $("f_where").value, r = +$("f_radius").value, c = $("f_country").value.trim(), g = $("f_region").value.trim();
    $("f_radiusval").textContent = r + " km";
    var cli = [], py = [];
    if (where === "point" && st.lat !== null) {{ cli.push("--lat " + st.lat.toFixed(4) + " --lon " + st.lon.toFixed(4) + " --radius-km " + r); py.push("lat=" + st.lat.toFixed(4) + ", lon=" + st.lon.toFixed(4) + ", radius_km=" + r); }}
    else if (where === "region" || (where === "point" && g)) {{ cli.push("--country " + q(c) + " --region " + q(g)); py.push("country=" + q(c) + ", region=" + q(g)); }}
    else {{ cli.push("--country " + q(c)); py.push("country=" + q(c)); }}
    $("f_say").textContent = where === "point" ? (st.lat === null ? "Tap the map (or type a latitude and longitude) for the centre." : "Centre " + st.lat.toFixed(3) + ", " + st.lon.toFixed(3) + "; radius " + r + " km.") : "";
    if (KIND === "floodchange") {{
      cli.push("--before " + $("f_before").value.trim() + " --after " + $("f_after").value.trim() + " --method " + $("f_method").value);
      py.push("before=" + q($("f_before").value.trim()) + ", after=" + q($("f_after").value.trim()) + ", method=" + q($("f_method").value));
      if ($("f_method").value === "s2") {{ cli.push("--view " + $("f_view").value + " --target " + $("f_target").value); py.push("view=" + q($("f_view").value) + ", target=" + q($("f_target").value)); }}
    }} else {{
      cli.push("--source " + $("f_source").value + " --years " + $("f_years").value.trim()); py.push("source=" + q($("f_source").value) + ", years=" + q($("f_years").value.trim()));
      if ($("f_focus")) {{ cli.push("--focus " + q($("f_focus").value)); py.push("focus=" + q($("f_focus").value)); }}
    }}
    cli.push("--theme " + $("f_theme").value); py.push("theme=" + q($("f_theme").value));
    if ($("f_orient").value !== "landscape") {{ cli.push("--orientation portrait"); py.push('orientation="portrait"'); }}
    if ($("f_div") && $("f_div").value !== "vertical") {{ cli.push("--divider diagonal"); py.push('divider="diagonal"'); }}
    var o = Array.prototype.map.call(document.querySelectorAll(".o:checked"), function(b){{ return b.value; }}); if (!o.length) o = [document.querySelector(".o").value];
    cli.push("--outputs " + o.join(",")); py.push("outputs=(" + o.map(q).join(", ") + (o.length === 1 ? "," : "") + ")");
    if ($("o_full").checked) {{ cli.push("--full"); py.push("fast=False"); }}
    var au = $("f_author").value.trim(); if (!au) {{ cli.push("--no-author"); py.push("author=None"); }} else if (au !== "Shammunul Islam") {{ cli.push("--author " + q(au)); py.push("author=" + q(au)); }}
    var mod = KIND === "floodchange" ? "floodchange" : "landcover", sub = KIND === "landcover" ? " map" : KIND === "landchange" ? " change" : "";
    if (KIND !== "floodchange") py.unshift('kind="' + (KIND === "landcover" ? "map" : "change") + '"');
    $("clicmd").textContent = "python -m gismaps." + mod + sub + " " + cli.join(" ");
    $("pycode").textContent = "from gismaps." + mod + " import explore\\n\\nmade = explore.make(" + py.join(", ") + ")";
  }}
  function pick(la, lo){{ st.lat = la; st.lon = ((lo + 540) % 360) - 180; $("f_lat").value = st.lat.toFixed(4); $("f_lon").value = st.lon.toFixed(4); $("f_where").value = "point"; draw(); show(); }}
  function draw(){{ if (!map) return; if (circ) map.removeLayer(circ); circ = null;
    if (st.lat !== null) {{ circ = L.circle([st.lat, st.lon], {{radius: +$("f_radius").value * 1000, color:"#e8833a", weight:2, fillOpacity:.07}}).addTo(map); map.fitBounds(circ.getBounds(), {{padding:[10,10]}}); }} }}
  $("f_go").addEventListener("click", function(){{ var la = parseFloat($("f_lat").value), lo = parseFloat($("f_lon").value);
    if (isFinite(la) && isFinite(lo) && Math.abs(la) <= 85 && Math.abs(lo) <= 360) pick(la, lo); else $("f_say").textContent = "Write the latitude (-85 to 85) and the longitude (-180 to 180) as numbers."; }});
  document.querySelectorAll("input, select").forEach(function(el){{ el.addEventListener("input", function(){{ if (el.id === "f_radius") draw(); show(); }}); }});
  function mark(){{ document.querySelectorAll("#looks .look").forEach(function(b){{ b.classList.toggle("on", b.getAttribute("data-theme") === $("f_theme").value); }}); }}
  document.querySelectorAll("#looks .look").forEach(function(b){{ b.addEventListener("click", function(){{ $("f_theme").value = b.getAttribute("data-theme"); mark(); show(); }}); }});
  $("f_theme").addEventListener("change", mark); mark();
  {COPY_JS}
  show();
  var css = document.createElement("link"); css.rel = "stylesheet"; css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"; document.head.appendChild(css);
  var js = document.createElement("script"); js.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
  js.onload = function(){{
    map = L.map("f_map", {{scrollWheelZoom:false, tap:true, worldCopyJump:true}}).setView([23.7, 90.4], 5);
    L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{maxZoom:17, attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap<\\/a> contributors'}}).addTo(map);
    map.on("click", function(e){{ pick(e.latlng.lat, e.latlng.lng); }});
    PINS.forEach(function(p){{ L.circleMarker([p[1], p[2]], {{radius:7, color:"#e8833a", weight:2, fillOpacity:.35}}).addTo(map).bindTooltip(p[0]).on("click", function(){{ location.href = "item-explore-" + KIND + "-" + p[3] + ".html"; }}); }});
    draw(); }};
  js.onerror = function(){{ $("f_map").style.display = "none"; $("f_say").textContent = "The map could not be loaded here: type the latitude and the longitude and press Use."; }};
  document.head.appendChild(js);
}})();
</script>
"""
    first = stem_of(kind, x["default"])
    return head(x["name"], x["sub"], f"media/explore/{first}_800.jpg") + body + FOOT


def site_tiles():
    tiles, flat = [], []
    for kind, x in X.items():
        P = presets(kind)
        have = [k for k in P if facts(kind, k)]
        first = x["default"] if x["default"] in have else (have[0] if have else next(iter(P)))
        tiles.append(dict(kind="explorer", id=x["page"][:-5], key=kind, title=x["name"], subtitle=x["sub"], thumbnail=f"media/explore/{stem_of(kind, first)}_thumb.jpg",
                          link=x["page"], colab=colab(kind), colab_custom=colab(kind, True), notebook=f"tutorials/{x['stem']}.ipynb",
                          presets=[f"item-explore-{kind}-{k}.html" for k in have]))
        flat.append(dict(href=x["page"], img=f"media/explore/{stem_of(kind, first)}_thumb.jpg", title=x["name"], sub=x["sub"], kicker="Explorer", id=x["page"][:-5]))
        E = module(kind)
        for k in have:
            J = facts(kind, k)
            s = stem_of(kind, k)
            tiles.append(dict(kind="preset", id=f"explore-{kind}-{k}", title=J["title"], subtitle=P[k].get("label", ""), kicker=x["kicker"], thumbnail=f"media/explore/{s}_thumb.jpg",
                              poster=f"media/explore/{s}_800.jpg", **({"video": f"media/explore/{s}.mp4"} if (MEDIA / f"{s}.mp4").exists() else {}),
                              link=f"item-explore-{kind}-{k}.html", colab=colab(kind), command=J["command"],
                              looks=[J["parameters"]["theme"]] + [t for t in E.VARIANTS.get(k, ()) if facts(kind, k, t)]))
            flat.append(dict(href=f"item-explore-{kind}-{k}.html", img=f"media/explore/{s}_thumb.jpg", title=J["title"], sub=P[k].get("label", ""), kicker=x["kicker"],
                             id=f"item-explore-{kind}-{k}"))
    return dict(about="Tiles of the land-cover, land-cover change and flood before/after explorers for docs/index.html. Paths are relative to docs/.", tiles=tiles), flat


# -------------------------------------------------------------------------------------------------------- notebooks
def all_stems() -> dict:
    d = {}
    for x in X.values():
        d[x["stem"]] = x["entry"]
        d[x["custom"]] = x["centry"]
    return d


def build_notebook(stem: str, execute: bool = True) -> None:
    import build_notebooks as BN
    import nbformat as nbf

    cat.TUTORIALS[stem] = all_stems()[stem]
    script = ROOT / "tutorials" / f"{stem}.py"
    meta = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}
    cells = _cells(script)
    nb = nbf.v4.new_notebook(cells=[BN.first_cell(stem, False), *cells], metadata=meta)
    out = script.with_suffix(".ipynb")
    nbf.write(nb, out)
    first = BN.first_cell(stem, True)
    first.source = first.source.replace("No key and no account are needed.", "No key and no account are needed for the default routes (Google Earth Engine is optional; the notebook says where).")
    twin = nbf.v4.new_notebook(cells=[first, *BN.colab_setup(stem), *_cells(script)], metadata={**meta, "colab": {"provenance": [], "toc_visible": True}})
    nbf.write(twin, script.with_name(script.stem + "_colab.ipynb"))
    if execute:
        env = dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""))
        t0 = time.time()
        subprocess.run([sys.executable, "-m", "nbconvert", "--to", "notebook", "--execute", "--inplace", "--ExecutePreprocessor.timeout=7200",
                        f"--ExecutePreprocessor.kernel_name={BN.KERNEL}", str(out)], check=True, cwd=script.parent, env=env)
        done = nbf.read(out, as_version=4)
        done.metadata["kernelspec"] = meta["kernelspec"]
        BN.static_widgets(done)
        nbf.write(done, out)
        print(f"executed {out.name} in {time.time() - t0:.0f} s")
    print(f"built {out.relative_to(ROOT)} and its Colab twin")


BANNERS = {"RUN": ("UNCHANGED — RUN", 0), "CHANGE": ("CHANGE THIS — then RUN", 1), "WAIT": ("WAIT FOR EXPORT — then RUN", 2), "STOP": ("STOP", 4)}


def _cells(script: Path) -> list:
    """Percent-format script -> cells; a markdown cell starting ``## [RUN] title`` (or CHANGE, WAIT, STOP) gets the
    coloured banner of that kind."""
    import re

    import build_notebooks as BN
    import nbformat as nbf

    colours = (BN.GREEN, BN.ORANGE, BN.BLUE, BN.GREY, BN.RED)
    out, kind, buf = [], None, []

    def flush():
        body = "\n".join(buf).strip("\n")
        if not kind or not body.strip():
            return
        if kind == "markdown":
            body = "\n".join(re.sub(r"^# ?", "", ln) for ln in body.split("\n"))
            m = re.match(r"## \[(RUN|CHANGE|WAIT|STOP)\] (.+)", body)
            if m:
                status, c = BANNERS[m.group(1)]
                rest = body.split("\n", 1)[1].strip("\n") if "\n" in body else ""
                body = BN.box(status, m.group(2).strip(), colours[c]) + ("\n\n" + rest if rest else "")
            out.append(nbf.v4.new_markdown_cell(body))
        else:
            out.append(nbf.v4.new_code_cell(body))

    for line in script.read_text(encoding="utf-8").split("\n"):
        if line.startswith("# %%"):
            flush()
            kind, buf = ("markdown" if "[markdown]" in line else "code"), []
        elif kind:
            buf.append(line)
    flush()
    return out


def notebook_pages() -> None:
    import build_site

    keep = dict(cat.TUTORIALS)
    try:
        cat.TUTORIALS.clear()
        for stem, entry in all_stems().items():
            if (ROOT / "tutorials" / f"{stem}.ipynb").exists():
                cat.TUTORIALS[stem] = entry
        build_site.tutorial_pages()
    finally:
        cat.TUTORIALS.clear()
        cat.TUTORIALS.update(keep)


if __name__ == "__main__":
    if "--notebooks" in sys.argv:
        only = [a for a in sys.argv[1:] if not a.startswith("--")]
        for stem in all_stems():
            name = Path(stem).name
            if only and not any(name == o or (o.isdigit() and name.startswith(o + "_")) for o in only):
                continue
            build_notebook(stem, execute="--no-exec" not in sys.argv)
        sys.exit(0)
    if "--media" in sys.argv:
        import_media(Path(sys.argv[sys.argv.index("--media") + 1]))
    n = 0
    for kind, x in X.items():
        (DOCS / x["page"]).write_text(explorer_page(kind), encoding="utf-8", newline="\n")
        for key in presets(kind):
            if facts(kind, key):
                (DOCS / f"item-explore-{kind}-{key}.html").write_text(item_page(kind, key), encoding="utf-8", newline="\n")
                n += 1
    print(f"docs/{', '.join(x['page'] for x in X.values())} + {n} item pages")
    tiles, flat = site_tiles()
    (ROOT / "SITE_TILES.json").write_text(json.dumps(tiles, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    (DOCS / "tiles").mkdir(exist_ok=True)
    (DOCS / "tiles" / "landcover.json").write_text(json.dumps(flat, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("SITE_TILES.json + docs/tiles/landcover.json")
    if "--pages" in sys.argv:
        notebook_pages()
