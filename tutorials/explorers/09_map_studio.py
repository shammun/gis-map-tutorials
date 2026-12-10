# %% [markdown]
# # Map Studio: choose the data, the place, the years and the look, and get the map and its code
#
# **The idea.** Every map of the studio is made by one call:
#
# ```python
# from gismaps import studio
# made = studio.studio(explorer="cyclones", area="bay_of_bengal", years="1980-2025",
#                      theme="paper_atlas", chart="ridgeline", icon="auto", outputs=("poster", "gif"))
# ```
#
# You choose in the form below. The notebook then **prints the exact code for your choices**, runs it, and shows the
# poster, the GIF and the video. Change one choice, run again, and you see which line of the code changed and what
# that does to the map. The last sections walk through the code block by block and put three looks of the same data
# side by side.
#
# **What you choose.**
#
# | Choice | What it is |
# |---|---|
# | `explorer` | the kind of map: animals, cyclones, storm, population, economy, vortex, quakes, air, river, pressure, sea_ice |
# | `dataset`, `area`, `years` | which data, where and when. Each explorer has its own words for these (step 1 lists them) |
# | `theme` | the look: ground, colours, fonts, frame (thirteen themes) |
# | `background`, `palette` | replace the theme's kind of ground or its data colours |
# | `chart` | the chart beside the map; only the kinds this explorer's data can fill |
# | `icon` | the icon on what moves, and in the key |
# | `outputs`, `orientation` | poster (PNG), GIF, video (MP4); landscape 16:9 or portrait 9:16 |
#
# **Data (open, no key, no account).** Small files that ship with the repository, and two small public tables that
# are fetched when asked for: tropical-cyclone tracks (IBTrACS v04r01, NOAA NCEI); tagged animals (Movebank Data
# Repository, CC0 1.0); people per cell (GHS-POP R2023A, European Commission JRC, CC BY 4.0); World Bank indicators
# (World Development Indicators, CC BY 4.0); ERA5 fields (Copernicus Climate Change Service / ECMWF); earthquakes
# (USGS ComCat, public domain); air trajectories computed from ERA5 winds; Sentinel-2 water masks (Copernicus);
# Arctic sea ice (Sea Ice Index, NSIDC / NOAA). Land, coast and borders: Natural Earth (public domain). The credit
# lines are written on every picture; keep them.
#
# **Read this before you read a map.**
# * A look does not change the data. The same numbers are drawn; only ground, colours, type, chart and icon differ.
# * Cyclone winds are the highest wind listed for each position; agencies average over different times, so they are
#   not exactly comparable between seas.
# * Population cells are estimates (census counts spread over built-up land); 2025 and 2030 are projections.
# * Air paths are computed from analysed winds, not observed; many paths together show the main routes.
#
# Steps: Settings → 1 what can be chosen → 2 the code for your choices → 3 run it → 4 the code, block by block →
# 5 one data set, three looks → 6 other data, other places, other years → check → download.

# %% [markdown]
# ## Settings
# Fill in the form (on Google Colab it is a form with lists and tick boxes; anywhere else, edit the values).
#
# * `EXPLORER`: the kind of map.
# * `DATASET`, `AREA`, `YEARS`: leave empty for the explorer's own default. What each explorer accepts is printed in
#   step 1; a value it does not have stops the notebook there with a plain message. Examples: cyclones take
#   `AREA = "arabian_sea"` and `YEARS = "2000-2025"`; storm takes `DATASET = "Mocha"` and `YEARS = "2023"`; economy
#   takes `DATASET = "internet"` and `AREA = "south_asia"`; population takes `AREA = "NGA"`.
# * `THEME`, `BACKGROUND`, `PALETTE`: the look, and two parts of it you may replace (`theme` = keep the theme's own).
# * `CHART`: `auto` = the explorer's usual chart. `ICON`: `auto` = the explorer's own icon.
# * `AUTHOR`: the name in the line "Map created by ..." on every picture. Put your own name when you make your own
#   map; leave it empty for no such line. The data credits under it always stay.
# * FAST (the default) draws a 1920 × 1080 poster and a small film (960 × 540, 15 frames a second). `FULL_SIZE`
#   draws a 3840 × 2160 poster and a 1920 × 1080 film at 30 frames a second (several minutes).

