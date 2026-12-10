# %% [markdown]
# # Land cover change over time · a slider through the years, and what became what
#
# A city spreads over its fields; savanna becomes soybean farms; a river moves its sand banks. One land-cover map
# per year, read on the same grid, shows **where** the ground changed, **how much** (km² of each class) and **what
# became what** (a from → to table, drawn as a Sankey diagram).
#
# **What you get** for each preset (or your own place):
#
# | output | what it is |
# |---|---|
# | slider film (`slider`) + GIF | one map, a line sweeping across it: the earlier year on its left, the later on its right; through the years, one sweep per year, then the first year against the last (right → left → right → middle) |
# | slider poster (`slider_poster`) | the same page with the line standing in the middle, both years labelled |
# | side by side (`pair`) | first year, last year and the change map (cells that changed, in their new class), with the Sankey of what became what and the area of each class before and after |
# | small multiples (`multiples`) | one small map per year and the share of each class through the years |
# | time-lapse film (`timelapse`, or `view="timelapse"`) + GIF | the film of the small multiples: one large map, each year in turn; the cells that changed class since the year before flash, then settle; a big year label, an area counter and a stacked-area chart that draws itself |
# | web page (`page`) | the first and last year under a slider you drag |
#
# The presets: `dhaka` (Esri 10 m, 2017 to the newest year: the city over its rice fields and wetlands), `phoenix`
# (Esri, the city into the desert), `mato_grosso` (MODIS 500 m, every third year from 2001: savanna and forest become
# cropland). The products and their credits are listed in notebook **31_landcover**; the workshop with a form is
# **32_landcover_change_custom**. Maps created by Shammunul Islam.
#
# **Read with care.** Each year is classified on its own by a machine-learning model, so a few per cent of the cells
# flip between similar classes from one year to the next even where nothing changed (crops ↔ grass, water ↔ bare
# sand). Trends over several years are more reliable than a single year's jump. Never mix products in one series.

# %% [markdown]
# ## [CHANGE] 1 · Settings
# * `PRESET`: `dhaka`, `phoenix` or `mato_grosso`.
# * `DATA`: `latest` (default) = from the preset's first year to the newest year the product has, asked now;
#   `recorded` = the years of the maps on the site.
# * `PROJECT_ID`, `ROUTE`: as in notebook 31. Without Earth Engine, Esri ends in 2023 (Planetary Computer) and the
#   MODIS preset cannot run (the notebook says so and offers the ESA CCI series instead).
# * `THEME`: the look; `DIVIDER`: `vertical` or `diagonal` (the slider line).
# * `MAKE_...`: the outputs (the film takes the longest). `FULL_SIZE`: off = quick (960 × 540), on = full.
# * `AUTHOR`: the name in "Map created by ..."; empty = no such line.

# %%
import os

PRESET = "dhaka"  #@param ["dhaka", "phoenix", "mato_grosso"]
DATA = "latest"  #@param ["latest", "recorded"]
PROJECT_ID = "your-gcp-project"  #@param {type:"string"}
ROUTE = "auto"  #@param ["auto", "stac", "gee"]
THEME = ""  #@param ["", "nordic_light", "paper_atlas", "classic_dark", "sand_terracotta", "ocean_deep", "night_satellite", "pastel_morning", "blueprint", "mono_newspaper", "tropical", "ink_wash", "chalkboard", "risograph"]
DIVIDER = "vertical"  #@param ["vertical", "diagonal"]
MAKE_FILM = True  #@param {type:"boolean"}
MAKE_SLIDER_POSTER = True  #@param {type:"boolean"}
MAKE_SIDE_BY_SIDE = True  #@param {type:"boolean"}
MAKE_SMALL_MULTIPLES = True  #@param {type:"boolean"}
MAKE_TIMELAPSE = True  #@param {type:"boolean"}
MAKE_PAGE = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

from gismaps import nb
from gismaps.compare import nbtools
from gismaps.landcover import explore, sources

nbtools.settings_from_env(globals())
nb.stop_unless(PRESET in explore.PRESETS and explore.PRESETS[PRESET]["kind"] == "change",
               f"PRESET must be one of {', '.join(k for k, v in explore.PRESETS.items() if v['kind'] == 'change')}")
