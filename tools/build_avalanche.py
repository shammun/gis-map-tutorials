"""Build everything of the mountain-film explorer that is generated: the notebooks, the two web pages, the tile entry,
the preset record and the README block.

    python tools/build_avalanche.py notebooks [--no-exec]     # tutorials/explorers/12_avalanche{,_custom}.ipynb and their Colab twins
    python tools/build_avalanche.py pages                     # docs/tutorials/12_avalanche{,_custom}.html from the executed notebooks
    python tools/build_avalanche.py site                      # docs/explore-avalanche.html, docs/item-explore-avalanche-*.html,
                                                              # docs/tiles/avalanche.json, SITE_TILES.json entry, README block
    python tools/build_avalanche.py looks                     # docs/media/explore/avalanche_looks/<theme>.jpg: one picture per look
    python tools/build_avalanche.py variants <posters folder> <films folder>   # the look variants of the preset into docs/
    python tools/build_avalanche.py media <folder>            # copy a FULL run's outputs into docs/media/explore and docs/explore

The pages are written from the presets (``gismaps/avalanche/presets.py``) and the record a run leaves next to its
outputs (``avalanche_<preset>.json``), so the numbers on the pages are the numbers of the film.
"""
from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog  # noqa: E402

STEM = "explorers/12_avalanche"
PIP_EXTRA = "rasterio==1.5.2 pystac-client==0.9.1 icechunk==2.3.1 zarr==3.4.2 pydap==3.5.11"
catalog.TUTORIALS[STEM] = dict(
    n="Explorer 12", title="A mountain, a storm and the slopes where avalanches start",
    one=("Makes a 45-second 3-D film, a poster, a GIF and a layer page for any mountain and span of days, from Copernicus DEM, "
         "Sentinel-2, NOAA GFS and OpenStreetMap; the preset is the Himlung Himal base-camp avalanche of 27 September 2026."),
    pip=PIP_EXTRA)
STEM2 = "explorers/12_avalanche_custom"
catalog.TUTORIALS[STEM2] = dict(
    n="Explorer 12b", title="Make your own mountain film",
    one=("The form for every option of the mountain film: any peak (name or lat, lon), any storm days since May 2021, the layers, the look, the "
         "orientation and the outputs, with the code and the command for your choices and three worked examples."),
    pip=PIP_EXTRA)
COLAB = catalog.colab_url(STEM)
COLAB2 = catalog.colab_url(STEM2)
PIP = f"pip install git+{catalog.GITHUB} {PIP_EXTRA}"
MEDIA = ROOT / "docs" / "media" / "explore"
VARIANTS = ("ink_wash", "paper_atlas", "sand_terracotta", "classic_dark", "risograph")       # the looks the preset is also shown in (besides nordic_light)
VARIANT_FILMS = ("ink_wash", "paper_atlas")                      # of those, the ones also made as a short film + GIF (render budget)
VARIANT_SCENES = "mountain,storm,slope"                         # the shorter cut of the variant films
E = html.escape


def notebooks(execute: bool = True) -> None:
    import build_notebooks as bn

    only = [a for a in sys.argv[2:] if not a.startswith("--")]
    for stem in (STEM, STEM2):
        if not only or any(o in stem for o in only):
            bn.build(ROOT / "tutorials" / f"{stem}.py", execute=execute)
            if execute:
                tidy(ROOT / "tutorials" / f"{stem}.ipynb")


def tidy(nb_path: Path) -> None:
    """Make an executed notebook fit to publish: folders given through GIS_OUT / GISMAPS_WORK are printed as the
    default relative ones ("out", "gismaps_work"), and warnings written by packages (stderr) are dropped."""
    import os

    import nbformat

    nb = nbformat.read(nb_path, as_version=4)
    swaps = []
    for var, plain in (("GIS_OUT", "out"), ("GISMAPS_WORK", "gismaps_work")):
        v = os.environ.get(var)
        if v:
            for form in {str(Path(v)), Path(v).as_posix(), v}:
                swaps.append((form, plain))
    for c in nb.cells:
        if c.cell_type != "code":
            continue
        c["outputs"] = [o for o in c.get("outputs", []) if not (o.get("output_type") == "stream" and o.get("name") == "stderr")]
        for o in c["outputs"]:
            if o.get("output_type") == "stream":
                for a, b in sorted(swaps, key=lambda x: -len(x[0])):
                    o["text"] = o["text"].replace(a, b)
    nbformat.write(nb, nb_path)


def pages() -> None:
    """The two executed notebooks as web pages (``docs/tutorials/``), made the way ``build_site.py`` makes the others."""
    import build_site as bs

    keep = dict(catalog.TUTORIALS)
    try:
        catalog.TUTORIALS.clear()
        catalog.TUTORIALS.update({k: keep[k] for k in (STEM, STEM2)})
        bs.tutorial_pages()
    finally:
        catalog.TUTORIALS.clear()
        catalog.TUTORIALS.update(keep)