# %%
import os
import sys

EXPLORER = "cyclones"  #@param ["animals", "cyclones", "storm", "population", "economy", "vortex", "quakes", "air", "river", "pressure", "sea_ice"]
DATASET = ""  #@param {type:"string"}
AREA = ""  #@param {type:"string"}
YEARS = ""  #@param {type:"string"}
THEME = "paper_atlas"  #@param ["classic_dark", "paper_atlas", "ocean_deep", "blueprint", "risograph", "pastel_morning", "nordic_light", "sand_terracotta", "night_satellite", "mono_newspaper", "tropical", "ink_wash", "chalkboard"]
BACKGROUND = "theme"  #@param ["theme", "flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"]
PALETTE = "theme"  #@param ["theme", "ember", "sea", "moss", "ink", "sepia", "plum", "blueprint", "terracotta", "viridis", "cividis", "mako"]
CHART = "auto"  #@param ["auto", "none", "ridgeline", "year_clock", "horizon", "stream", "bump", "waffle", "beeswarm", "sparklines", "rose", "slope", "calendar", "dumbbell", "gauge", "area_stack", "timeline"]
ICON = "auto"  #@param ["auto", "none", "whale", "dolphin", "turtle", "bird", "stork", "butterfly", "elephant", "caribou", "shark", "fish", "cyclone_nh", "cyclone_sh", "raindrop", "snowflake", "sun", "wind", "wave", "ship", "plane", "building", "river", "mountain", "thermometer", "person", "coin", "factory", "tree", "earthquake"]
ORIENTATION = "landscape"  #@param ["landscape", "portrait"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = False  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb                           # helpers: show(), video(), STOP checks, PASS / FAIL
from gismaps import studio
from gismaps.look import charts, icons, show, themes

for _k in ("EXPLORER", "DATASET", "AREA", "YEARS", "THEME", "BACKGROUND", "PALETTE", "CHART", "ICON", "ORIENTATION", "AUTHOR"):
    if os.environ.get("GIS_" + _k) is not None:                           # (tests set the form from outside)
        globals()[_k] = os.environ["GIS_" + _k]
if "--full" in sys.argv or os.environ.get("GIS_MODE") == "FULL":
    FULL_SIZE = True
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(EXPLORER in studio.explorers(), f"EXPLORER = {EXPLORER!r} must be one of {studio.explorers()}")
nb.stop_unless(THEME in themes.names(), f"THEME = {THEME!r} must be one of {themes.names()}")
nb.stop_unless(CHART in ("auto", "none", *charts.names()), f"CHART = {CHART!r} must be auto, none or one of {charts.names()}")
nb.stop_unless(ICON in ("auto", "none", *icons.names()), f"ICON = {ICON!r} must be auto, none or one of {icons.names()}")

# the form as one dict of choices: an empty box means "not chosen", so the explorer's own default is used
choices = dict(explorer=EXPLORER, theme=THEME, chart=CHART, icon=ICON, outputs=OUTPUTS)
for word, value in (("dataset", DATASET), ("area", AREA), ("years", YEARS)):
    if str(value).strip():
        choices[word] = str(value).strip()
if BACKGROUND != "theme":
    choices["background"] = BACKGROUND
if PALETTE != "theme":
    choices["palette"] = PALETTE
if ORIENTATION != "landscape":
    choices["orientation"] = ORIENTATION
if AUTHOR.strip() != studio.AUTHOR:
    choices["author"] = AUTHOR.strip()
try:
    checked = studio.validate(**choices)         # nothing is loaded or drawn yet: only the choices are checked
except ValueError as err:
    nb.stop_unless(False, str(err))