P = explore.PRESETS[PRESET]
OUT = nb.out_dir()
OUTPUTS = tuple(k for k, on in (("slider", MAKE_FILM), ("slider_poster", MAKE_SLIDER_POSTER), ("pair", MAKE_SIDE_BY_SIDE),
                                ("multiples", MAKE_SMALL_MULTIPLES), ("timelapse", MAKE_TIMELAPSE), ("page", MAKE_PAGE)) if on) or ("slider_poster",)
YEARS = P["years"] if DATA == "latest" else P.get("recorded", P["years"])
print(P["label"], "|", sources.SOURCES[P["source"]]["title"], "| years asked:", YEARS, "| outputs:", OUTPUTS)

# %% [markdown]
# ## [RUN] 2 · Earth Engine (optional)
# See notebook 31 for the first-time guide (free Cloud project, registration, the pop-ups). Without it the notebook
# uses the no-key route where the product has one.

# %%
GEE_READY = nbtools.start_earth_engine(PROJECT_ID) if ROUTE != "stac" else False
USE = ROUTE if (GEE_READY or ROUTE == "stac") else "stac"
if P["source"] in ("modis", "dynamicworld") and not GEE_READY:
    nbtools.banner("change", f"{sources.SOURCES[P['source']]['title']} needs Earth Engine",
                   "This run uses ESA CCI Land Cover (300 m, 1992-2020, no key) for the same place instead.")
    P = dict(P, source="cci", years="2001-2020/3", recorded="2001-2020/3")
    YEARS = P["years"]

# %% [markdown]
# ## [RUN] 3 · Everything in one call
# The film takes a minute or two in quick size. The first printed lines name the years found.

# %%
made = explore.make(preset=PRESET, source=P["source"], years=YEARS, route=USE, theme=THEME or None, divider=DIVIDER, outputs=OUTPUTS,
                    fast=not FULL_SIZE, out_dir=OUT, author=AUTHOR.strip() or None)
N = made["numbers"]
print("\nDATA USED:", N["data_versions"], "| route", N["route"], "| grid", N["cell_m"], "m")
nbtools.show(made)

# %% [markdown]
# **How to read it.** In the film, the left of the line is the earlier year and the right the later year; the chips
# at the top name them. The chart follows the years with a playhead. On the side-by-side poster the third map keeps
# only the cells that changed class, in the colour of their new class (everything else is pale). The Sankey diagram
# joins each class of the first year (left) to the classes those same cells have in the last year (right); the width
# of each ribbon is its area, and the pale ribbons are cells that kept their class.

# %%
ys = N["years"]
print(f"{'class':<20}" + "".join(f"{y:>9}" for y in ys))
for name in N["areas_km2"][str(ys[0])]:
    row = [N["areas_km2"][str(y)][name] for y in ys]
    if max(row) > 0:
        print(f"{name:<20}" + "".join(f"{v:>9,.0f}" for v in row))
print(f"\n{N['focus']}: {N['focus_change_km2']:+,.0f} km² from {ys[0]} to {ys[-1]}; cells that changed class: {N['changed_km2']:,.0f} km²")
print("\nLargest changes of class (from -> to, km²):")
flows = [(a, b, v) for a, row in N["transitions_km2"].items() for b, v in row.items() if a != b]
for a, b, v in sorted(flows, key=lambda t: -t[2])[:8]:
    print(f"  {a:<20} -> {b:<20} {v:>9,.0f}")

# %% [markdown]
# ## [RUN] 4 · The method, one step at a time
# ### Step 1 · Every year on one grid
# All years are read onto the **same** grid, so that cell (i, j) is the same piece of ground in every year. That is
# what makes a cell-by-cell comparison possible. (The years are cached, so this reads from disk.)

# %%
import numpy as np

from gismaps import compare as C
from gismaps.landcover import classes as K

where = C.locate(box=P["box"])
g = C.grid(where["box"], cell_m=N["cell_m"])
first = sources.read(P["source"], ys[0], g, route=N["route"])["classes"]
last = sources.read(P["source"], ys[-1], g, route=N["route"])["classes"]
print("grid", g["shape"], "| cells with data in both years:", int(((first >= 0) & (last >= 0)).sum()))

# %% [markdown]
# ### Step 2 · The from → to matrix
# `compare.transitions(a, b, n, g)` counts, for every pair of classes (i, j), the km² of cells that were class i in
# the first year and are class j in the last. The diagonal is what stayed; everything off it changed.

