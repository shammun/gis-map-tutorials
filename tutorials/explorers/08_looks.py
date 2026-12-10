# %% [markdown]
# # Looks: choose a theme, a chart and an icon for any map
#
# **The idea.** The same data can be drawn as an old atlas plate, a blueprint, a two-ink print or lights on a night
# map. A *look* here has three parts that you choose separately:
#
# * a **theme**: the ground (flat, gradient, paper grain, drawing grid, print dots, wash, vignette, stars), the
#   colours of land, sea, coast and type, the fonts, the frame, and the colour maps of the data, chosen so that the
#   data reads on that ground;
# * a **chart** beside the map: fifteen kinds (ridgeline, year clock, horizon, stream, bump, waffle, beeswarm,
#   sparklines, rose, slope, calendar, dumbbell, gauge, stacked areas, timeline). Each can grow with the film's clock;
# * an **icon** on whatever moves (a whale on a whale's track, a cyclone symbol that turns the right way for its
#   hemisphere) and in the key.
#
# This notebook shows every theme, chart and icon, then makes one map in the look you chose.
#
# **Data (open, no key, no account).** The examples use small files that ship with the repository: tropical-cyclone
# tracks (IBTrACS v04r01, NOAA NCEI), tagged animals (Movebank Data Repository, CC0 1.0), people per cell (GHS-POP
# R2023A, European Commission JRC, CC BY 4.0), earthquakes (USGS ComCat, public domain), ERA5 fields (Copernicus
# Climate Change Service / ECMWF) and Sentinel-2 water masks (Copernicus). Land, coast and borders: Natural Earth
# (public domain). Fonts: open fonts under the SIL Open Font License 1.1 (`data/fonts/LICENCES.md`).
#
# **Read this before you choose.**
# * A look changes how a map is read, not what it says. The numbers, the colour scale's meaning and the credits stay.
# * No theme uses a rainbow colour map. Every sequential map runs one way from light to dark (or dark to light on a
#   dark ground), and the categorical colours stay apart for colour-blind readers.
# * A chart only fits data that can fill it. A wind rose needs directions; a bump chart needs ranks over time. Each
#   map lists the charts that fit; another choice stops with a plain message.
# * The charts in section 3 are drawn with **sample numbers**, to show the kinds. On a map they show its own data.
#
# Steps: Settings → 1 the themes → 2 change parts of a theme → 3 the charts → 4 the icons → 5 a track that draws
# on → 6 a design in your look (and the storm lens in chalk, a look with a series of its own) → 7 the same for any
# explorer → check → download.

# %% [markdown]
# ## Settings
# Fill in the form (on Google Colab it is a form with lists and tick boxes; anywhere else, edit the values).
#
# * `THEME`: the look. `classic_dark` is the navy ground of the first maps of this site.
# * `BACKGROUND`, `PALETTE`: leave at `theme` to keep the theme as it is, or replace its kind of ground or its data
#   colours.
# * `DESIGN`: a ready-made map (one explorer with its data) that is drawn in your look in step 6.
# * `CHART`, `ICON`: `auto` keeps the design's own. Another chart must fit the design's data (step 6 says which do).
# * `AUTHOR`: the name in the line "Map created by ..." on every picture. Put your own name when you make your own
#   map; leave it empty for no such line. The data credits under it always stay.
# * FAST (the default) draws a 1920 × 1080 poster and a small film (960 × 540, 15 frames a second). `FULL_SIZE`
#   draws a 3840 × 2160 poster and a 1920 × 1080 film at 30 frames a second (several minutes).

# %%
import os
import sys

THEME = "paper_atlas"  #@param ["classic_dark", "paper_atlas", "ocean_deep", "blueprint", "risograph", "pastel_morning", "nordic_light", "sand_terracotta", "night_satellite", "mono_newspaper", "tropical", "ink_wash", "chalkboard"]
BACKGROUND = "theme"  #@param ["theme", "flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"]
PALETTE = "theme"  #@param ["theme", "ember", "sea", "moss", "ink", "sepia", "plum", "blueprint", "terracotta", "viridis", "cividis", "mako"]
DESIGN = "bay_of_bengal_paper_atlas"  #@param ["whales_ocean_deep", "ospreys_tropical", "bay_of_bengal_paper_atlas", "amphan_blueprint", "freddy_ocean_deep", "bangladesh_risograph", "electricity_mono_newspaper", "vortex_ink_wash", "quakes_night_satellite", "dhaka_air_pastel_morning", "jamuna_sand_terracotta", "ciaran_chalkboard", "sea_ice_nordic_light"]
CHART = "auto"  #@param ["auto", "none", "ridgeline", "year_clock", "horizon", "stream", "bump", "waffle", "beeswarm", "sparklines", "rose", "slope", "calendar", "dumbbell", "gauge", "area_stack", "timeline"]
ICON = "auto"  #@param ["auto", "none", "whale", "dolphin", "turtle", "bird", "stork", "butterfly", "elephant", "caribou", "shark", "fish", "cyclone_nh", "cyclone_sh", "raindrop", "snowflake", "sun", "wind", "wave", "ship", "plane", "building", "river", "mountain", "thermometer", "person", "coin", "factory", "tree", "earthquake"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = False  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