OUT = nb.out_dir(OUT_DIR)
print("explorer:", EXPLORER, "| its choices:", checked["params"] or "its defaults", "| theme:", checked["theme"], "| chart:",
      checked["chart"], "| icon:", checked["icon"], "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · What can be chosen
# `studio.options()` lists the explorers; `studio.options(explorer)` lists everything one of them accepts. The cell
# prints, for your explorer: its own choices with their defaults and allowed values, which of the general words
# (`dataset`, `area`, `years`) stand for which of them, and the charts and icons that fit its data. A chart that is
# not in the list cannot be filled by this data (a wind rose needs directions, a bump chart needs ranks over time).

# %%
for name, says in studio.options()["explorers"].items():
    print(f"{'>' if name == EXPLORER else ' '} {name:<11} {says}")
can = studio.options(EXPLORER)
print(f"\nThe choices of {EXPLORER!r}:")
for name, spec in can["choices"].items():
    word = next((w for w, own in can["alias"].items() if own == name), None)
    allowed = f"  one of: {', '.join(str(c) for c in spec['choices'])}" if spec.get("choices") else ""
    print(f"  {name:<10} default {spec['default']!r:<18} {spec['help']}{allowed}" + (f"   [the general word: {word}]" if word else ""))
print("charts that fit:", ", ".join(can["charts"]), f"(usual: {can['default_chart']})")
print("icons that fit: ", ", ".join(can["icons"]), f"(its own: {can['default_icon']})")
print("themes:", ", ".join(can["themes"]))

# %% [markdown]
# ## 2 · The code for your choices
# `studio.code(**choices)` returns the Python call and the one-line command that make the map of your choices. This
# is what you copy into your own script or terminal. Every choice is one line, so when you change a choice in the
# form and run again, exactly one line changes.
#
# To show that, the cell first prints the code of the explorer with **no look chosen** (the default dark theme and
# the explorer's usual chart), then the code of **your** choices with the lines that differ marked (a yellow ground
# in a notebook, a `>` in a terminal).

# %%
plain = studio.code(explorer=EXPLORER, outputs=OUTPUTS, **checked["params"])      # (same data choices, no look chosen)
yours = studio.code(fast=not FULL_SIZE, **choices)
show.code(plain["python"], title="The explorer with its default look")
show.code(yours["python"], before=plain["python"], title="Your choices (changed lines are marked)")
print("\nThe same from a terminal:\n" + yours["cli"])

# %% [markdown]
# ## 3 · Run it
# The cell runs the call printed above and shows what it made. `made` is a dict: the paths of the poster, the GIF
# and the video (`None` for what you did not ask for), a small JSON record of the choices next to the files (so any
# picture can be made again), the numbers and credits written on the frame (`made["facts"]`) and the code
# (`made["code"]`).

# %%
made = studio.studio(fast=not FULL_SIZE, out_dir=OUT, **choices)
print(made["facts"]["title"])
print(made["facts"]["subtitle"])
for line in made["facts"]["credits"]:
    print("credit:", line)
if made["poster"]:
    nb.show(made["poster"], width=540 if ORIENTATION == "portrait" else 1100)

# %%
if made["gif"]:
    show.gif(made["gif"], width=405 if ORIENTATION == "portrait" else 720)
if made["video"]:
    nb.video(made["video"], width=405 if ORIENTATION == "portrait" else 720)

# %% [markdown]
# ## 4 · The code, block by block
# `studio.studio` is short. These are its four blocks, run here one at a time so you can see what each gives.
#
# **Block 1: check the choices.** `studio.validate` turns the general words into the explorer's own (for cyclones,
# `area` stays `area`; for economy, `dataset` becomes `indicator` and `area` becomes `region`), fills in `auto`, and
# refuses what does not fit. Nothing is loaded yet, so a mistake costs no time.
#
# **Block 2: build the scene.** A scene knows its data, its map and what moves. Building it reads the small data
# file and works out the numbers of the title and the chart.
#
# **Block 3: draw a frame.** `scene.frame(t)` draws the picture at film position `t` (0 = start, 1 = end): first the
# still parts (ground, base map, title, key, credits), then the moving parts (tracks up to `t`, the date, the chart).
# The poster is `scene.frame(1.0)`. The film is the same call for every `t` between 0 and 1.
#
# **Block 4: write the files.** `render.make` writes the poster, the film, the GIF and the JSON record.
#
# The strip under the cell is your map at `t` = 0.25, 0.5 and 1: the tracks draw from their start to their end, and
# the chart grows on the same clock.

# %%
import numpy as np

from gismaps.look import render, scenes

v = studio.validate(**choices)                                            # block 1: the checked choices
print("block 1, the checked choices:", {k: q for k, q in v.items() if k != "native"})

scene = scenes.scene(v["explorer"], theme=v["theme"], background=v["background"], palette=v["palette"], chart=v["chart"],
                     icon=v["icon"], orientation=v["orientation"], author=v["author"], log=lambda *a: None, **v["params"])   # block 2
print("block 2, the scene:", type(scene).__name__, "|", scene.title, "| film:", scene.seconds, "seconds of motion")

small = []
for t in (0.25, 0.5, 1.0):                                                # block 3: three frames of the film
    frame = scene.frame(t, scale=0.5)                                     # (scale 0.5 = 960 x 540: quick to draw)
    small.append(frame.image())
    frame.close()
gap = np.full((small[0].shape[0], 10, 3), 255, np.uint8)
nb.picture(np.concatenate([small[0], gap, small[1], gap, small[2]], axis=1), width=1100)

again = render.poster(scene, OUT / "studio_block4_poster.png", scale=0.5)  # block 4, the poster alone, small
print("block 4, a poster written by render.poster:", again.name, nb.image_size(again))

# %% [markdown]
# ## 5 · One data set, three looks
# The same explorer and the same data as above, in three looks. Under the pictures the code of each is printed,
# with the lines that differ from the first one marked: only the look lines change, the data lines stay.
#
# The three looks are your choice and two other themes with a different chart (the explorer's first two other
# charts), so the row always shows something new whatever you chose.

# %%
other_themes = [t for t in ("blueprint", "night_satellite", "risograph", "ink_wash") if t != checked["theme"]][:2]
other_charts = [c for c in can["charts"] if c not in (checked["chart"], "none")] or [checked["chart"]]
looks = [dict(theme=checked["theme"], chart=checked["chart"]),
         dict(theme=other_themes[0], chart=other_charts[0]),
         dict(theme=other_themes[1], chart=other_charts[-1])]
data_choices = {k: q for k, q in choices.items() if k in ("dataset", "area", "years")}
three = show.looks_strip(EXPLORER, looks, width=1100, scale=0.5, **data_choices)
codes = [studio.code(explorer=EXPLORER, outputs=("poster",), **data_choices, **look)["python"] for look in looks]
show.code(codes[0], title=f"Look 1: {looks[0]['theme']} + {looks[0]['chart']}")
show.code(codes[1], before=codes[0], title=f"Look 2: {looks[1]['theme']} + {looks[1]['chart']}")
show.code(codes[2], before=codes[0], title=f"Look 3: {looks[2]['theme']} + {looks[2]['chart']}")

# %% [markdown]
# **Looks already made for a map of this kind.** The gallery's ready-made designs each come in several looks (the
# row of pictures on a design's web page). The cell lists the designs that use your explorer with their looks, and
# draws the looks of the first one side by side. `variants.make(design, look="paper_atlas")` makes any of them; the
# look words it stands for are printed, so you can also put them into your own `studio.studio(...)` call.

# %%
from gismaps.look import variants

same_kind = [d for d in variants.names() if variants.choices(d)["explorer"] == EXPLORER]
for d in same_kind:
    print(d, "->", ", ".join(f"{q['key']} ({q['chart']})" for q in variants.looks(d)))
if same_kind:
    d = same_kind[0]
    d_map = {k: q for k, q in variants.choices(d).items() if k not in ("explorer", "theme", "background", "palette", "chart", "icon")}
    made_looks = show.looks_strip(EXPLORER, [variants.look(d, q["key"]) for q in variants.looks(d)], width=1100, scale=0.25, **d_map)
    print(f'variants.make("{d}", look="{variants.looks(d)[1]["key"]}")  is the same as the look words', variants.look(d, variants.looks(d)[1]["key"]))
else:
    made_looks = []
    print("No ready-made design uses this explorer; any theme works all the same.")

# %% [markdown]
# ## Up to three styles at once
# Pick **up to three looks** from the list the cell prints (`LOOKS`), or `"default"` for the map's own look. The cell
# draws the map of your form (place, dates, fields, ...) once in each of them: a poster each, and a film each when
# `MAKE_VIDEO_STYLES` is ticked. Every other choice of the form stays as it is, so any combination works: another
# place, other fields or days, and three looks. The pictures of the looks are in the Style section above.

# %%
from gismaps.look import themes as look_themes   # STYLES_DONE_MARK

LOOKS = ["default"] + list(look_themes.names())
print("LOOKS:", ", ".join(LOOKS), "  (default = the theme chosen in the form)")
styles = ["paper_atlas", "ocean_deep", "risograph"]   # pick up to 3 from LOOKS (printed above), or "default"
MAKE_VIDEO_STYLES = False  #@param {type:"boolean"}

unknown = [s for s in styles if s not in LOOKS]
nb.stop_unless(1 <= len(styles) <= 3 and not unknown, f"choose 1 to 3 names from LOOKS; not known: {unknown}")
styled = {}
for s in styles:
    kw = dict(choices, theme=choices["theme"] if s == "default" else s, outputs=("poster", "video") if MAKE_VIDEO_STYLES else ("poster",))
    styled[s] = studio.studio(fast=not FULL_SIZE, out_dir=OUT, stem=f"style_{s}", log=lambda *a: None, **kw)
    print(f"{s}:", {k: kw[k] for k in ("theme", "chart", "icon") if k in kw})
    if styled[s].get("poster"):
        nb.show(styled[s]["poster"], width=1100)
    if styled[s].get("video"):
        nb.video(styled[s]["video"])

# %% [markdown]
# ## 6 · Other data, other places, other years
# The data lines work the same way. Three small maps, each with one or two data choices changed, and the code that
# made them. Run with any of your own: `studio.options(explorer)` says what each explorer takes.
#
# * cyclones of another sea and other years: `area="arabian_sea", years="2000-2025"`;
# * another named storm: `explorer="storm", dataset="Mocha", years=2023`;
# * earthquakes of one region, larger ones only: `explorer="quakes", area="pacific_rim", min_mag=7.0`.

# %%
examples = [dict(explorer="cyclones", area="arabian_sea", years="2000-2025", theme=THEME, chart="waffle"),
            dict(explorer="storm", dataset="Mocha", years=2023, theme=THEME, chart="timeline"),
            dict(explorer="quakes", area="pacific_rim", min_mag=7.0, theme=THEME, chart="timeline")]
pictures = []
for ex in examples:
    sc = studio.scene(**ex)                                               # the scene of these choices, nothing written
    frame = sc.frame(1.0, scale=0.5)
    pictures.append(frame.image())
    frame.close()
    show.code(studio.code(outputs=("poster",), **ex)["python"], title=sc.title)
nb.picture(np.concatenate([pictures[0], gap, pictures[1], gap, pictures[2]], axis=1), width=1100)

# %% [markdown]
# ## A look with a series of its own: the storm lens in chalk, "One storm, many realities"
# Besides the explorers of the studio, one look of the kit has a whole series: the **storm lens** (three ERA5 lenses of one storm:
# temperature 1.5 km up, water vapour 1.5 km up, sea-level pressure with the wind) drawn in the **chalkboard** theme:
# chalk on a green-black board. Six storms (Ciarán, Remal, Haiyan, Ian, Amphan, Idai), each as a poster, a portrait
# film in the poster's own layout and a landscape film, are on the storm-lens explorer page of the site.
#
# The storm lens is not a design of the studio: it is its own explorer (`gismaps.lens.make_storm_lens`) and takes the
# look by name, `theme="chalkboard"` (any theme name of section 1 works the same way). The cell shows the posters of
# the series and prints the line that makes each one; with `MAKE_CHALK_POSTER = True` it also draws Ciarán's poster
# here, from the ERA5 file that ships with the repository (no transfer, under a minute).

# %%
MAKE_CHALK_POSTER = True  #@param {type:"boolean"}

from pathlib import Path

from IPython.display import Image, display

CHALK_SERIES = ("ciaran", "remal", "haiyan", "ian", "amphan", "idai")
_sheet = next((p for p in (q / "docs" / "media" / "looks" / "storm_lens_chalkboard_series.jpg" for q in (Path.cwd(), *Path.cwd().parents))
               if p.is_file()), None)                     # the picture in a clone of the repository, else from the web site
if _sheet:
    display(Image(filename=str(_sheet), width=1100))
else:
    display(Image(url="https://shammun.github.io/gis-map-tutorials/media/looks/storm_lens_chalkboard_series.jpg", width=1100))
for k in CHALK_SERIES:
    print(f"python -m gismaps.lens storm --preset {k} --outputs poster,video,gif --full --theme chalkboard --layout portrait")
try:
    from gismaps.lens import make_storm_lens
except ImportError:
    make_storm_lens = None
    print("\n(the storm-lens explorer is not in this copy of the package: install the repository's package to draw the poster here)")
chalk = None
if MAKE_CHALK_POSTER and make_storm_lens is not None:
    chalk = make_storm_lens(preset="ciaran", outputs=("poster",), fast=True, out_dir=OUT / "chalkboard", theme="chalkboard", log=lambda *a, **k: None)
    print("the same from a terminal:", chalk["command"])
    nb.show(chalk["poster"], width=760)

# %% [markdown]
# ## Check the outputs
# PASS or FAIL for every file, for the code (the printed code is the code that ran) and for the rules a map keeps
# (its credits, a chart that fits).

# %%
import json

record = json.loads(made["json"].read_text(encoding="utf-8"))
refused = False
try:
    studio.validate(explorer="population", chart="rose")                  # a wind rose cannot be filled by population data
except ValueError:
    refused = True
checks = [("the printed code is the code that made the map", made["code"]["python"] == yours["python"]),
          ("the record holds the command and the Python call", record["command"] == yours["cli"] and record["python"] == yours["python"]),
          ("the record keeps the data credits", len(record["credits"]) >= 1),
          ("three looks of one data set were drawn", len(three) == 3),
          ("the ready-made looks of this kind of map were drawn", (not same_kind) or len(made_looks) >= 4),
          ("the looks change only look lines of the code", all("theme=" in c for c in codes) and len(set(codes)) >= 2),
          ("a chart that does not fit is refused before anything is drawn", refused),
          ("the block-4 poster was written", again.stat().st_size > 5000)]
if made["poster"]:
    want = {False: {"landscape": (1920, 1080), "portrait": (1080, 1920)}, True: {"landscape": (3840, 2160), "portrait": (2160, 3840)}}[FULL_SIZE][ORIENTATION]
    checks.append((f"the poster is {want[0]} x {want[1]}", nb.image_size(made["poster"]) == want))
if made["gif"]:
    checks.append(("the GIF is under 5 MB", made["gif"].stat().st_size < 5e6))
if made["video"]:
    checks.append(("the video was written", made["video"].stat().st_size > 20000))
nb.verify(checks)

# %% [markdown]
# ## Download
# On Google Colab this offers everything in the output folder as one zip file. Anywhere else the files are already in
# the output folder.

# %%
nb.download(OUT, "map_studio_outputs.zip")