# %%
M = C.transitions(first, last, K.N, g)
print("rows = " + str(ys[0]) + ", columns = " + str(ys[-1]) + " (km²)")
print(" " * 14 + "".join(f"{s[:9]:>10}" for s in K.SHORT))
for i in range(K.N):
    if M[i].sum() > 0:
        print(f"{K.SHORT[i]:<14}" + "".join(f"{v:>10,.0f}" for v in M[i]))

# %% [markdown]
# ### Step 3 · The change map and the slider
# `classes.change_picture` paints cells that changed in their new class and leaves the rest pale. `compare.Layer`
# holds a picture and its label; `compare.slider_poster` draws the page with the line in the middle.

# %%
st = C.Stage(where, g, theme=THEME or P["theme"], scale=0.5, title=f"{P['label']}: {ys[0]} and {ys[-1]}", subtitle="Built step by step in the notebook.",
             credits=[sources.credit(P["source"], ys, N["route"])], author=AUTHOR.strip() or None)
p = C.slider_poster(st, C.Layer(K.picture(first), str(ys[0])), C.Layer(K.picture(last), str(ys[-1])), OUT / "step_slider.png")
nb.show(p)
p = C.side_by_side(st, [C.Layer(K.picture(first), str(ys[0])), C.Layer(K.picture(last), str(ys[-1])),
                        C.Layer(K.change_picture(first, last), "Changed")], OUT / "step_pair.png",
                   panel=lambda fr, info: C.sankey(fr, info["rects"]["chart"], M, K.SHORT, K.COLOURS, left=str(ys[0]), right=str(ys[-1]), title="WHAT BECAME WHAT (km²)"))
nb.show(p)

# %% [markdown]
# ### Step 4 · The swipe motion
# `compare.swipe_path(u)` says where the line stands at time `u` (0 to 1): from the right edge slowly to the left, back
# to the right, and to the middle. The film is a list of frames, each put together from pictures drawn once.

# %%
for u in np.linspace(0, 1, 11):
    print(f"t = {u:.1f}  line at {100 * C.swipe_path(u):5.1f} % of the width")

# %% [markdown]
# ## [RUN] 5 · Other looks of this map
# The same pages in other themes (only `theme=` changes), from the gallery.

# %%
from IPython.display import HTML, display

SITE = "https://shammun.github.io/gis-map-tutorials/media/explore"
looks = [P["theme"]] + list(explore.VARIANTS.get(PRESET, ()))
if nb.in_notebook():
    display(HTML("".join(f'<figure style="display:inline-block;width:31%;margin:4px"><img src="{SITE}/landcover_{PRESET}{"" if t == P["theme"] else "_" + t}_800.jpg" '
                         f'style="width:100%" alt="{t}"><figcaption>{t}</figcaption></figure>' for t in looks)))
print("looks of this preset:", ", ".join(looks))

# %% [markdown]
# ## [RUN] 6 · Make the video for any combination
# Films exist on the site for a few presets only; any combination of place, product, years and look gets its film
# with this cell. Change the values, set `RUN_IT = True`.

# %%
RUN_IT = False  #@param {type:"boolean"}
combo = dict(kind="change", lat=33.45, lon=-112.07, radius_km=35, source="esri", years="2017,2020,2023,latest", focus="Built-up",
             theme="night_satellite", divider="diagonal", outputs=("slider",), fast=True)
print(explore.code(**combo))
print("python -m gismaps.landcover change --lat 33.45 --lon -112.07 --radius-km 35 --source esri --years 2017,2020,2023,latest "
      "--focus Built-up --theme night_satellite --divider diagonal --outputs slider")
if RUN_IT:
    nbtools.show(explore.make(route=USE, out_dir=OUT, **combo))

# %% [markdown]
# ## [RUN] 7 · Check the outputs

# %%
checks = [(f"{k} written", made.get({"slider": "video"}.get(k, k)) is not None) for k in OUTPUTS]
checks.append(("record (JSON) written", os.path.exists(made["json"])))
checks.append(("from -> to matrix adds up to the area seen in both years (within 1 %)",
               abs(sum(v for row in N["transitions_km2"].values() for v in row.values()) - N["mapped_km2"]) <= 0.01 * N["mapped_km2"] + 1))
nb.verify(checks)

# %% [markdown]
# ## [RUN] 8 · Download (Google Colab)

# %%
if nb.in_colab():
    nb.download(OUT, "landcover_change_outputs.zip")
