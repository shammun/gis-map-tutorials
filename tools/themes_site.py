"""Write the pages of the "World in motion" section from the catalogue and the recorded presets.

    python tools/themes_site.py            # the pages, SITE_TILES.json, the README section
    python tools/themes_site.py --notebooks  # also the web pages of the six notebooks (docs/tutorials/0N_*.html)

Reads   docs/media/themes/<topic>_<preset>.json   (written by ``gismaps.themes`` next to each picture; placed there by
        tools/themes_presets.py together with the poster, the video and the GIF)
Writes  docs/explore-themes.html                  the chooser across the six topics
        docs/explore-<topic>.html                 one explorer per topic: choose here, get the Colab values and the command
        docs/item-themes-<topic>-<preset>.html    one page per ready-made map: media, what it shows, how to make it again
        SITE_TILES.json                           the tiles for the front page (docs/index.html is not touched here)
        README_THEMES.md                          every command of the section (the README links to it)
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as cat  # noqa: E402
import catalog_themes as CT  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DOCS = ROOT / "docs"
MEDIA = DOCS / "media" / "themes"
E = html.escape
LEAFLET = "https://unpkg.com/leaflet@1.9.4/dist/leaflet"
CSS = (Path(__file__).with_name("themes_site.css")).read_text(encoding="utf-8")
PAGE = {"population": "explore-population.html", "economy": "explore-economy.html", "animals": "explore-animals.html",
        "vortex": "explore-polar-vortex.html", "seaice": "explore-sea-ice.html", "quakes": "explore-earthquakes.html"}
SHORT = {"population": "Population", "economy": "Economy", "animals": "Animals", "vortex": "Polar vortex", "seaice": "Sea ice", "quakes": "Earthquakes"}


def records() -> dict:
    """{topic: {preset: record}} of every ready-made map whose media are in docs/media/themes."""
    from gismaps import themes

    out = {}
    for topic in themes.TOPICS:
        out[topic] = {}
        for key in themes.presets(topic):
            f = MEDIA / f"{topic}_{key}.json"
            if f.exists() and (MEDIA / f"{topic}_{key}_800.jpg").exists():
                out[topic][key] = json.loads(f.read_text(encoding="utf-8"))
    return out


def head(title: str, description: str, image: str | None = None, leaflet: bool = False) -> str:
    og = f'<meta property="og:image" content="{cat.PAGES}/{image}">\n' if image else ""
    lf = f'<link rel="stylesheet" href="{LEAFLET}.css">\n' if leaflet else ""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)} · GIS map tutorials</title>
<meta name="description" content="{E(description)}">
<meta name="author" content="Shammunul Islam">
<link rel="icon" href="data:,">
<meta property="og:title" content="{E(title)} · GIS map tutorials">
<meta property="og:description" content="{E(description)}">
{og}{lf}<style>
{CSS}
.facts{{display:flex;flex-wrap:wrap;gap:10px 26px;margin:6px 0 14px;padding:0;list-style:none;color:var(--muted);font-size:15px}}
.facts b{{display:block;font-family:var(--serif);font-size:24px;color:var(--amber);line-height:1.15}}
.gifbox img{{width:100%;max-width:520px;border-radius:10px;border:1px solid var(--line);display:block}}
.looks{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:12px}}
.look{{display:block;position:relative;border:2px solid var(--line);border-radius:10px;overflow:hidden;background:var(--panel);cursor:pointer;min-height:44px}}
.look img{{width:100%;height:auto;display:block}}
.look span{{display:block;padding:8px 10px 10px 38px;font-size:15px;min-height:44px}}
.look input{{position:absolute;left:10px;bottom:11px;width:20px;height:20px;accent-color:var(--amber)}}
.look:has(input:checked){{border-color:var(--amber)}}
@media (min-width:720px){{.looks{{grid-template-columns:repeat(4,minmax(0,1fr))}}}}
@media (min-width:1100px){{.looks{{grid-template-columns:repeat(5,minmax(0,1fr))}}}}
</style>
</head>
<body>
'''


def nav(here: str = "") -> str:
    links = [("index.html", "Home"), ("explore-themes.html", "World in motion")] + [(PAGE[t], SHORT[t]) for t in PAGE]
    a = "".join(f'<a href="{h}"{" class=here" if h == here else ""}>{E(n)}</a>' for h, n in links)
    return (f'<nav><div class="wrap"><a class="brand" href="index.html">GIS map tutorials</a>\n<div class="links">{a}'
            f'<a href="{cat.GITHUB}" target="_blank" rel="noopener">GitHub</a></div></div></nav>\n')


FOOT = f'''<footer id="about"><div class="wrap">
<p><strong>Maps and code by Shammunul Islam.</strong> All maps, videos and code on this site are my own work on open data.</p>
<p>Code: MIT licence. Data: each source keeps its own licence (listed on every page). Maps and videos may be reused with the credit lines they carry.</p>
<p><a href="index.html" style="display:inline-flex;align-items:center;min-height:44px;margin-right:18px">← Back to the gallery</a><a href="{cat.GITHUB}" style="display:inline-flex;align-items:center;min-height:44px">github.com/shammun/gis-map-tutorials</a></p>
</div></footer>
</body>
</html>
'''


def crumbs(*parts) -> str:
    out = ['<a href="index.html">Gallery</a>']
    for p in parts:
        out.append("<span>›</span>" + (f'<a href="{p[0]}">{E(p[1])}</a>' if isinstance(p, tuple) else f"<span>{E(p)}</span>"))
    return f'<div class="wrap"><div class="crumbs">{"".join(out)}</div></div>\n'


def tile(topic: str, key: str, rec: dict, kicker: str | None = None) -> str:
    from gismaps import themes

    p = themes.presets(topic)[key]
    return (f'<a class="tile" href="item-themes-{topic}-{key}.html" id="preset-{topic}-{key}"><div class="im">'
            f'<img loading="lazy" width="640" height="360" src="media/themes/{topic}_{key}_thumb.jpg" alt="{E(p["title"])}"></div>'
            f'<div class="tx"><p class="k">{E(kicker or CT.TOPICS[topic]["title"])}</p><h3>{E(p["title"])}</h3><p>{E(p["blurb"])}</p></div></a>')


def data_list(topic: str) -> str:
    rows = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{E(n)}</a><span class="lic">{E(lic)}</span></li>' for n, u, lic in CT.TOPICS[topic]["data"])
    return f'<ul class="data">{rows}</ul>'


# ------------------------------------------------------------------------------------------- what a ready-made map shows
def month_day(iso: str) -> str:
    y, m, d = (int(v) for v in iso.split("-"))
    return f"{d} {['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][m - 1]} {y}"


def what(topic: str, rec: dict) -> tuple[list[str], list[tuple[str, str]]]:
    """Two paragraphs and a few headline numbers for an item page, all taken from the record of the picture."""
    f = rec["facts"]
    if topic == "population":
        ep = [str(e) for e in f["epochs"]]
        pm, sh = f["people_million"], f["share_above_1500_per_km2"]
        last_est = "2020" if "2020" in pm else ep[-1]
        if rec["parameters"]["view"] == "change":
            a = (f"The colour is the change of people per km² since {ep[0]}: dark where nothing changed, orange where people were added, blue where "
                 f"there are fewer. The scale is symmetric round zero and logarithmic, so a village that doubled and a city that added ten thousand "
                 f"people per km² are both visible.")
        else:
            a = (f"Height and colour show the same number: people per km² in cells of about {f['cell_km']:.0f} km, cut into eleven bands from 1 to "
                 f"25,000. A terrace is a band; a tower is a city centre.")
        b = (f"The cells inside the outline of {f['place']} add up to {pm[ep[0]]:.0f} million people in {ep[0]} and {pm[last_est]:.0f} million in {last_est}"
             + (f"; the projection for {ep[-1]} is {pm[ep[-1]]:.0f} million" if ep[-1] != last_est else "") + ". "
             f"The share living in cells above 1,500 people per km² goes from {sh[ep[0]] * 100:.0f} % to {sh[last_est] * 100:.0f} %.")
        nums = [(f"{pm[ep[0]]:.0f} M", f"people, {ep[0]}"), (f"{pm[last_est]:.0f} M", f"people, {last_est}"), (f"{sh[last_est] * 100:.0f} %", "above 1,500 per km²")]
        return [a, b], nums
    if topic == "economy" and "indicator" in f:
        y0, y1 = f["years"]
        race = f["race_last_year"]
        low = rec["parameters"]["rank"] == "bottom"
        a = (f"Each country has the colour of its class in the World Bank indicator {f['indicator']} ({f['name']}), year by year from {y0} to {y1}. "
             f"The bars are the ten {'lowest' if low else 'highest'} countries of the map with at least one million people; their order glides as they overtake each other.")
        b = (f"The middle country of the map goes from {f['median_first']:,.0f} in {y0} to {f['median_last']:,.0f} in {y1}. In {y1} the "
             f"{'lowest' if low else 'highest'} is {race[0][0]} ({race[0][1]:,.0f}), then {race[1][0]} ({race[1][1]:,.0f}) and {race[2][0]} ({race[2][1]:,.0f}). "
             f"{f['countries_with_values']} countries have values; {f['filled_values']} missing years between known years were filled along a straight line.")
        nums = [(f"{f['median_first']:,.0f}", f"middle country, {y0}"), (f"{f['median_last']:,.0f}", f"middle country, {y1}"), (str(f["countries_with_values"]), "countries")]
        return [a, b], nums
    if topic == "economy":
        ys = [str(y) for y in f["years"]]
        idx, lit = f["sum_of_lights_index"], f["lit_share"]
        a = (f"The light of {f['place']} seen from space, one yearly picture every few years from {ys[0]} to {ys[-1]}, on the 0 to 63 scale of the "
             "DMSP satellites (the VIIRS years from 2014 are converted to it). Brighter cells are drawn brighter; city centres stop at 63.")
        b = (f"Adding up every lit cell, {ys[-1]} has {idx[ys[-1]] / 100:.1f} times the light of {ys[0]}. Lit land (brighter than 7) grows from "
             f"{lit[ys[0]] * 100:.0f} % to {lit[ys[-1]] * 100:.0f} % of the country. Two kinds of satellite meet at 2013/2014, so read the long trend, not the step.")
        nums = [(f"{idx[ys[-1]] / 100:.1f} ×", f"the light of {ys[0]}"), (f"{lit[ys[0]] * 100:.0f} %", f"lit land, {ys[0]}"), (f"{lit[ys[-1]] * 100:.0f} %", f"lit land, {ys[-1]}")]
        return [a, b], nums
    if topic == "animals":
        km = {m: v for m, v in f["km_a_day_by_month"].items() if v is not None}
        best = sorted(km, key=km.get, reverse=True)
        quiet = min(km, key=km.get)
        lt = f["longest_track"]
        a = (f"{f['animals']} tagged animals of the species {f['species']}, tracked from {f['tracked'][0]} to {f['tracked'][1]}: {f['animal_years']} "
             f"animal-years and {f['days_tracked']:,} days with a position, all laid on one calendar. The lines glow where tracks pile up; the dots are "
             "the animals on that day of the year, each with a ten-day tail.")
        b = (f"The bars say when they travel: {km[best[0]]:.0f} km a day in {best[0]} and {km[best[1]]:.0f} km a day in {best[1]}, against "
             f"{km[quiet]:.0f} km a day in {quiet}. The ring follows the longest single track: animal {lt['animal']} in {lt['year']}, {lt['km']:,} km.")
        nums = [(str(f["animals"]), "tagged animals"), (f"{km[best[0]]:.0f} km", f"a day in {best[0]}"), (f"{lt['km']:,} km", "longest track of a year")]
        return [a, b], nums
    if topic == "vortex":
        lo, hi, cap = f["u60_10hPa_min_dec_feb"], f["u60_10hPa_max_dec_feb"], f["polar_cap_temperature_c"]
        var = {"height": "the height of the pressure surface (low inside the vortex)", "temperature": "temperature", "wind": "the west-to-east wind"}[f["variable"]]
        a = (f"The map looks down on the North Pole at {f['level_hPa']} hPa and shows {var}, from {month_day(f['days'][0])} to {month_day(f['days'][1])}. "
             "The dashed ring is 60° N; the chart is the wind along that ring at 10 hPa, averaged round the globe.")
        ev = [e for e in f["wind_reverses_on"]]
        if ev:
            b = (f"The wind falls from {hi['value']:+.0f} m/s ({month_day(hi['day'])}) and turns easterly on {month_day(ev[0])}: a sudden stratospheric "
                 f"warming. Its lowest daily mean is {lo['value']:+.0f} m/s on {month_day(lo['day'])}. The mean temperature north of 60° N at this level "
                 f"ranges from {cap['min']:.0f} to {cap['max']:.0f} °C, warmest on {month_day(cap['warmest_day'])}.")
        else:
            b = (f"The wind never turns easterly: from December to February it stays between {lo['value']:+.0f} m/s ({month_day(lo['day'])}) and "
                 f"{hi['value']:+.0f} m/s ({month_day(hi['day'])}), and the vortex stays cold and close to the pole. The mean temperature north of "
                 f"60° N ranges from {cap['min']:.0f} to {cap['max']:.0f} °C.")
        nums = [(f"{lo['value']:+.0f} m/s", "lowest 60° N wind, Dec to Feb"), (f"{hi['value']:+.0f} m/s", "highest"),
                (month_day(ev[0])[:-5] if ev else "none", "day the wind reverses")]
        return [a, b], nums
    if topic == "seaice":
        ext = f["extent_million_km2"]
        y0, y1 = str(f["years"][0]), str(f["years"][1])
        a = (f"The mean ice concentration of every {f['month']} from {y0} to {y1}, in the polar projection of the data. The amber line is where the "
             f"ice edge (15 % ice) lay in {f['month']} {y0}; the poster shows the year with the least ice.")
        b = (f"The index gives {ext[y0]:.2f} million km² of ice extent for {f['month']} {y0} and {ext[y1]:.2f} for {y1}. The least was "
             f"{f['least']['extent']:.2f} million km² in {f['least']['year']}, the most {f['most']['extent']:.2f} in {f['most']['year']}. A straight line "
             f"through all the years falls by {abs(f['trend_million_km2_per_decade']):.2f} million km² per decade "
             f"({abs(f['trend_percent_per_decade_of_first_ten_years']):.0f} % of the first ten years' mean)."
             if f["trend_million_km2_per_decade"] < 0 else
             f"The index gives {ext[y0]:.2f} million km² of ice extent for {f['month']} {y0} and {ext[y1]:.2f} for {y1}. The least was "
             f"{f['least']['extent']:.2f} million km² in {f['least']['year']}, the most {f['most']['extent']:.2f} in {f['most']['year']}.")
        nums = [(f"{ext[y0]:.2f}", f"million km², {y0}"), (f"{f['least']['extent']:.2f}", f"the least, {f['least']['year']}"),
                (f"{f['trend_million_km2_per_decade']:+.2f}", "million km² per decade")]
        return [a, b], nums
    q = f["largest"]
    a = (f"{f['earthquakes']:,} earthquakes of magnitude {f['min_magnitude']:g} and above, {f['place']}, from {f['years'][0]} to {month_day(f['last_day'])}: "
         f"about {f['mean_per_year']:.0f} a year. Each adds the same dot of light, so brightness is how often the ground broke there.")
    b = (f"The largest is magnitude {q[0]['magnitude']:.1f} on {month_day(q[0]['day'])} ({q[0]['place']}), then magnitude {q[1]['magnitude']:.1f} on "
         f"{month_day(q[1]['day'])} ({q[1]['place']}). The busiest year is {f['busiest_year']['year']} with {f['busiest_year']['count']} earthquakes.")
    nums = [(f"{f['earthquakes']:,}", "earthquakes"), (f"M {q[0]['magnitude']:.1f}", "the largest"), (str(f["busiest_year"]["year"]), "busiest year")]
    return [a, b], nums


#: the topics whose data grow: their notebooks and scripts make the newest data by default (DATA = "latest")
GROWING = ("economy", "seaice", "quakes")


def colab_values(topic: str, key: str, full: bool = True) -> str:
    return "\n".join([f'PRESET = "{key}"', *(['DATA = "recorded"'] if topic in GROWING else []), "MAKE_POSTER = True", "MAKE_GIF = True", "MAKE_VIDEO = True", f"FULL_SIZE = {full}"])


# ------------------------------------------------------------------------------------------------------------ item page
def item_page(topic: str, key: str, rec: dict) -> str:
    from gismaps import themes

    t = CT.TOPICS[topic]
    p = themes.presets(topic)[key]
    stem, base = t["stem"], f"media/themes/{topic}_{key}"
    paras, nums = what(topic, rec)
    minus = lambda x: re.sub(r"(?<![\w.])-(?=\d)", "−", x)          # a true minus sign before a number
    paras, nums = [minus(x) for x in paras], [(minus(x), y) for x, y in nums]
    script = (ROOT / "tutorials" / f"{stem}.py").read_text(encoding="utf-8")
    module = (ROOT / "gismaps" / "themes" / f"{topic}.py").read_text(encoding="utf-8")
    name = Path(stem).name
    has_gif = (MEDIA / f"{topic}_{key}.gif").exists()
    cmd_script = f"python tutorials/{stem}.py --preset {key} --outputs poster,gif,video --full" + (" --data recorded" if topic in GROWING else "")
    looks_block = looks_row(topic, key, rec, base, has_gif)
    native = f"{topic}_{key}" in NATIVE_MAPS
    body = f'''{nav(PAGE[topic])}{crumbs(("explore-themes.html", CT.SECTION), (PAGE[topic], t["title"]), p["title"])}<main>
<section style="padding-top:8px"><div class="wrap">
<article class="card" id="{topic}-{key}">
<div class="media">
<figure><figcaption>The poster (tap for full size)</figcaption><a id="v_plink" href="{base}.jpg"><img id="v_poster" class="poster" width="800" height="450" src="{base}_800.jpg" alt="{E(p["title"])}: the poster"></a></figure>
<figure><figcaption id="v_vcap">The video</figcaption><video id="v_video" controls muted loop playsinline preload="none" poster="{base}_800.jpg" width="800" height="450"><source src="{base}.mp4" type="video/mp4"></video></figure>
<figure id="v_giffig" style="display:none"><figcaption>The GIF</figcaption><img id="v_gif" class="poster" width="640" height="360" alt="{E(p["title"])}: the GIF"></figure>
<div class="under"><a id="v_l_jpg" href="{base}.jpg">Poster, full size (JPG)</a><a id="v_l_mp4" href="{base}.mp4">Video (MP4)</a>{f'<a id="v_l_gif" href="{base}.gif">GIF</a>' if has_gif else ""}<a id="v_l_json" href="{base}.json">Recorded parameters (JSON)</a></div>
{looks_block}
</div>
<div class="text">
<p class="kicker">{E(CT.SECTION)} · {E(t["title"])}</p>
<h3>{E(p["title"])}</h3>
<ul class="facts">{"".join(f"<li><b>{E(a)}</b>{E(b)}</li>" for a, b in nums)}</ul>
{"".join(f'<p class="what">{E(x)}</p>' for x in paras)}
<p class="note">{E(t["caution"])}</p>
<div class="btns"><a class="btn primary" href="{cat.colab_url(stem)}" target="_blank" rel="noopener">Reproduce this: Open in Colab</a>
<a class="btn" href="{cat.colab_url(CT.CUSTOM["stem"])}" target="_blank" rel="noopener">Make your own: Open in Colab</a>
<a class="btn" href="{PAGE[topic]}#make">Set up your own here</a> <a class="btn" href="tutorials/{name}.html">Read the notebook</a></div>
<h4>Make this one again</h4>
<p class="what" style="font-size:15px">1 · Install (Python 3.10 or newer; no key, no account):</p>
<pre>{E(rec["install"])}</pre>
<p class="what" style="font-size:15px;margin-top:10px">2 · One command makes the poster, the GIF and the video of this page:</p>
<pre id="v_cmd">{E(rec["command"])}</pre>
<div id="v_own_only"><p class="what" style="font-size:15px;margin-top:10px">The same as the tutorial script of the repository (from a clone):</p>
<pre>{E(cmd_script)}</pre></div>
<p class="what" style="font-size:15px;margin-top:10px">In Python:</p>
<pre id="v_py">{E(rec["python"])}</pre>
<div id="v_own_only2"><p class="what" style="font-size:15px;margin-top:10px">Or in the Colab notebook: set the form of the Settings cell to these values, then Runtime ▸ Run all.</p>
<pre>{E(colab_values(topic, key))}</pre></div>
<p class="what" id="v_theme_only" style="font-size:15px;margin-top:10px;display:none">In Colab: open the make-your-own notebook (button above), choose this topic and put the name of the look in <code>THEME</code>. {NATIVE_NOTE if native else STUDIO_NOTE}</p>
<p class="what" style="font-size:14.5px;color:var(--muted)">The recorded parameters and the numbers printed on this picture: <a href="{base}.json">{topic}_{key}.json</a>. Without <code>--full</code> the same command makes a quick small version (1280 × 720).</p>
<p class="what" style="font-size:14.5px;color:var(--muted)">Every picture and frame carries the line “{E(rec.get("credit_line") or "Map created by …")}”. When you change the map, put your own name: <code>--author "Your Name"</code> (or <code>AUTHOR</code> in the Colab form); <code>--no-author</code> leaves the line out. The data credits stay.</p>
<h4>Data and credits</h4>{data_list(topic)}
<h4>Steps</h4><ol class="steps">{"".join(f"<li>{E(s)}</li>" for s in t["steps"])}</ol>
<h4>Tools</h4><p class="tools">{E(t["tools"])}</p>
<details><summary>The full Python code: the tutorial script (tutorials/{stem}.py)</summary><pre><code>{E(script)}</code></pre></details>
<details><summary>The full Python code: the module that draws it (gismaps/themes/{topic}.py)</summary><pre><code>{E(module)}</code></pre></details>
<p class="what" style="font-size:14.5px;color:var(--muted);margin-top:12px">The shared pieces (frame, charts, the frame workers, the JSON record) are in <a href="{cat.BLOB}/gismaps/themes/core.py" target="_blank" rel="noopener">gismaps/themes/core.py</a>.</p>
</div>
</article>
</div></section>
<div class="wrap"><div class="btns back"><a class="btn" href="{PAGE[topic]}">← {E(t["title"])}</a><a class="btn" href="explore-themes.html">{E(CT.SECTION)}</a></div></div>
</main>
'''
    return head(p["title"], p["blurb"], f"{base}_800.jpg") + body + FOOT


STUDIO_NOTE = ("A themed map is drawn by the Map Studio of the package from the inputs that ship with it; the numbers on this page are "
               "those of the map in its own look, and the record of the themed map is linked under the pictures.")
NATIVE_NOTE = ("The Map Studio has no scene for this map, so a theme keeps the map's own layout, data and numbers and changes its "
               "colours: the ground, land, coast, type, accent and the palette of the glow. The glow of light needs a dark ground, so "
               "this map takes the dark themes (ocean_deep, chalkboard, blueprint, night_satellite, classic_dark, and risograph_dark: the risograph look on a deep indigo ground). The record of "
               "each look is linked under the pictures.")
#: the ready-made maps that take a theme on their own layout (tools/themes_variants.py NATIVE)
NATIVE_MAPS = {"population_bangladesh_change", "economy_gdp_world", "economy_lights_bangladesh", "seaice_antarctic_february",
               "quakes_japan", "quakes_sumatra"}


def looks_row(topic: str, key: str, rec: dict, base: str, has_gif: bool) -> str:
    """The looks of one ready-made map as tick-one pictures (from docs/media/themes/variants/variants.json, made by
    tools/themes_variants.py); choosing one swaps the poster, the film, the GIF and the links, and rewrites the code."""
    f = MEDIA / "variants" / "variants.json"
    doc = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    rows = doc.get("variants", {}).get(f"{topic}_{key}", [])
    if not rows:
        why = doc.get("not_themed", {}).get(f"{topic}_{key}")
        return (f'<p class="what" style="font-size:14.5px;color:var(--muted)">This map is shown in its own look only: {E(why)}. '
                f'The other maps of this topic have a row of looks to choose from.</p>') if why else ""
    data = [dict(theme="", poster=f"{base}.jpg", small=f"{base}_800.jpg", video=f"{base}.mp4", gif=f"{base}.gif" if has_gif else "",
                 json=f"{base}.json", command=rec["command"], python=rec["python"], cap="The video")]
    for r in rows:
        stem = r["poster"][:-4]
        data.append(dict(theme=r["theme"], poster=r["poster"], small=r["poster"], video=r.get("video", ""), gif=r.get("gif", ""), json=f"{stem}.json",
                         command=r["command"], python=r["python"],
                         cap=("The video (full size, 1920 × 1080)" if str(r.get("film", "")).startswith("full size") else
                              "The video (quick size, 1280 × 720; the command below makes it 1920 × 1080)" if f"{topic}_{key}" in NATIVE_MAPS
                              else "The video (quick size, 960 × 540; the command below makes it 1920 × 1080)")))
    cells = []
    for i, d in enumerate(data):
        name = d["theme"] or "own look"
        thumb = f"{base}_800.jpg" if i == 0 else d["poster"][:-4] + "_480.jpg"
        cells.append(f'<label class="look"><input type="radio" name="v_look" value="{i}"{" checked" if i == 0 else ""}>'
                     f'<img loading="lazy" width="320" height="180" src="{E(thumb)}" alt="This map in the look {E(name)}"><span>{E(name.replace("_", " "))}</span></label>')
    js = """<script>(function(){
  var V = JSON.parse(document.getElementById("v_data").textContent), $ = function(i){ return document.getElementById(i); };
  function show(i){ var d = V[i], v = $("v_video");
    $("v_poster").src = d.small; $("v_plink").href = d.poster; $("v_l_jpg").href = d.poster; $("v_l_mp4").href = d.video; $("v_l_json").href = d.json;
    if($("v_l_gif")){ $("v_l_gif").href = d.gif || "#"; $("v_l_gif").style.display = d.gif ? "" : "none"; }
    v.pause(); v.parentNode.style.display = d.video ? "" : "none"; $("v_l_mp4").style.display = d.video ? "" : "none";
    if(d.video){ v.poster = d.small; v.querySelector("source").src = d.video; v.load(); } $("v_vcap").textContent = d.cap;
    $("v_giffig").style.display = (d.theme && d.gif) ? "" : "none"; if(d.theme && d.gif){ $("v_gif").src = d.gif; }
    $("v_cmd").textContent = d.command; $("v_py").textContent = d.python;
    $("v_own_only").style.display = $("v_own_only2").style.display = d.theme ? "none" : ""; $("v_theme_only").style.display = d.theme ? "" : "none"; }
  [].forEach.call(document.querySelectorAll('input[name="v_look"]'), function(x){ x.addEventListener("change", function(){ show(+x.value); }); });
})();</script>"""
    return (f'<h4 style="margin-top:14px">Looks: pick one by its picture</h4>'
            f'<p class="what" style="font-size:14.5px;color:var(--muted)">The same map in its own look and in {len(rows)} themes. Tap one: the poster changes (and the film and GIF, where that look has one), and so do the command and the Python call below (the only difference is <code>--theme</code>; the command makes the poster, the GIF and the film of that look on your machine).</p>'
            f'<div class="looks" style="grid-template-columns:repeat(2,minmax(0,1fr))">{"".join(cells)}</div>'
            f'<script type="application/json" id="v_data">{json.dumps(data).replace("</", "<\\/")}</script>{js}')


# -------------------------------------------------------------------------------------------------------- explorer page
JS = r"""
(function(){
  var $ = function(id){ return document.getElementById(id); };
  function vals(){ var v = {}; FORM.forEach(function(f){ v[f.p] = ($("f_"+f.p).value||"").trim(); }); return v; }
  function ticks(){ return [].filter.call(document.querySelectorAll('input[name="x_out"]'), function(x){ return x.checked; }).map(function(x){ return x.value; }); }
  function q(s){ return (/[\s,]/.test(s) || /^-/.test(s)) ? '="'+s+'"' : " "+s; }
  function out(){
    var v = vals(), o = ticks(), full = $("x_full").checked, preset = $("f_PRESET").value; if(!o.length){ o = ["poster"]; }
    var T = function(k){ return o.indexOf(k) >= 0 ? "True" : "False"; };
    var lines = ['PRESET = "'+preset+'"'], cli = "python -m gismaps.themes "+TOPIC+" make", py = [];
    if(preset !== "none"){ cli += " --preset "+preset; py.push('preset="'+preset+'"'); }
    else { FORM.forEach(function(f){
        var s = v[f.p], num = f.num && s !== "" && !isNaN(+s);
        lines.push(f.c+" = "+(num ? s : '"'+s+'"'));
        if(f.p === "author" && s === ""){ cli += " --no-author"; py.push("author=None"); }
        else if(s !== "" && s !== String(f.d)){ cli += " --"+f.p.replace(/_/g,"-")+q(s); py.push(f.p+"="+(num ? s : '"'+s+'"')); } }); }
    var th = (document.querySelector('input[name="x_theme"]:checked')||{}).value || "";
    if(th){ cli += " --theme "+th; py.push('theme="'+th+'"'); }
    lines = lines.concat(["MAKE_POSTER = "+T("poster"), "MAKE_GIF = "+T("gif"), "MAKE_VIDEO = "+T("video"), "FULL_SIZE = "+(full?"True":"False")]);
    if(th){ lines = ["# a theme is set in the make-your-own notebook (button below):", 'TOPIC = "'+TOPIC+'"', 'THEME = "'+th+'"', "# then the place, the years and the other choices in that notebook's form", "MAKE_POSTER = "+T("poster"), "MAKE_GIF = "+T("gif"), "MAKE_VIDEO = "+T("video"), "FULL_SIZE = "+(full?"True":"False")]; }
    $("xcolab_own").style.display = th ? "inline-flex" : "none";
    $("xcolab").textContent = lines.join("\n");
    $("xcli").textContent = cli+" --outputs "+o.join(",")+(full?" --full":"");
    $("xpy").textContent = "from gismaps import themes\n\nmade = themes.make(\""+TOPIC+"\", "+py.concat(['outputs=("'+o.join('", "')+'",)', "fast="+(full?"False":"True")]).join(", ")+")";
    $("xmsg").textContent = preset !== "none" ? "A ready-made map is selected: the choices below it are not used. Choose “None” to use your own." : "";
    if(typeof draw === "function"){ draw(v); }
  }
  [].forEach.call(document.querySelectorAll('[id^="f_"], input[name="x_out"], input[name="x_theme"], #x_full'), function(x){ x.addEventListener("change", out); x.addEventListener("input", out); });
  [].forEach.call(document.querySelectorAll("[data-copy]"), function(b){ b.addEventListener("click", function(){
    var t = $(b.getAttribute("data-copy")).textContent;
    (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function(){ b.textContent = "Copied"; setTimeout(function(){ b.textContent = "Copy"; }, 1400); })
      .catch(function(){ var r = document.createRange(); r.selectNodeContents($(b.getAttribute("data-copy"))); var s = getSelection(); s.removeAllRanges(); s.addRange(r); }); }); });
  var map = null, shapes = [], draw = null;
  function clear(){ shapes.forEach(function(s){ map.removeLayer(s); }); shapes = []; }
  function add(s){ shapes.push(s.addTo(map)); return s; }
  function point(v){ var m = /^\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)\s*$/.exec(v.point||""); return m ? [+m[1], +m[2]] : null; }
  function ensureMap(){ if(map || !window.L || !MAPCFG) return;
    map = L.map("xmap",{scrollWheelZoom:false,worldCopyJump:true}).setView(MAPCFG.start, MAPCFG.zoom);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:9,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
    map.on("click", function(e){ var lon = ((e.latlng.lng + 540) % 360) - 180; $("f_point").value = e.latlng.lat.toFixed(2)+", "+lon.toFixed(2);
      if($("f_PRESET").value !== "none"){ $("f_PRESET").value = "none"; } out(); });
    draw = function(v){ clear(); var p = point(v); if(!p) return; add(L.marker(p));
      if(MAPCFG.radius && v[MAPCFG.radius]){ add(L.circle(p,{radius:+v[MAPCFG.radius]*1000,color:"#f2b33d",weight:2,fillOpacity:0.06})); }
      else if(MAPCFG.span && v[MAPCFG.span]){ var s = +v[MAPCFG.span], h = Math.min(s/2*1.38/Math.max(Math.cos(Math.min(Math.abs(p[0]),75)*Math.PI/180),0.2),179);
        add(L.rectangle([[p[0]-s/2,p[1]-h],[p[0]+s/2,p[1]+h]],{color:"#f2b33d",weight:2,fillOpacity:0.06})); } };
    out(); }
  if(MAPCFG){ var s = document.createElement("script"); s.src = LEAFLET_JS; s.onload = ensureMap; document.head.appendChild(s); }
  out();
})();
"""


def field(f) -> str:
    p, c, label, kind, opt = f
    from_default = DEFAULTS[p]
    if kind in ("text", "point"):
        ph = ' placeholder="e.g. 23.7, 90.4"' if kind == "point" else ""
        return f'<div><label class="t" for="f_{p}">{E(label)}</label><input type="text" id="f_{p}" value="{E(str(from_default))}" autocomplete="off"{ph}></div>'
    opts = [(o if isinstance(o, tuple) else (o, str(o))) for o in opt]
    if kind == "combo":                                     # a list to choose from, and free text
        dl = "".join(f'<option value="{E(str(v))}">{E(n)}</option>' for v, n in opts)
        return (f'<div><label class="t" for="f_{p}">{E(label)}</label><input type="text" id="f_{p}" list="l_{p}" value="{E(str(from_default))}" autocomplete="off">'
                f'<datalist id="l_{p}">{dl}</datalist></div>')

    def same(v):
        try:
            return float(v) == float(from_default)
        except (TypeError, ValueError):
            return str(v) == str(from_default)
    o = "".join(f'<option value="{E(str(v))}"{" selected" if same(v) else ""}>{E(n)}</option>' for v, n in opts)
    return f'<div><label class="t" for="f_{p}">{E(label)}</label><select id="f_{p}">{o}</select></div>'


DEFAULTS: dict = {}


def look_picker() -> str:
    """The style gallery as tick-one pictures (from docs/media/themes/looks/looks.json, made by themes_presets.py --looks)."""
    f = MEDIA / "looks" / "looks.json"
    if not f.exists():
        return ""
    out = []
    for i, r in enumerate(json.loads(f.read_text(encoding="utf-8"))["looks"]):
        name = r["theme"] or "own look"
        out.append(f'<label class="look"><input type="radio" name="x_theme" value="{E(r["theme"])}"{" checked" if i == 0 else ""}>'
                   f'<img loading="lazy" width="320" height="180" src="{E(r["picture"])}" alt="The map in the look {E(name)}"><span>{E(name.replace("_", " "))}</span></label>')
    return "".join(out)


def explorer_page(topic: str, recs: dict) -> str:
    from gismaps import themes

    t = CT.TOPICS[topic]
    stem = t["stem"]
    name = Path(stem).name
    spec = themes.parameters(topic)
    DEFAULTS.clear()
    DEFAULTS.update({k: v["default"] for k, v in spec.items()})
    form = CT.FORMS[topic]
    presets = themes.presets(topic)
    popts = '<option value="none">None: my own choices below</option>' + "".join(
        f'<option value="{k}"{" selected" if i == 0 else ""}>{E(p["title"])}</option>' for i, (k, p) in enumerate(presets.items()))
    has_map = topic in CT.MAP_START
    js_form = json.dumps([dict(p=p, c=c, d=DEFAULTS[p], num=isinstance(DEFAULTS[p], (int, float)) and not isinstance(DEFAULTS[p], bool)) for p, c, *_ in form])
    mapcfg = "null"
    if has_map:
        (la, lo), z = CT.MAP_START[topic]
        mapcfg = json.dumps(dict(start=[la, lo], zoom=z, radius="radius_km" if topic == "quakes" else None, span="span" if topic != "quakes" else None))
    tiles = "".join(tile(topic, k, r, t["kicker"]) for k, r in recs.items())
    thumb = next((f"media/themes/{topic}_{k}_800.jpg" for k in recs), None)
    map_html = ('<p class="sub" style="margin-top:14px">Tap the map to choose a point; the box or circle shows about what will be drawn.</p>'
                '<div id="xmap" aria-label="Map: tap to choose the place"></div>') if has_map else ""
    body = f'''{nav(PAGE[topic])}{crumbs(("explore-themes.html", CT.SECTION), t["title"])}<main>
<section><div class="wrap">
<p class="eyebrow">{E(CT.SECTION)} · {E(t["kicker"])}</p>
<h1 style="font-size:clamp(30px,5vw,54px)">{E(t["title"])}</h1>
<p class="lede">{E(t["lede"])}</p>
<h4 class="s" style="margin-top:6px">What you choose</h4>
<ul class="choose">{"".join(f"<li>{E(c)}</li>" for c in t["chooser"])}</ul>
<div class="btns"><a class="btn primary open" href="{cat.colab_url(stem)}" target="_blank" rel="noopener">Reproduce these maps: Open in Colab</a>
<a class="btn" href="{cat.colab_url(CT.CUSTOM["stem"])}" target="_blank" rel="noopener">Make your own: Open in Colab</a>
<a class="btn" href="#make">Set it up here</a><a class="btn" href="#presets">Ready-made maps</a><a class="btn" href="tutorials/{name}.html">Read the notebook</a>
<a class="btn" href="tutorials/07_world_custom.html">Read the make-your-own notebook</a></div>
</div></section>
<section id="presets"><div class="wrap">
<h2>Ready-made maps</h2>
<p class="sub">Each tile opens its own page: the poster, the video, what it shows, and the one command that makes it again.</p>
<div class="tiles">{tiles}</div>
</div></section>
<section id="make"><div class="wrap">
<h2>Make your own</h2>
<p class="sub">Choose here; this page writes the values for the form of the Colab notebook and the command for your own machine. The pictures are drawn by the recipe, in Colab or on your machine, with Python alone: no key and no account are needed.</p>
<h4 class="s">Your choices</h4>
<div class="pick"><div><label class="t" for="f_PRESET">Ready-made map</label><select id="f_PRESET">{popts}</select></div>{"".join(field(f) for f in form)}</div>
{map_html}
<p id="xmsg" style="color:var(--amber)" aria-live="polite"></p>
<h4 class="s">Style: pick a look by its picture</h4>
<p class="sub" style="margin:6px 0 0">The same map (the world's earthquakes) in this section's own look and in thirteen themes. Tap one: the command and the Python call below get <code>--theme</code>. A themed map is drawn from the inputs that ship with the package, so it takes fewer choices (the notebook says which).</p>
<div class="looks">{look_picker()}</div>
<h4 class="s">Outputs</h4>
<div class="ticks"><label><input type="checkbox" name="x_out" value="poster" checked> Poster (PNG)</label><label><input type="checkbox" name="x_out" value="gif" checked> GIF</label><label><input type="checkbox" name="x_out" value="video" checked> Video (MP4)</label><label><input type="checkbox" id="x_full"> Full size (slower)</label></div>
<h4 class="s">1 · For Google Colab</h4>
<p class="sub" style="margin:6px 0 0">Colab cannot take values from a link. Open the notebook, set the form of the Settings cell to these values (or paste these lines over the same lines of that cell), then Runtime ▸ Run all.</p>
<pre id="xcolab"></pre>
<div class="btns"><button class="btn" type="button" data-copy="xcolab">Copy</button> <a class="btn primary open" href="{cat.colab_url(stem)}" target="_blank" rel="noopener">Open in Colab</a>
<a class="btn" id="xcolab_own" style="display:none" href="{cat.colab_url(CT.CUSTOM["stem"])}" target="_blank" rel="noopener">Make your own: Open in Colab</a></div>
<h4 class="s">2 · Or on your own machine</h4>
<pre>{E(CT.PIP)}</pre>
<pre id="xcli"></pre>
<div class="btns"><button class="btn" type="button" data-copy="xcli">Copy</button></div>
<h4 class="s">3 · Or in Python</h4>
<pre id="xpy"></pre>
<div class="btns"><button class="btn" type="button" data-copy="xpy">Copy</button></div>
<p class="note">{E(t["caution"])}</p>
</div></section>
<section><div class="wrap two">
<div><h3>Data and credits</h3>{data_list(topic)}</div>
<div><h3>How it is made</h3><ol class="steps">{"".join(f"<li>{E(s)}</li>" for s in t["steps"])}</ol><p class="tools" style="margin-top:10px">{E(t["tools"])}</p></div>
</div></section>
<div class="wrap"><div class="btns back"><a class="btn" href="explore-themes.html">← {E(CT.SECTION)}</a><a class="btn" href="index.html">The gallery</a></div></div>
</main>
<script>
var TOPIC = {json.dumps(topic)}, FORM = {js_form}, MAPCFG = {mapcfg}, LEAFLET_JS = "{LEAFLET}.js";
{JS}
</script>
'''
    return head(t["title"], t["lede"], thumb, leaflet=has_map) + body + FOOT


def themes_page(recs: dict) -> str:
    n_maps = sum(len(v) for v in recs.values())
    cards = []
    for topic, t in CT.TOPICS.items():
        first = next(iter(recs[topic]), None)
        img = f'<img loading="lazy" width="640" height="360" src="media/themes/{topic}_{first}_thumb.jpg" alt="{E(t["title"])}">' if first else ""
        cards.append(f'<a class="tile" href="{PAGE[topic]}" id="topic-{topic}"><div class="im">{img}</div><div class="tx"><p class="k">{E(t["kicker"])}</p>'
                     f'<h3>{E(t["title"])}</h3><p>{E(t["lede"])}</p></div></a>')
    alltiles = "".join(tile(topic, k, r) for topic in recs for k, r in recs[topic].items())
    rows = "".join(f'<tr><td><a href="{PAGE[k]}">{E(t["title"])}</a></td><td>{E(t["data"][0][0])}</td><td>{E(t["data"][0][2])}</td></tr>' for k, t in CT.TOPICS.items())
    first_img = next((f"media/themes/{topic}_{k}_800.jpg" for topic in recs for k in recs[topic]), None)
    body = f'''{nav("explore-themes.html")}{crumbs(CT.SECTION)}<main>
<header class="hero" style="padding-top:26px"><div class="wrap">
<p class="eyebrow">A thematic section</p>
<h1>World <em>in motion</em></h1>
<p class="lede">{E(CT.SECTION_LEDE)}</p>
<ul class="stats"><li><b>{len(CT.TOPICS)}</b>topics</li><li><b>{n_maps}</b>ready-made maps</li><li><b>3</b>outputs each: poster, GIF, video</li><li><b>0</b>keys needed</li></ul>
</div></header>
<section id="topics"><div class="wrap">
<h2>Choose a topic</h2>
<p class="sub">Every topic has an explorer: choose the place, the time and the variable, and the page writes the Colab values and the one command that draws your map.</p>
<p class="sub">Two kinds of notebook: each topic's own notebook reproduces its maps exactly as shown here, and one <a href="tutorials/07_world_custom.html">make-your-own notebook</a> (<a href="{cat.colab_url(CT.CUSTOM["stem"])}" target="_blank" rel="noopener">open in Colab</a>) takes any topic with every option in one form, prints the code for your choice and runs it.</p>
<div class="tiles">{"".join(cards)}</div>
</div></section>
<section id="maps"><div class="wrap">
<h2>Ready-made maps</h2>
<p class="sub">Each one has its own page with the poster, the video, the numbers it shows, and how to make it again.</p>
<div class="tiles">{alltiles}</div>
</div></section>
<section id="how"><div class="wrap">
<h2>One command each</h2>
<p class="sub">Install once, then every map of this section is one line. The first run downloads the open data it needs and keeps it in <code>gismaps_work/</code>.</p>
<pre>{E(CT.PIP)}
python -m gismaps.themes list
python -m gismaps.themes population make --preset bangladesh --outputs poster,gif,video
python -m gismaps.themes vortex make --winter 2018-19 --variable temperature --outputs poster</pre>
<p class="sub" style="margin-top:14px">Every frame follows the same rules: the title says what the picture shows; the clock is shown twice (the big date and the playhead of the chart); colour maps are ordered by lightness, and a change is drawn on a diverging scale centred on zero; a line on each frame says what is not literal; the data credits carry their licences.</p>
<div class="tablewrap"><table><thead><tr><th>Topic</th><th>Main data source</th><th>Licence</th></tr></thead><tbody>{rows}</tbody></table></div>
</div></section>
<div class="wrap"><div class="btns back"><a class="btn" href="index.html">← Back to the gallery</a></div></div>
</main>
'''
    return head(CT.SECTION, CT.SECTION_LEDE, first_img) + body + FOOT


# ------------------------------------------------------------------------------------------------- tiles, readme, pages
def site_tiles(recs: dict) -> dict:
    from gismaps import themes

    def topic_tile(topic):
        t = CT.TOPICS[topic]
        first = next(iter(recs[topic]), None)
        return dict(id=PAGE[topic][:-5], title=t["title"], subtitle=t["lede"], thumbnail=f"media/themes/{topic}_{first}_thumb.jpg" if first else None,
                    link=PAGE[topic], colab=cat.colab_url(t["stem"]), notebook=f"tutorials/{t['stem']}.ipynb",
                    command=f"python -m gismaps.themes {topic} make --preset {first} --outputs poster,gif,video", chooser=t["chooser"],
                    presets=[dict(id=k, title=themes.presets(topic)[k]["title"], link=f"item-themes-{topic}-{k}.html", thumbnail=f"media/themes/{topic}_{k}_thumb.jpg",
                                  poster=f"media/themes/{topic}_{k}.jpg", video=f"media/themes/{topic}_{k}.mp4",
                                  gif=f"media/themes/{topic}_{k}.gif" if (MEDIA / f"{topic}_{k}.gif").exists() else None,
                                  parameters=f"media/themes/{topic}_{k}.json", command=r["command"]) for k, r in recs[topic].items()])
    first = next((f"media/themes/{topic}_{k}_thumb.jpg" for topic in recs for k in recs[topic]), None)
    return dict(about="Tiles of the 'World in motion' section for docs/index.html. Paths are relative to docs/.",
                section=dict(id="explore-themes", title=CT.SECTION, subtitle=CT.SECTION_LEDE, link="explore-themes.html", thumbnail=first),
                explorers=[topic_tile(t) for t in CT.TOPICS])


def readme(recs: dict) -> str:
    from gismaps import themes

    out = [f"# {CT.SECTION}: every command", "",
           CT.SECTION_LEDE, "",
           "Install (Python 3.10 or newer; no key, no account):", "", "```", CT.PIP, "```", "",
           "From a clone of the repository: `pip install -e \".[themes]\"`. List the topics and the choices of one topic:", "",
           "```", "python -m gismaps.themes list", "python -m gismaps.themes population list", "```", "",
           "Every ready-made map of the site is made by one of the commands below (add `--full` for the size on the site: poster "
           "3840 × 2160, video 1920 × 1080). Next to each picture the code writes a JSON file with the parameters, the command and the "
           "numbers printed on the frame; the copies for the site are in `docs/media/themes/`. `python tools/check_themes.py --presets` "
           "runs every recorded command again in a fresh virtual environment.", "",
           "**Newest data.** Sea ice, World Bank indicators, night lights and earthquakes grow every month or year. Without a preset "
           "their years end at `latest` (for example `--years 1990-latest`): the newest data on record when you run the command, and "
           "the frame, the JSON record (`data_version`) and the notebooks say which version was used. A ready-made map keeps the "
           "years recorded on the site, for an exact copy; add `--data latest` to make the same map up to the newest data "
           "(`DATA = \"latest\"`, the default in the notebooks).", "",
           "**Looks.** Every ready-made map is on the site in its own look and in three themes, as posters; the item page "
           "lets you pick one and shows its command (`--theme <name>`), which makes the poster, the GIF and the film of that look. "
           "A few looks also have their film on the site. `python tools/check_themes_combos.py` runs nine representative "
           "combinations of choices at FAST size (posters and short test clips).", ""]
    c = CT.CUSTOM
    out += [f"**Make your own** ({c['one']}) `tutorials/{c['stem']}.py` · [notebook](tutorials/{c['stem']}.ipynb) · [Colab]({cat.colab_url(c['stem'])}). "
            "Every map carries the credit line \"Map created by Shammunul Islam\"; `--author \"Your Name\"` changes it and `--no-author` leaves it out.", ""]
    for topic, t in CT.TOPICS.items():
        out += [f"## {t['n']} · {t['title']}", "", t["one"], "",
                f"Tutorial: `tutorials/{t['stem']}.py` · [notebook](tutorials/{t['stem']}.ipynb) · [Colab]({cat.colab_url(t['stem'])}) · "
                f"[explorer page]({cat.PAGES}/{PAGE[topic]})", "",
                "| Ready-made map | Command | Parameters |", "|---|---|---|"]
        for k, p in themes.presets(topic).items():
            cmd = f"python -m gismaps.themes {topic} make --preset {k} --outputs poster,gif,video --full"
            rec = f"[JSON](docs/media/themes/{topic}_{k}.json)" if k in recs[topic] else "(not rendered for the site)"
            out.append(f"| {p['title']} | `{cmd}` | {rec} |")
        out += ["", "The same from the tutorial script: `python tutorials/" + t["stem"] + ".py --preset " + next(iter(themes.presets(topic))) + " --outputs poster,gif,video --full`.", "",
                "Data: " + "; ".join(f"{n} ({lic})" for n, _u, lic in t["data"]) + ".", ""]
    return "\n".join(out)


def notebook_pages() -> None:
    """docs/tutorials/0N_<topic>.html from the executed notebooks (as tools/build_site.py does for the recipes)."""
    import build_site as BS

    out = DOCS / "tutorials"
    out.mkdir(parents=True, exist_ok=True)
    for t in [*CT.TOPICS.values(), CT.CUSTOM]:
        stem = t["stem"]
        nb = ROOT / "tutorials" / f"{stem}.ipynb"
        name = Path(stem).name
        subprocess.run([sys.executable, "-m", "nbconvert", "--to", "html", "--template", "lab", "--theme", "dark",
                        "--output-dir", str(out), "--output", f"{name}.html", str(nb)], check=True)
        f = out / f"{name}.html"
        s = f.read_text(encoding="utf-8")
        s = re.sub(r'<script src="https?://[^"]+"[^>]*>\s*</script>', "", s)
        s = re.sub(r"/\*[^*]*auto-generated\s+by[^*]*\*/", "", s)
        s = re.sub(r"is generated\s+by Mermaid", "comes from Mermaid", s)
        s = re.sub(r"<title>.*?</title>", f"<title>{E(CT.SECTION)} {t['n']} · {E(t['title'])} · GIS map tutorials</title>", s, count=1, flags=re.S)
        if 'name="viewport"' not in s:
            s = s.replace("<head>", '<head><meta name="viewport" content="width=device-width, initial-scale=1">', 1)
        bar = BS.BAR.format(colab=cat.colab_url(stem), nb=f"{cat.BLOB}/tutorials/{stem}.ipynb", py=f"{cat.BLOB}/tutorials/{stem}.py")
        bar = bar.replace('href="../index.html"', 'href="../explore-themes.html"').replace("← GIS map tutorials", f"← {CT.SECTION}")
        s = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + bar, s, count=1)
        f.write_text(s, encoding="utf-8", newline="\n")
        print(f"docs/tutorials/{name}.html  {f.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    recs = records()
    for topic in CT.TOPICS:
        (DOCS / PAGE[topic]).write_text(explorer_page(topic, recs[topic]), encoding="utf-8", newline="\n")
        for key, rec in recs[topic].items():
            (DOCS / f"item-themes-{topic}-{key}.html").write_text(item_page(topic, key, rec), encoding="utf-8", newline="\n")
        print(f"docs/{PAGE[topic]} + {len(recs[topic])} item page(s)")
    (DOCS / "explore-themes.html").write_text(themes_page(recs), encoding="utf-8", newline="\n")
    (ROOT / "SITE_TILES.json").write_text(json.dumps(site_tiles(recs), indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    text = readme(recs)
    (ROOT / "README_THEMES.md").write_text(text, encoding="utf-8", newline="\n")
    rd = ROOT / "README.md"                                  # the same list inside the README, between two marks
    old = rd.read_text(encoding="utf-8")
    inner = text.replace("# World in motion: every command", "## World in motion: every command", 1).replace("\n## ", "\n### ")
    block = "<!-- world in motion explorer: start -->\n" + inner + "\n<!-- world in motion explorer: end -->"
    if "<!-- world in motion explorer: start -->" in old:
        new = re.sub(r"<!-- world in motion explorer: start -->.*?<!-- world in motion explorer: end -->", lambda m: block, old, flags=re.S)
    else:
        new = old.rstrip("\n") + "\n\n" + block + "\n"
    rd.write_text(new, encoding="utf-8", newline="\n")
    print("docs/explore-themes.html, SITE_TILES.json, README_THEMES.md, README.md (section World in motion)")
    if "--notebooks" in sys.argv:
        notebook_pages()


if __name__ == "__main__":
    main()