# ----------------------------------------------------------------------------------------------------------- media
def media(folder: Path, key: str = "himlung_2026") -> None:
    """Copy the outputs of a FULL run into the site: film (and a smaller site copy), poster (PNG, JPEG, thumbnail), GIF,
    the layer page and the record."""
    from PIL import Image

    from gismaps.look import mapkit

    MEDIA.mkdir(parents=True, exist_ok=True)
    stem = f"avalanche_{key}"
    shutil.copy2(folder / f"{stem}.mp4", MEDIA / f"{stem}.mp4")
    mapkit.site_copy(folder / f"{stem}.mp4", MEDIA / f"{stem}_720.mp4", width=1280, crf=27)
    shutil.copy2(folder / f"{stem}.gif", MEDIA / f"{stem}.gif")
    shutil.copy2(folder / f"{stem}_poster.png", MEDIA / f"{stem}_poster.png")
    im = Image.open(folder / f"{stem}_poster.png").convert("RGB")
    im.save(MEDIA / f"{stem}_poster.jpg", "JPEG", quality=86, optimize=True)
    a = im.copy()
    a.thumbnail((800, 1200))
    a.save(MEDIA / f"{stem}_poster_800.jpg", "JPEG", quality=84, optimize=True)
    w, h = im.size
    crop = im.crop((70, 330, w - 70, 330 + int((w - 140) * 10 / 16)))          # the 3-D picture of the poster, 16:10
    crop.thumbnail((640, 400))
    crop.save(MEDIA / f"{stem}_thumb.jpg", "JPEG", quality=84, optimize=True)
    dst = ROOT / "docs" / "explore" / stem
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(folder / f"{stem}_page", dst)
    data = ROOT / "docs" / "data"
    data.mkdir(parents=True, exist_ok=True)
    shutil.copy2(folder / f"{stem}.json", data / f"{stem}.json")
    print("media copied:", ", ".join(sorted(p.name for p in MEDIA.glob(stem + "*"))))


def looks(key: str = "himlung_2026") -> None:
    """One small picture of the film's storm scene in every look, for the picture picker of the explorer page."""
    from gismaps.avalanche import make as mk
    from gismaps.avalanche.project import Project

    P = Project(mk.build_spec(preset=key), fast=True)
    mk.look_stills(P, MEDIA / "avalanche_looks", size=(480, 270))