import matplotlib

matplotlib.use("Agg")                            # pictures are made as files and shown by nb.show / nb.picture
import matplotlib.pyplot as plt
import numpy as np

from gismaps import nb                           # helpers: show(), video(), STOP checks, PASS / FAIL
from gismaps import studio
from gismaps.look import charts, icons, mapkit, show, themes, track_draw, variants

for _k in ("THEME", "BACKGROUND", "PALETTE", "DESIGN", "CHART", "ICON", "AUTHOR"):       # (tests set the form from outside)
    if os.environ.get("GIS_" + _k) is not None:
        globals()[_k] = os.environ["GIS_" + _k]
if "--full" in sys.argv or os.environ.get("GIS_MODE") == "FULL":
    FULL_SIZE = True
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(THEME in themes.names(), f"THEME = {THEME!r} must be one of {themes.names()}")
nb.stop_unless(BACKGROUND in ("theme", *themes.BACKGROUNDS), f"BACKGROUND = {BACKGROUND!r} must be theme or one of {list(themes.BACKGROUNDS)}")
nb.stop_unless(PALETTE in ("theme", *themes.PALETTES), f"PALETTE = {PALETTE!r} must be theme or one of {list(themes.PALETTES)}")
nb.stop_unless(DESIGN in variants.names(), f"DESIGN = {DESIGN!r} must be one of {variants.names()}")
nb.stop_unless(CHART in ("auto", "none", *charts.names()), f"CHART = {CHART!r} must be auto, none or one of {charts.names()}")
nb.stop_unless(ICON in ("auto", "none", *icons.names()), f"ICON = {ICON!r} must be auto, none or one of {icons.names()}")
OUT = nb.out_dir(OUT_DIR)
LOOK = themes.get(THEME, background=BACKGROUND, palette=PALETTE)          # the theme with your two replacements
print("theme:", LOOK.title, "| ground:", LOOK.bg_kind, "| data colours:", LOOK.palette, "| outputs:", ", ".join(OUTPUTS), "|",
      "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · The themes
# `themes.names()` lists them; `themes.get(name)` gives one as an object whose fields are the whole specification.
# The cell prints the list, then draws the same small base map (the Bay of Bengal, Natural Earth) in every theme, so
# you can compare ground, land, coast, type and frame. The last lines print the contrast of your theme's type, accent
# and strongest data colour against its ground (the WCAG ratio: 1 = no contrast, 21 = black on white; text wants 4.5
# or more, large marks 3 or more).

# %%
for name in themes.names():
    t = themes.get(name)
    print(f"{name:<16} {t.mood:<5} ground: {t.bg_kind:<9} title font: {t.font_title:<22} {t.says}")


def small_map(theme, title=None, scale=0.25):
    """One small frame: the Bay of Bengal in a theme, with the theme's name as the title."""
    fr = mapkit.Frame(theme, scale=scale)
    mv = mapkit.MapView(fr, (77, 101, 3, 28))
    mv.base("110m", labels=False)
    fr.ornament()
    fr.title(title or fr.theme.title)
    img = fr.image()
    fr.close()
    return img


tiles = [small_map(n) for n in themes.names()]
gap = np.full((tiles[0].shape[0], 8, 3), 255, np.uint8)
rows = []
for r in range(0, len(tiles), 4):
    row = tiles[r:r + 4] + [np.full_like(tiles[0], 255)] * (4 - len(tiles[r:r + 4]))
    rows.append(np.concatenate([p for t in row for p in (t, gap)][:-1], axis=1))
sheet = np.concatenate([p for r in rows for p in (r, np.full((8, r.shape[1], 3), 255, np.uint8))][:-1], axis=0)
nb.picture(sheet, width=1100)
c = themes.check(LOOK)
print(f"{LOOK.name}: type {c['ink']:.1f}, small type {c['muted']:.1f}, accent {c['accent']:.1f}, track {c['track']:.1f}, "
      f"strongest data colour {c['data_top']:.1f}; one-direction colour map: {c['monotonic']}; passes: {c['ok']}")

# %% [markdown]
# ## 2 · Change parts of a theme
# A theme is a bundle, and two of its parts can be replaced on their own:
#
# * `background=`: the kind of ground. The eight kinds are drawn below in your theme's two ground colours.
# * `palette=`: the data colours. Each palette is a list of stops from light to dark; on a dark theme it is used the
#   other way round, so low values sit near the ground and high values stand out. The strips below are drawn as your
#   theme would use them (low values at the left).
#
# In code: `themes.get("paper_atlas", background="grid", palette="sea")`. Any other field can be replaced the same
# way, for example `accent="#b3261e"`.

# %%
grounds = [themes.background(themes.get(THEME, background=k), 384, 216) for k in themes.BACKGROUNDS]
fig, axes = plt.subplots(2, 4, figsize=(11, 3.6), dpi=110)
for ax, k, g in zip(axes.ravel(), themes.BACKGROUNDS, grounds):
    ax.imshow(g)
    ax.set_title(k, fontsize=10)
    ax.axis("off")
fig.tight_layout()
fig.savefig(OUT / "look_backgrounds.png")
plt.close(fig)
nb.show(OUT / "look_backgrounds.png", width=1000)

fig, ax = plt.subplots(figsize=(11, 3.2), dpi=110)
for i, k in enumerate(themes.PALETTES):
    ramp = themes.get(THEME, palette=k).cmap("seq")(np.linspace(0, 1, 256))[None, :, :3]
    ax.imshow(ramp, extent=(0, 1, i + 0.15, i + 0.85), aspect="auto")
    ax.text(-0.01, i + 0.5, k, ha="right", va="center", fontsize=10)
ax.set_xlim(-0.12, 1)
ax.set_ylim(len(themes.PALETTES), 0)
ax.axis("off")
fig.savefig(OUT / "look_palettes.png")
plt.close(fig)
nb.show(OUT / "look_palettes.png", width=1000)

# %% [markdown]
# ## 3 · The charts
# `charts.names()` lists the fifteen kinds. Every chart is one function that takes a matplotlib axes, plain arrays,
# a theme and `t` (0 to 1): the part of the chart that is drawn. `t=1` is the finished chart of a poster; a film
# calls the same function with a growing `t`.
#
# The sheet below draws every kind with **sample numbers** in your theme. Under it, one chart (the bump chart) is
# drawn at `t` = 0.3, 0.6 and 1.0: this is how a chart grows with the film's clock.

# %%
for k in charts.names():
    print(f"{k:<11} {charts.SAYS[k]}")
fig = charts.sheet(LOOK)
fig.savefig(OUT / "look_charts.png", facecolor=fig.get_facecolor())
plt.close(fig)
nb.show(OUT / "look_charts.png", width=1100)

years = np.arange(1980, 2040, 10)
people = np.array([[3.2, 5.1, 7.4, 10.6, 14.8, 19.0], [1.1, 1.6, 2.2, 3.0, 4.0, 5.1], [0.9, 1.0, 1.2, 1.3, 1.4, 1.5],
                   [0.3, 0.5, 0.8, 1.2, 1.5, 1.8], [0.6, 0.8, 1.0, 1.3, 1.6, 1.9]])       # sample numbers (millions)
ranks = (-people).argsort(axis=0).argsort(axis=0) + 1                                   # rank 1 = most people
fig = plt.figure(figsize=(11, 3.3), dpi=110)
fig.patch.set_facecolor(themes.mix(LOOK.bg, LOOK.bg2, 0.5))
for i, t in enumerate((0.3, 0.6, 1.0)):
    ax = fig.add_axes([0.02 + i * 0.33, 0.06, 0.30, 0.78])
    ax.set_facecolor("none")
    charts.bump(ax, years, ranks, ["Ada", "Bo", "Cy", "Di", "Ed"], LOOK, t=t, title=f"t = {t}", size=15, xticks=[1980, 2000, 2020],
                values=people)
fig.savefig(OUT / "look_chart_grows.png", facecolor=fig.get_facecolor())
plt.close(fig)
nb.show(OUT / "look_chart_grows.png", width=1100)

# %% [markdown]
# ## 4 · The icons
# `icons.names()` lists them. Every icon is drawn in this repository from curves and simple shapes, as one matplotlib
# path, so it scales to any size and takes any colour. `icons.draw(ax, name, x, y, size, colour, heading=...)` puts
# one on any axes; `heading` turns it along a track (a side view is mirrored and tilted, never turned upside down).
#
# **The cyclone symbol has two forms.** A tropical cyclone turns anticlockwise in the Northern Hemisphere and
# clockwise in the Southern Hemisphere (seen from above). `icons.cyclone_for(latitude)` returns the right one, and
# the arms of the symbol trail behind the turning.

# %%
fig = icons.sheet(LOOK)
fig.savefig(OUT / "look_icons.png", facecolor=fig.get_facecolor())
plt.close(fig)
nb.show(OUT / "look_icons.png", width=1000)
for lat, place in ((21.6, "Bay of Bengal"), (-18.0, "Mozambique Channel")):
    print(f"{place} ({lat:+.1f}°): {icons.cyclone_for(lat)}")

# %% [markdown]
# ## 5 · A track that draws on
# In a film a track should grow from its start to its end, not appear whole. `track_draw.draw_track(ax, x, y, f)`
# draws the first fraction `f` of a path **by length**, so the head moves at an even pace, with a glowing head and,
# if you like, an icon riding it. `track_draw.stagger(n, t)` gives the fractions of `n` tracks that draw one after
# another. The four pictures are one made-up path at `f` = 0.25, 0.5, 0.75 and 1 (at 1 the head is gone: the track
# has arrived).

# %%
s = np.linspace(0, 1, 200)
path_x, path_y = 0.1 + 0.8 * s, 0.5 + 0.28 * np.sin(s * 2 * np.pi) * (1 - 0.4 * s)        # a made-up path, for the demonstration
fig = plt.figure(figsize=(11, 2.6), dpi=110)
fig.patch.set_facecolor(themes.mix(LOOK.bg, LOOK.bg2, 0.5))
moving_icon = ICON if ICON in icons.MOVERS else "whale"
for i, f in enumerate((0.25, 0.5, 0.75, 1.0)):
    ax = fig.add_axes([0.01 + i * 0.25, 0.04, 0.23, 0.92])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_facecolor("none")
    ax.axis("off")
    track_draw.draw_track(ax, path_x, path_y, f, theme=LOOK, width=2.4, icon=moving_icon, icon_size=0.16, start_dot=True)
    ax.text(0.03, 0.06, f"f = {f}", color=LOOK.muted, fontsize=10)
fig.savefig(OUT / "look_track.png", facecolor=fig.get_facecolor())
plt.close(fig)
nb.show(OUT / "look_track.png", width=1100)

# %% [markdown]
# ## 6 · A ready-made design, in your look
# A design is one explorer with its data and a look chosen to fit the subject (`variants.names()`). Here the design
# you chose is drawn **in your theme**, with your chart and icon if you set them. The cell first prints which charts
# and icons fit this design's data, and stops with a plain message if your choice does not fit.
#
# The same from a terminal: `python -m gismaps.look make --variant bay_of_bengal_paper_atlas --theme blueprint
# --chart waffle --outputs poster,gif` and `python -m gismaps.look list` shows every theme, chart, icon and design.
#
# **Looks already made for this map.** Every design has a few more ready-made looks of the same map
# (`variants.looks(DESIGN)`), the ones shown as a row of pictures on the design's web page. The first cell below
# draws them side by side, small, so you can pick one: `variants.make(DESIGN, look="nordic_light")` makes it, and so
# does `--look nordic_light` on the command line. Your own `THEME` is not limited to these.

# %%
ready = variants.looks(DESIGN)                   # the design's own look first, then the others
for q in ready:
    print(f"{'own  ' if q['default'] else 'other'} look={q['key']!r:<18} chart={q['chart']!r:<13} icon={q['icon']!r}")
map_choices = {k: v for k, v in variants.choices(DESIGN).items() if k not in ("explorer", "theme", "background", "palette", "chart", "icon")}
ready_frames = show.looks_strip(variants.choices(DESIGN)["explorer"], [variants.look(DESIGN, q["key"]) for q in ready], width=1100, scale=0.25,
                                **map_choices)

# %%
design = variants.choices(DESIGN)
can = studio.options(design["explorer"])
print(f"{DESIGN}: the explorer is {design['explorer']!r}. {can['says']}")
print("charts that fit:", ", ".join(can["charts"]), "| icons that fit:", ", ".join(can["icons"]))
mine = dict(theme=THEME, background=BACKGROUND, palette=PALETTE)
if CHART != "auto":
    mine["chart"] = CHART
if ICON != "auto":
    mine["icon"] = ICON
try:
    studio.validate(**{**design, **mine})
except ValueError as err:
    nb.stop_unless(False, str(err))
made = variants.make(DESIGN, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, stem=f"look_{DESIGN}_{THEME}", author=AUTHOR.strip() or None, **mine)
print(made["facts"]["title"])
if made["poster"]:
    nb.show(made["poster"], width=1100)

# %%
if made["gif"]:
    show.gif(made["gif"])
if made["video"]:
    nb.video(made["video"])

# %% [markdown]
# **The film of any combination.** The ready-made looks above are shown as **posters**. Any design in any look (or
# any theme, chart and icon of your own) can also be made as a **film** and a **GIF**: put `"video"` and `"gif"` in
# `OUTPUTS` above, or use the cell below. It is off by default (`MAKE_EXAMPLE_FILM = False`) so that Run all stays
# quick; tick it to make the film (about one to three minutes for the quick size).

# %%
MAKE_EXAMPLE_FILM = False  #@param {type:"boolean"}

film_code = """film = variants.make("jamuna_sand_terracotta", look="nordic_light", outputs=("video", "gif"), fast=True, out_dir=OUT)"""
print(film_code)                                           # the code: change the design, the look or the outputs and run again
if MAKE_EXAMPLE_FILM:
    exec(film_code)
    nb.video(film["video"])
else:
    print("\n(tick MAKE_EXAMPLE_FILM to run it; the same with the command line:)\n"
          "python -m gismaps.look make --variant jamuna_sand_terracotta --look nordic_light --outputs video,gif")

# %% [markdown]
# ## A look with a series of its own: the storm lens in chalk, "One storm, many realities"
# Besides the designs above, one look of the kit has a whole series: the **storm lens** (three ERA5 lenses of one storm:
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
# ## 7 · The same for any explorer
# The designs are only sets of choices for one function, `studio.studio`. The cell prints the exact call that made
# the map above, and the one-line command for a terminal. Change `theme=`, `chart=` or `icon=` in it, or the data
# choices, and run it: that is all there is to choosing a look. `studio.options()` lists the explorers and
# `studio.options("quakes")` what one of them accepts. The notebook **Map Studio** (`09_map_studio`) walks through
# that call line by line.
#
# The explorers of the other tutorials (forecast, buildings, lens maps, glass stack, river epochs, track glow, storm
# block) keep their own look; `studio.options()` lists them under "native".

# %%
print(made["code"]["python"])
print()
print(made["code"]["cli"])
print()
for name, says in studio.options()["explorers"].items():
    print(f"{name:<11} charts: {', '.join(studio.options(name)['charts'][:-1]):<52} {says}")

# %% [markdown]
# ## Check the outputs
# PASS or FAIL for every file this notebook made, and for the rules a look must keep (the credit line, the contrast,
# the one-direction colour map).

# %%
import json

record = json.loads(made["json"].read_text(encoding="utf-8"))
checks = [("the theme sheet has every theme", len(tiles) == len(themes.names())),
          ("the design has at least three other ready-made looks, all drawn", len(ready) >= 4 and len(ready_frames) == len(ready)),
          ("the chart sheet was written", (OUT / "look_charts.png").stat().st_size > 20000),
          ("the icon sheet was written", (OUT / "look_icons.png").stat().st_size > 20000),
          ("the track demonstration was written", (OUT / "look_track.png").stat().st_size > 5000),
          ("your theme keeps enough contrast", themes.check(LOOK)["ok"] or BACKGROUND != "theme" or PALETTE != "theme"),
          ("the data colours run one way in lightness", themes.check(LOOK)["monotonic"]),
          ("the record names the theme, chart and icon", all(k in record for k in ("theme", "chart", "icon", "command", "python"))),
          ("the record keeps the data credits", len(record["credits"]) >= 2),
          ("the chalkboard series is shown (and its poster drawn where the storm lens is installed)", chalk is None or chalk["poster"].exists())]
if made["poster"]:
    w, h = nb.image_size(made["poster"])
    checks.append((f"the poster is {'3840 x 2160' if FULL_SIZE else '1920 x 1080'}", (w, h) == ((3840, 2160) if FULL_SIZE else (1920, 1080))))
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
nb.download(OUT, "looks_outputs.zip")