def variants(posters: Path, films: Path, key: str = "himlung_2026") -> None:
    """Copy the look variants of a preset into the site: the poster (PNG, JPEG, 800 px, thumbnail), the short film,
    its GIF, and a record with the two commands that made them."""
    from PIL import Image

    data = ROOT / "docs" / "data"
    data.mkdir(parents=True, exist_ok=True)
    for th in VARIANTS:
        stem = f"avalanche_{key}_{th}"
        im = Image.open(posters / f"{stem}_poster.png").convert("RGB")
        shutil.copy2(posters / f"{stem}_poster.png", MEDIA / f"{stem}_poster.png")
        im.save(MEDIA / f"{stem}_poster.jpg", "JPEG", quality=86, optimize=True)
        a = im.copy()
        a.thumbnail((800, 1200))
        a.save(MEDIA / f"{stem}_poster_800.jpg", "JPEG", quality=84, optimize=True)
        w, h = im.size
        crop = im.crop((70, 330, w - 70, 330 + int((w - 140) * 10 / 16)))
        crop.thumbnail((640, 400))
        crop.save(MEDIA / f"{stem}_thumb.jpg", "JPEG", quality=84, optimize=True)
        film = th in VARIANT_FILMS and (films / f"{stem}.mp4").is_file()
        if film:
            shutil.copy2(films / f"{stem}.mp4", MEDIA / f"{stem}.mp4")
            shutil.copy2(films / f"{stem}.gif", MEDIA / f"{stem}.gif")
        rec = {"preset": key, "theme": th, "poster": f"python -m gismaps.avalanche make --preset {key} --theme {th} --outputs poster --size FULL",
               "film": f"python -m gismaps.avalanche make --preset {key} --theme {th} --outputs video,gif --size FULL --scenes {VARIANT_SCENES}",
               "files": ["poster", "video", "gif"] if film else ["poster"],
               "note": ("the variant film is a shorter cut (the mountain, the storm, the slopes) at 1920 x 1080, 30 frames a second, from the same 30-m heights as the default film, so its numbers are the same; drop --scenes for the whole film in this look"
                        if film else "this look was made as a poster only; the film command above makes its film (a shorter cut) when you want one")}
        (data / f"{stem}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    print("variants copied:", ", ".join(VARIANTS))


# ----------------------------------------------------------------------------------------------------------- pages
def head(title: str, desc: str, image: str) -> str:
    css = (Path(__file__).with_name("avalanche_site.css")).read_text(encoding="utf-8")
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
<meta property="og:image" content="{catalog.PAGES}/{image}">
<style>
{css}
.facts li{{margin:0 0 10px}}
#variants{{grid-template-columns:repeat(auto-fill,minmax(130px,1fr))}}
.looks{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}
.look{{display:block;border:2px solid var(--line);border-radius:10px;overflow:hidden;cursor:pointer;background:var(--panel);min-height:44px}}
.look input{{position:absolute;opacity:0}}
.look img{{display:block;width:100%;height:auto}}
.look span{{display:block;padding:6px 8px;font-size:13.5px;color:var(--soft);font-family:var(--mono)}}
.look:has(input:checked){{border-color:var(--amber)}}
.look:has(input:checked) span{{color:var(--amber)}}
.look:has(input:focus-visible){{outline:3px solid var(--teal)}}
.quiet{{color:var(--muted);font-size:14.5px}}
pre{{white-space:pre-wrap;word-break:break-word}}
</style>
</head>
<body>
<nav><div class="wrap"><a class="brand" href="index.html">GIS map tutorials</a>
<div class="links"><a href="index.html">Home</a><a href="explore-avalanche.html">Mountain film</a><a href="{catalog.GITHUB}" target="_blank" rel="noopener">GitHub</a></div></div></nav>
"""


def record(key: str) -> dict:
    f = ROOT / "docs" / "data" / f"avalanche_{key}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def explorer_page() -> str:
    from gismaps.avalanche import presets as PR
    from gismaps.avalanche.project import nice_day

    desc = "A 3-D film, a poster, a GIF and a layer page for any mountain and span of days, made in Python from free data."
    cards = ""
    for k in PR.names():
        p = PR.PRESETS[k]
        cards += (f'<a class="pcard" href="item-explore-avalanche-{k}.html"><img loading="lazy" width="640" height="400" '
                  f'src="media/explore/avalanche_{k}_thumb.jpg" alt="{E(p["name"])} in 3-D"><div class="b"><p class="k">Mountain film</p>'
                  f'<h3>{E(p["name"])}, {E(p["country"])}</h3><p>{E(nice_day(p["event_day"]))} · the base-camp avalanche</p></div></a>')
    themes = ["nordic_light", "ink_wash", "paper_atlas", "pastel_morning", "sand_terracotta", "mono_newspaper", "tropical", "risograph",
              "classic_dark", "ocean_deep", "night_satellite", "blueprint", "chalkboard"]
    opts = "".join(f"<option>{t}</option>" for t in themes)
    pick = "".join(f'<label class="look"><input type="radio" name="look" value="{t}"{" checked" if t == "nordic_light" else ""}>'
                   f'<img loading="lazy" width="480" height="270" src="media/explore/avalanche_looks/{t}.jpg" alt="The storm scene in the look {t}">'
                   f'<span>{t}</span></label>' for t in themes)
    bgs = "".join(f'<option value="{b}">{b or "the theme's own (flat)"}</option>' for b in ("", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"))
    pals = "".join(f'<option value="{b}">{b or "this film's blues"}</option>' for b in ("", "sea", "mako", "viridis", "cividis", "ink", "blueprint", "plum", "moss", "sepia", "terracotta", "ember"))
    return head("Mountain film explorer", desc, "media/explore/avalanche_himlung_2026_poster_800.jpg") + f"""<div class="wrap"><div class="crumbs"><a href="index.html">Gallery</a><span>›</span><span>Mountain film explorer</span></div></div>
<main><section><div class="wrap">
<h1 style="font-size:clamp(30px,5vw,54px)">Mountain film explorer</h1>
<p class="sub">A mountain, a storm and the slopes where avalanches start, as a short 3-D film made in Python: the globe, the region with the storm's rain and snow adding up, the mountain with its peaks, the estimated snowfall hour by hour, the 30° to 45° slope band, and a Sentinel-2 before-and-after swipe. Also a poster, a GIF and a page of 3-D pictures with layer buttons. Free data, no key. Choose a place and a day; this page writes the values for the Colab form and the command.</p>
<p class="sub quiet">A slope map shows where an avalanche can start. It never shows where one did. Lines drawn from the elevation model are marked as illustrations on every picture.</p>
<div class="xform">
  <div><label class="t" for="a_preset">1 · A gallery event, or your own</label><select id="a_preset"><option value="himlung_2026">Himlung Himal, Nepal · 27 Sep 2026</option><option value="">My own place</option></select></div>
  <div><label class="t" for="a_theme">Look</label><select id="a_theme">{opts}</select></div>
  <div><label class="t" for="a_place">2 · Mountain (name)</label><input type="text" id="a_place" value="Mont Blanc" autocomplete="off"></div>
  <div><label class="t" for="a_latlon">or lat, lon</label><input type="text" id="a_latlon" placeholder="45.8326, 6.8652" autocomplete="off"></div>
  <div><label class="t" for="a_day">3 · Event day (since May 2021)</label><input type="date" id="a_day" value="2024-12-22" min="2021-05-06"></div>
  <div><label class="t" for="a_before">Days of weather before it</label><input type="number" id="a_before" min="2" max="10" value="5" inputmode="numeric"></div>
  <div><label class="t" for="a_point">4 · Point of interest: lat, lon</label><input type="text" id="a_point" value="45.9237, 6.8694" autocomplete="off"></div>
  <div><label class="t" for="a_label">its label</label><input type="text" id="a_label" value="Chamonix" autocomplete="off"></div>
  <div><label class="t" for="a_ew">5 · Box width, km (2 × radius)</label><input type="number" id="a_ew" min="12" max="80" step="2" value="30" inputmode="numeric"></div>
  <div><label class="t" for="a_orient">Film orientation</label><select id="a_orient"><option>landscape</option><option>portrait</option></select></div>
  <div class="wide"><label class="t">6 · Layers</label><div class="ticks">
    <label><input type="checkbox" id="l_precip" checked> Precipitation over the region</label><label><input type="checkbox" id="l_snow" checked> Snowfall on the mountain</label>
    <label><input type="checkbox" id="l_slope" checked> Slope 30° to 45°</label><label><input type="checkbox" id="l_satellite" checked> Sentinel-2 before / after</label>
    <label><input type="checkbox" id="l_labels" checked> Place labels</label></div></div>
  <div class="wide"><label class="t">7 · Outputs</label><div class="ticks">
    <label><input type="checkbox" id="o_poster" checked> Poster (PNG)</label><label><input type="checkbox" id="o_video" checked> Film (MP4)</label>
    <label><input type="checkbox" id="o_gif" checked> GIF</label><label><input type="checkbox" id="o_page" checked> Layer page</label>
    <label><input type="checkbox" id="o_full"> Full size (slower)</label></div></div>
  <div class="wide"><label class="t">8 · Style: pick a look by its picture (the storm scene of the Himlung film in each look)</label>
    <div class="looks">{pick}</div></div>
  <div><label class="t" for="a_bg">Background</label><select id="a_bg">{bgs}</select></div>
  <div><label class="t" for="a_pal">Colours of rain and snow</label><select id="a_pal">{pals}</select></div>
  <div class="wide"><label class="t" for="a_chart">Chart of the storm scene</label><select id="a_chart"><option value="bars">bars: snow and rain per 3 hours</option><option value="timeline">timeline: the running total</option><option value="area_stack">area_stack: snow and rain as stacked areas</option></select></div>
  <div class="wide"><label class="t" for="a_author">Name in "Map created by ..." (empty = no line)</label><input type="text" id="a_author" value="Shammunul Islam" autocomplete="off"></div>
</div>
<h4 class="s">1 · For Google Colab</h4>
<p class="sub" style="margin:6px 0 0">Colab cannot take values from a link. Open the "Make your own" notebook, set these values in its form (the names are the same) and tap Runtime ▸ Run all. For the gallery event, open "Reproduce the Himlung film": nothing needs to be changed there.</p>
<pre id="colabvals">MODE = "FAST"</pre>
<div class="btns"><button class="btn" type="button" data-copy="colabvals">Copy</button>
<a class="btn primary" href="{COLAB2}" target="_blank" rel="noopener">Make your own · open in Colab</a>
<a class="btn" href="{COLAB}" target="_blank" rel="noopener">Reproduce the Himlung film · open in Colab</a></div>
<p class="sub quiet" style="margin-top:10px">Two notebooks: <a href="tutorials/12_avalanche.html">Reproduce this</a> makes the gallery film exactly, step by step; <a href="tutorials/12_avalanche_custom.html">Make your own</a> has the form for every option (the names on this page are the names in that form).</p>
<h4 class="s">2 · Or on your own machine</h4>
<pre id="clicmd">{E(PIP)}
python -m gismaps.avalanche make --preset himlung_2026 --outputs poster,video,gif,page --size FAST</pre>
<div class="btns"><button class="btn" type="button" data-copy="clicmd">Copy</button></div>
<p class="sub quiet" style="margin-top:14px">Heights: Copernicus DEM GLO-30. Satellite pictures: Sentinel-2 L2A (Copernicus). Weather: NOAA GFS analysis from dynamical.org (hourly, 27-km cells, since May 2021). Names: © OpenStreetMap contributors, ODbL. Borders: Natural Earth, geoBoundaries. The 3-D pictures are drawn by about 200 lines of numpy: no graphics card, no JavaScript in the film.</p>
<h2 style="margin-top:36px">Films already made</h2>
<p class="sub">Each one with its film, poster, layer page, the exact command and the facts with their sources.</p>
<div class="pgrid" id="presets">{cards}</div>
<div class="btns back" style="margin-top:26px"><a class="btn" href="index.html">← Back to the gallery</a></div>
</div></section></main>
<script>
// The chooser: it only writes text (the Colab form values and the command) from the fields above. Nothing is sent anywhere.
(function(){{
  var $ = function(id){{ return document.getElementById(id); }};
  var PIP = {json.dumps(PIP)};
  function py(b){{ return b ? "True" : "False"; }}
  function write(){{
    var preset = $("a_preset").value, theme = $("a_theme").value, bg = $("a_bg").value, pal = $("a_pal").value, chart = $("a_chart").value, full = $("o_full").checked, author = $("a_author").value.trim();
    var outs = ["poster", "video", "gif", "page"].filter(function(k){{ return $("o_" + k).checked; }});
    var layers = ["terrain"].concat(["precip", "snow", "slope", "satellite", "labels"].filter(function(k){{ return $("l_" + k).checked; }}));
    ["a_place", "a_latlon", "a_day", "a_before", "a_point", "a_label", "a_ew"].forEach(function(k){{ $(k).disabled = !!preset; }});
    var c = ['MODE = "' + (full ? "FULL" : "FAST") + '"'], cmd = "python -m gismaps.avalanche make";
    if (preset){{ cmd += " --preset " + preset + (theme !== "nordic_light" ? " --theme " + theme : ""); c.push("# the gallery event: open the notebook Reproduce the Himlung film; nothing to set"); }}
    else {{
      var ll = $("a_latlon").value.trim(), pt = $("a_point").value.trim(), ew = parseFloat($("a_ew").value) || 30;
      c.push('PLACE = "' + $("a_place").value.trim() + '"', 'LAT_LON = "' + ll + '"', 'POINT_LAT_LON = "' + pt + '"', 'POINT_LABEL = "' + $("a_label").value.trim() + '"',
             "RADIUS_KM = " + Math.round(ew / 2), 'EVENT_DAY = "' + $("a_day").value + '"', "DAYS_BEFORE = " + $("a_before").value,
             "LAYER_PRECIPITATION = " + py($("l_precip").checked), "LAYER_SNOWFALL = " + py($("l_snow").checked), "LAYER_SLOPE = " + py($("l_slope").checked),
             "LAYER_SATELLITE = " + py($("l_satellite").checked), "LAYER_LABELS = " + py($("l_labels").checked), 'THEME = "' + theme + '"',
             'ORIENTATION = "' + $("a_orient").value + '"', 'AUTHOR = "' + author + '"', "MAKE_POSTER = " + py($("o_poster").checked),
             "MAKE_VIDEO = " + py($("o_video").checked), "MAKE_GIF = " + py($("o_gif").checked), "MAKE_PAGE = " + py($("o_page").checked));
      cmd += ' --place "' + $("a_place").value.trim() + '"';
      if (ll){{ var p = ll.split(","); if (p.length > 1) cmd += " --lat " + p[0].trim() + " --lon " + p[1].trim(); }}
      cmd += " --date " + $("a_day").value + " --days-before " + $("a_before").value;
      if (pt) cmd += " --point " + pt.replace(/ +/g, "") + ' --point-label "' + $("a_label").value.trim() + '"';
      cmd += " --box-km " + ew + "," + Math.round(ew * 0.8) + " --theme " + theme;
    }}
    if (bg) cmd += " --background " + bg;
    if (pal) cmd += " --palette " + pal;
    if (chart !== "bars") cmd += " --chart " + chart;
    if (!preset) c.push('BACKGROUND = "' + bg + '"', 'PALETTE = "' + pal + '"', 'CHART = "' + chart + '"');
    else if (theme !== "nordic_light" || bg || pal || chart !== "bars") c.push("# another look of the gallery film: use the notebook Make your own with", 'THEME = "' + theme + '"', 'BACKGROUND = "' + bg + '"', 'PALETTE = "' + pal + '"', 'CHART = "' + chart + '"');
    if (layers.length < 6) cmd += " --layers " + layers.join(",");
    if ($("a_orient").value !== "landscape") cmd += " --orientation " + $("a_orient").value;
    cmd += " --outputs " + (outs.join(",") || "poster") + " --size " + (full ? "FULL" : "FAST");
    cmd += !author ? " --no-author" : (author !== "Shammunul Islam" ? ' --author "' + author + '"' : "");
    $("colabvals").textContent = c.join("\\n");
    $("clicmd").textContent = PIP + "\\n" + cmd;
  }}
  document.querySelectorAll("input[name=look]").forEach(function(r){{ r.addEventListener("change", function(){{ $("a_theme").value = r.value; write(); }}); }});
  $("a_theme").addEventListener("change", function(){{ var r = document.querySelector('input[name=look][value="' + $("a_theme").value + '"]'); if (r) r.checked = true; }});
  document.querySelectorAll(".xform input, .xform select").forEach(function(el){{ el.addEventListener("input", write); el.addEventListener("change", write); }});
  document.querySelectorAll("[data-copy]").forEach(function(b){{ b.addEventListener("click", function(){{
    var el = $(b.getAttribute("data-copy")), t = el.textContent;
    (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function(){{ b.textContent = "Copied"; }},
      function(){{ var r = document.createRange(); r.selectNodeContents(el); var s = getSelection(); s.removeAllRanges(); s.addRange(r); b.textContent = "Selected: copy it"; }});
    setTimeout(function(){{ b.textContent = "Copy"; }}, 2500); }}); }});
  write();
}})();
</script>
</body>
</html>
"""


def item_page(key: str) -> str:
    from gismaps.avalanche import presets as PR
    from gismaps.avalanche import sources as S
    from gismaps.avalanche.project import nice_day

    p = PR.PRESETS[key]
    f = p["facts"]
    rec = record(key)
    num = rec.get("numbers", {})
    stem = f"avalanche_{key}"
    title = f"{p['name']}, {p['country']} · {nice_day(p['event_day'])}"
    desc = f"A 45-second 3-D film of {p['name']} and the storm before the base-camp avalanche of {nice_day(p['event_day'])}, made in Python from open data."
    cmd = rec.get("command", f"python -m gismaps.avalanche make --preset {key} --outputs poster,video,gif,page --size FULL")
    code = (f'from gismaps.avalanche import make_avalanche\n\nmade = make_avalanche(preset="{key}",\n'
            f'                      outputs=("poster", "video", "gif", "page"),\n                      mode="FULL",            # "FAST" = the same film at 960 x 540\n'
            f'                      author="Shammunul Islam",  # None leaves the creator line out\n                      workers=4)\nprint(made["command"])\nprint(made["numbers"])')
    facts = "".join(f"<li>{E(ln)}</li>" for ln in f["lines"])
    have = [th for th in VARIANTS if (MEDIA / f"{stem}_{th}_poster_800.jpg").exists()]
    films = [th for th in have if (MEDIA / f"{stem}_{th}.mp4").exists()]
    looks_row = ""
    if have:
        looks_row = ('<h4 style="margin-top:22px">The same map in other looks</h4><p class="quiet">Pick a picture: the film, the poster and the '
                     'commands below change to that look. The other looks are shown as a shorter cut (the mountain, the storm, the slopes).</p>'
                     '<div class="looks" id="variants">' + "".join(
                         f'<label class="look"><input type="radio" name="variant" value="{th}"{" checked" if th == "nordic_light" else ""}>'
                         f'<img loading="lazy" width="640" height="400" src="media/explore/{stem}{"" if th == "nordic_light" else "_" + th}_thumb.jpg" '
                         f'alt="{E(p["name"])} in the look {th}"><span>{th}{" (default)" if th == "nordic_light" else ("" if th in films else " · poster")}</span></label>'
                         for th in ["nordic_light"] + have) + "</div>")
    links = "".join(f'<li><a href="{E(u)}" target="_blank" rel="noopener">{E(t)}</a></li>' for t, u in f["source_links"])
    rows = [("Summit", f"{num.get('summit_m', 7126):,} m"), ("Camp position (OpenStreetMap) in the elevation model", f"{num.get('point_m', 0):,} m"),
            ("Share of the 30 km × 24 km box between 30° and 45°", f"{num.get('steep_band_share', 0) * 100:.0f}%"),
            (f"Model precipitation at the camp, {nice_day(num.get('weather_days', ['2026-09-22'])[0], False)} to {nice_day(num.get('weather_days', ['', '2026-09-28'])[1])}", f"{num.get('precip_mm', 0):,.0f} mm of water"),
            ("of which snow by the 1 °C rule (an estimate)", f"{num.get('snow_mm', 0):,.0f} mm of water"),
            ("Sentinel-2 before", f"{num.get('s2_before', '')} · snow on {num.get('snow_before', 0) * 100:.0f}% of the clear ground"),
            ("Sentinel-2 after", f"{num.get('s2_after', '')} · snow on {num.get('snow_after', 0) * 100:.0f}% of the clear ground"),
            ("Illustrative line", f"{num.get('line_drop_m', 0):,} m of fall over {num.get('line_length_m', 0):,} m, from a {num.get('line_start_slope', 0):.0f}° slope")]
    table = "".join(f"<tr><td>{E(a)}</td><td>{E(b)}</td></tr>" for a, b in rows)
    return head(title, desc, f"media/explore/{stem}_poster_800.jpg") + f"""<div class="wrap"><div class="crumbs"><a href="index.html">Gallery</a><span>›</span><a href="explore-avalanche.html">Mountain film explorer</a><span>›</span><span>{E(p['name'])}</span></div></div>
<main><section><div class="wrap">
<p class="kicker">Mountain film · {E(p['country'])}</p>
<h1 style="font-size:clamp(28px,4.6vw,50px)">{E(f['headline'])}</h1>
<p class="sub">The place and the storm, mapped from open data. Fifteen expedition workers died and one was still missing in the latest reports found. The film shows the terrain, the weather and the snow cover; it does not show people, and it does not claim to know where the avalanche released.</p>
<div class="card"><div class="media">
<figure><figcaption id="v_cap">The film · 45 seconds · 1920 × 1080</figcaption>
<video id="v_video" controls muted playsinline preload="metadata" poster="media/explore/{stem}_thumb.jpg" src="media/explore/{stem}_720.mp4"></video></figure>
<figure id="v_still" style="display:none"><figcaption>This look as a poster (no film was made of it; the command below makes one)</figcaption><img id="v_stillimg" class="poster" loading="lazy" src="media/explore/{stem}_thumb.jpg" alt="{E(p['name'])} in another look"></figure>
<div class="under"><a id="v_mp4" href="media/explore/{stem}.mp4">Full-size film (MP4)</a><a id="v_gif" href="media/explore/{stem}.gif">GIF</a><a id="v_png" href="media/explore/{stem}_poster.png">Poster (PNG)</a><a href="explore/{stem}/index.html">Layer page: look around in 3-D</a></div>
{looks_row}
<figure style="margin-top:18px"><figcaption>The poster</figcaption><a id="v_plink" href="media/explore/{stem}_poster.jpg"><img id="v_poster" class="poster" loading="lazy" width="800" height="1131" src="media/explore/{stem}_poster_800.jpg" alt="Poster: {E(p['name'])} in 3-D with the 30 to 45 degree slopes, the storm chart and two Sentinel-2 pictures"></a></figure>
</div><div>
<h4>The facts, as reported</h4>
<ul class="facts">{facts}</ul>
<p class="what"><em>{E(f['remembrance'])}</em></p>
<p class="quiet">{E(f['position_note'])} The date: most reports say Sunday 27 September; one Kathmandu Post report says 26 September. No report gives an hour or says where the avalanche released.</p>
<h4>Sources of the facts</h4>
<ul class="data">{links}</ul>
<h4>The numbers on the film (from the data, not from the news)</h4>
<div class="tablewrap"><table>{table}</table></div>
<p class="quiet">The weather model's cells are about 27 km wide; the snow is an estimate, not a measurement. The line is an illustration from the elevation model, not an observation.</p>
<h4>Make it again: install, then one command</h4>
<pre id="v_cli">{E(PIP)}
{E(cmd)}</pre>
<p class="tools">The parameters, data versions and numbers of this render are recorded in <a href="data/{stem}.json">{stem}.json</a>. On free Google Colab the notebook makes the same film at 960 × 540 in about 15 minutes; set MODE = "FULL" for this size.</p>
<div class="btns"><a class="btn primary" href="{COLAB}" target="_blank" rel="noopener">Reproduce this · open in Colab</a><a class="btn" href="{COLAB2}" target="_blank" rel="noopener">Make your own · open in Colab</a><a class="btn" href="explore-avalanche.html">Choose another mountain</a></div>
<h4>The code: one call</h4>
<pre><code id="v_code">{E(code)}</code></pre>
<p class="tools">Reproduce this, step by step with every picture on the way: <a href="tutorials/12_avalanche.html">web page</a> · <a href="{catalog.BLOB}/tutorials/{STEM}.ipynb">notebook</a> · <a href="{catalog.BLOB}/tutorials/{STEM}.py">script</a>. Make your own (another peak, another date): <a href="tutorials/12_avalanche_custom.html">web page</a> · <a href="{catalog.BLOB}/tutorials/{STEM2}.ipynb">notebook</a> · <a href="{catalog.BLOB}/tutorials/{STEM2}.py">script</a>. The package: <a href="{catalog.TREE}/gismaps/avalanche">gismaps/avalanche</a>.</p>
<h4>Data and credits</h4>
<ul class="data">
<li>Heights: {E(S.DEM_CREDIT)}.</li>
<li>Satellite pictures: Sentinel-2 L2A; contains modified Copernicus Sentinel data 2026 (Earth Search catalogue, Element 84).</li>
<li>Weather: NOAA GFS analysis, processed by dynamical.org (CC BY 4.0).</li>
<li>Regional and globe relief: ETOPO 2022, NOAA NCEI (public domain).</li>
<li>Names and the camp position: © OpenStreetMap contributors, ODbL.</li>
<li>Borders: Natural Earth (public domain); district: geoBoundaries (NPL ADM2, Public Domain).</li>
</ul>
<p class="author">Map created by Shammunul Islam · code: MIT licence</p>
</div></div>
<div class="btns back" style="margin-top:26px"><a class="btn" href="explore-avalanche.html">← The mountain film explorer</a><a class="btn" href="index.html">Gallery</a></div>
</div></section></main>
<script>
// The look gallery: a click swaps the film, the poster and the look arguments of the commands. Nothing is sent anywhere.
(function(){{
  var $ = function(id){{ return document.getElementById(id); }}, S = "media/explore/{stem}", PIP = {json.dumps(PIP)};
  var CMD = {json.dumps(cmd)}, CODE = {json.dumps(code)}, FILMS = {json.dumps(films)};
  document.querySelectorAll("input[name=variant]").forEach(function(r){{ r.addEventListener("change", function(){{
    var th = r.value, d = th === "nordic_light", s = d ? S : S + "_" + th, film = d || FILMS.indexOf(th) >= 0;
    var fig = $("v_video").parentNode; fig.style.display = film ? "" : "none"; $("v_still").style.display = film ? "none" : "";
    if (film) {{ $("v_video").poster = s + "_thumb.jpg"; $("v_video").src = d ? S + "_720.mp4" : s + ".mp4"; }}
    else {{ try {{ $("v_video").pause(); }} catch (e) {{}} $("v_stillimg").src = s + "_thumb.jpg"; }}
    $("v_mp4").style.display = film ? "" : "none"; $("v_gif").style.display = film ? "" : "none";
    $("v_mp4").href = s + ".mp4"; $("v_gif").href = s + ".gif"; $("v_png").href = s + "_poster.png";
    $("v_plink").href = s + "_poster.jpg"; $("v_poster").src = s + "_poster_800.jpg";
    $("v_cap").textContent = d ? "The film · 45 seconds · 1920 × 1080" : "The film in the look " + th + " · a shorter cut · 1920 × 1080";
    $("v_cli").textContent = PIP + "\\n" + (d ? CMD : CMD.replace("--preset {key}", "--preset {key} --theme " + th));
    $("v_code").textContent = d ? CODE : CODE.replace('preset="{key}",', 'preset="{key}", theme="' + th + '",');
  }}); }});
}})();
</script>
</body>
</html>
"""


def tiles() -> dict:
    from gismaps.avalanche import presets as PR
    from gismaps.avalanche.project import nice_day

    explorer = {"kind": "explorer", "key": "avalanche", "title": "Mountain film explorer",
                "subtitle": "A mountain, a storm and the slopes where avalanches start: a 45-second 3-D film, poster, GIF and layer page, made in Python.",
                "thumbnail": "media/explore/avalanche_himlung_2026_thumb.jpg", "link": "explore-avalanche.html", "colab": COLAB2, "colab_reproduce": COLAB,
                "cli": "python -m gismaps.avalanche make --place <name> --date <YYYY-MM-DD> --point <lat,lon> --outputs poster,video,gif,page",
                "chooser": {"preset": PR.names(), "place": "a mountain by name, or lat / lon", "date": "the event day, since May 2021", "days_before": "2 to 10",
                            "point": "lat, lon and a label", "radius_km": "6 to 40", "s2_dates": "auto, or a day before and a day after",
                            "layers": ["terrain", "precip", "snow", "slope", "satellite", "labels"], "vertical": "0.5 to 3", "orientation": ["landscape", "portrait"],
                            "theme": ["nordic_light", "ink_wash", "paper_atlas", "pastel_morning", "sand_terracotta", "mono_newspaper", "classic_dark"],
                            "outputs": ["poster", "video", "gif", "page"], "size": ["FAST", "FULL"],
                            "presets": [f"item-explore-avalanche-{k}.html" for k in PR.names()]}}
    items = [{"href": f"item-explore-avalanche-{k}.html", "img": f"media/explore/avalanche_{k}_thumb.jpg", "title": f"{p['name']}, {p['country']}",
              "sub": f"{nice_day(p['event_day'])} · the storm and the slopes around base camp", "kicker": "Mountain film", "id": f"item-explore-avalanche-{k}"}
             for k, p in PR.PRESETS.items()]
    return {"note": "Tile of the mountain film explorer and its presets for the portfolio grid; thumbnail and link are relative to docs/.",
            "tiles": [explorer], "items": items}


README_BLOCK = f"""<!-- avalanche explorer: start -->
## Mountain film explorer: a mountain, a storm and the slopes where avalanches start

A 45-second 3-D film, a poster, a GIF and a page of 3-D pictures with layer buttons for **any mountain and span of
days** (since May 2021), made in Python from free data without a key: Copernicus DEM GLO-30, Sentinel-2, the NOAA GFS
analysis (dynamical.org) and OpenStreetMap. The 3-D terrain is drawn by a small numpy renderer
(`gismaps/avalanche/render3d.py`): no graphics card, no JavaScript in the film.

```
{PIP}
python -m gismaps.avalanche list
python -m gismaps.avalanche make --preset himlung_2026 --outputs poster,video,gif,page --size FULL --workers 4
python -m gismaps.avalanche make --place "Mont Blanc" --date 2024-12-22 --point 45.9237,6.8694 --point-label Chamonix --outputs poster,video
```

* Preset `himlung_2026`: the avalanche that buried the base camp of Himlung Himal, Nepal, on 27 September 2026. The
  facts on the closing card are quoted from news reports and listed with their sources on
  [the film's page]({catalog.PAGES}/item-explore-avalanche-himlung_2026.html).
* Reproduce this: [`tutorials/explorers/12_avalanche.ipynb`](tutorials/explorers/12_avalanche.ipynb) ·
  [Open in Colab]({COLAB}). Make your own (a form for every option, three worked examples):
  [`12_avalanche_custom.ipynb`](tutorials/explorers/12_avalanche_custom.ipynb) · [Open in Colab]({COLAB2}) ·
  chooser: [explore-avalanche]({catalog.PAGES}/explore-avalanche.html).
* A slope map shows where an avalanche can start, never where one did. The snowfall is an estimate from a weather model
  with 27-km cells. Lines drawn from the elevation model are marked as illustrations on every picture.
* Credits: Copernicus DEM GLO-30 (produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and
  Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved) · contains modified
  Copernicus Sentinel data · NOAA GFS via dynamical.org (CC BY 4.0) · ETOPO 2022 (NOAA NCEI) · © OpenStreetMap
  contributors, ODbL · Natural Earth · geoBoundaries (per layer). Map created by Shammunul Islam.
<!-- avalanche explorer: end -->
"""


def site() -> None:
    from gismaps.avalanche import presets as PR

    docs = ROOT / "docs"
    (docs / "explore-avalanche.html").write_text(explorer_page(), encoding="utf-8")
    for k in PR.names():
        (docs / f"item-explore-avalanche-{k}.html").write_text(item_page(k), encoding="utf-8")
    t = tiles()
    (docs / "tiles").mkdir(exist_ok=True)
    (docs / "tiles" / "avalanche.json").write_text(json.dumps(t, indent=1), encoding="utf-8")
    st = ROOT / "SITE_TILES.json"
    doc = json.loads(st.read_text(encoding="utf-8")) if st.exists() else {"note": "Tiles for the portfolio grid; thumbnail and link are relative to docs/.", "tiles": []}
    doc["tiles"] = [x for x in doc["tiles"] if x.get("key") != "avalanche"] + t["tiles"]
    st.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    a, b = "<!-- avalanche explorer: start -->", "<!-- avalanche explorer: end -->"
    if a in text:
        text = text[: text.index(a)] + README_BLOCK.strip("\n") + text[text.index(b) + len(b):]
    else:
        text = text.rstrip("\n") + "\n\n" + README_BLOCK
    readme.write_text(text, encoding="utf-8")
    print("site written: explore-avalanche.html, item pages, tiles/avalanche.json, SITE_TILES.json, README block")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "site"
    if what == "notebooks":
        notebooks(execute="--no-exec" not in sys.argv)
    elif what == "tidy":
        for stem in (STEM, STEM2):
            tidy(ROOT / "tutorials" / f"{stem}.ipynb")
    elif what == "looks":
        looks()
    elif what == "pages":
        pages()
    elif what == "variants":
        variants(Path(sys.argv[2]), Path(sys.argv[3]))
    elif what == "media":
        media(Path(sys.argv[2]))
    else:
        site()
