# %% [markdown]
# # Land cover and land use · reproduce the gallery, and see every step
#
# **Land cover** is what covers the ground: water, trees, grass, crops, buildings, bare sand. **Land use** is what
# people do with it (farming, housing, industry). Satellites see the cover; a few classes (crops, built-up) are uses
# as well. Since 2020 several free maps classify every 10 m square of the Earth's land, from Sentinel-2 pictures and
# machine learning, once a year.
#
# **What you get.** For a country, a region, or a point and a radius: a poster of the land cover of one year (the
# newest by default) with the area of each class, and a small interactive web page. Then the method, one step per
# cell: the grid, reading one year, translating the product's classes into eight common ones, counting the areas,
# drawing the page.
#
# **The products** (all free; the newest year is asked when you run the notebook)
#
# | key | product | cell | years | needs |
# |---|---|---|---|---|
# | `esri` | Esri / Impact Observatory annual land use / land cover (9 classes) | 10 m | 2017 to the newest | nothing for 2017-2023 (Planetary Computer); Earth Engine for the newest years |
# | `worldcover` | ESA WorldCover (11 classes) | 10 m | 2020, 2021 | nothing |
# | `dynamicworld` | Google / WRI Dynamic World (9 classes, near real time) | 10 m | 2016 to last year | Earth Engine |
# | `modis` | NASA MODIS MCD12Q1 (IGBP, 17 classes) | 500 m | 2001 to the newest | Earth Engine |
# | `cci` | ESA CCI Land Cover (22 classes) | 300 m | 1992-2020 | nothing |
#
# The notebook **32_landcover_change** shows the change through the years (a slider film, small multiples, a Sankey
# of what became what); **31_landcover_custom** is the workshop with a form for your own place, product and look.
#
# **Data and credits** are printed on every map: Esri | Impact Observatory (Karra et al. 2021, CC BY 4.0); © ESA
# WorldCover project, contains modified Copernicus Sentinel data (CC BY 4.0); Dynamic World (Brown et al. 2022,
# Google and WRI, CC BY 4.0); MODIS MCD12Q1 v6.1 (NASA LP DAAC); ESA CCI Land Cover. Borders: Natural Earth; district
# lines and names: geoBoundaries (each country's licence is printed). Maps created by Shammunul Islam.

# %% [markdown]
# ## [CHANGE] 1 · Settings
# * `PRESET`: `bangladesh` (the whole country, newest year). The change presets (`dhaka`, `phoenix`, `mato_grosso`)
#   are in notebook 32.
# * `DATA`: `latest` (default) = the newest year the product has, asked now; `recorded` = the year of the map on the
#   site. The first lines the map cell prints say which year was used.
# * `PROJECT_ID`: leave `"your-gcp-project"` to stay on the no-key route (Esri 2017-2023 from the Planetary Computer).
#   With your Google Cloud project ID, Earth Engine gives the newest Esri years and the Dynamic World and MODIS maps.
# * `ROUTE`: `auto` uses Earth Engine when the project works, else the no-key route; `stac` = no key; `gee` = Earth Engine only.
# * `THEME`: the look of the page (13 themes: `paper_atlas`, `nordic_light`, `classic_dark`, `sand_terracotta`, ...).
# * `MAKE_POSTER`, `MAKE_PAGE`: the outputs. `FULL_SIZE`: off = a quick 960 × 540 poster; on = 3840 × 2160.
# * `AUTHOR`: the name in "Map created by ..."; empty = no such line. The data credits always stay.

# %%
import os

PRESET = "bangladesh"  #@param ["bangladesh"]
DATA = "latest"  #@param ["latest", "recorded"]
PROJECT_ID = "your-gcp-project"  #@param {type:"string"}
ROUTE = "auto"  #@param ["auto", "stac", "gee"]
THEME = "paper_atlas"  #@param ["paper_atlas", "classic_dark", "nordic_light", "sand_terracotta", "ocean_deep", "blueprint", "pastel_morning", "night_satellite", "mono_newspaper", "tropical", "ink_wash", "chalkboard", "risograph"]
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_PAGE = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

from gismaps import nb
from gismaps.compare import nbtools
from gismaps.landcover import explore, sources

nbtools.settings_from_env(globals())                     # (only the automated tests use this; it does nothing here)
nb.stop_unless(PRESET in explore.PRESETS, f"PRESET must be one of {', '.join(explore.PRESETS)}")
P = explore.PRESETS[PRESET]
OUT = nb.out_dir()
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("page", MAKE_PAGE)) if on) or ("poster",)
YEARS = P["years"] if DATA == "latest" else P.get("recorded", P["years"])
print(P["label"], "|", sources.SOURCES[P["source"]]["title"], "| years asked:", YEARS, "| outputs:", OUTPUTS, "| written to", OUT)

# %% [markdown]
# ## [RUN] 2 · Earth Engine (optional)
# With the placeholder project this cell says that the no-key route is used, and the notebook goes on.
#
# **First time with Earth Engine?** (only if you want it)
# 1. Make a free Google Cloud project at https://console.cloud.google.com/projectcreate and note its **Project ID**.
# 2. Register it for Earth Engine at https://console.cloud.google.com/earth-engine/configuration: *Register* →
#    *Unpaid usage* → your kind of work (noncommercial use is free).
# 3. Enable the Earth Engine API for the project: https://console.cloud.google.com/apis/library/earthengine.googleapis.com
# 4. Put the ID into `PROJECT_ID` above and run again. On Colab a pop-up asks "Allow this notebook to access your
#    Google credentials?" (*Allow*), then your Google account (choose the one that owns the project), then a page of
#    permissions (*Continue*). On your own computer a browser tab opens; sign in and copy the code it shows into the
#    box under the cell.
# 5. Common errors: "project not registered" → step 2; "API has not been used in project" → step 3; "permission
#    denied" → the account you chose does not own the project. The notebook then continues without Earth Engine.

# %%
GEE_READY = nbtools.start_earth_engine(PROJECT_ID) if ROUTE != "stac" else False
USE = ROUTE if (GEE_READY or ROUTE == "stac") else "stac"
print("route:", "Google Earth Engine" if USE in ("gee", "auto") and GEE_READY else "no key (Microsoft Planetary Computer)")

# %% [markdown]
# ## [RUN] 3 · The map in one call
# `explore.make` does every step below and writes the outputs. The log says which year it found, the grid, and what it read.

# %%
made = explore.make(preset=PRESET, years=YEARS, route=USE, theme=THEME, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT,
                    author=AUTHOR.strip() or None)
N = made["numbers"]
print("\nDATA USED:", N["data_versions"], "| route", N["route"], "| grid", N["cell_m"], "m")
nbtools.show(made)

# %% [markdown]
# **How to read the map.** Each colour is one of eight classes (the key). The bars give the area of each class
# and its share of the map. "Built-up" includes roads and paved yards; "Shrub and grass" includes pasture. Rivers
# with sand banks (chars) change from year to year between "Water" and "Bare ground". The classes are an automatic
# classification: right for most cells, wrong for some (a field after harvest can be called bare, a dense orchard trees).

# %%
y = N["years"][-1]
tot = sum(N["areas_km2"][str(y)].values())
for name, km2 in sorted(N["areas_km2"][str(y)].items(), key=lambda t: -t[1]):
    if km2 > 0:
        print(f"{name:<20} {km2:>12,.0f} km²   {100 * km2 / tot:5.1f} %")

# %% [markdown]
# ## [RUN] 4 · The method, one step at a time
# ### Step 1 · Where, and the grid
# `compare.locate` turns the place into a box (west, south, east, north) in the shape of the map on the page, and the
# outline inside which areas are counted. `compare.grid` cuts the box into cells that are square on the ground. A
# whole country at 10 m would be billions of cells, so the cell grows with the map (a few hundred metres for a country).

# %%
from gismaps import compare as C

where = C.locate(country=P["country"])
g = C.grid(where["box"], cell_m=explore._nice_cell(sources.suggest_cell(P["source"], where["box"], fast=not FULL_SIZE)))
print("box:", [round(v, 3) for v in where["box"]], "| grid", g["shape"][1], "x", g["shape"][0], "cells of", g["cell_m"], "m")

# %% [markdown]
# ### Step 2 · Read one year
# `sources.read` reads the product onto the grid. On the no-key route it opens the product's Cloud-Optimised GeoTIFF
# tiles from the Planetary Computer and reads only the smaller copy (overview) just finer than our cells, taking the
# most common class inside each cell. On Earth Engine one request with the exact grid comes back. It is cached: the
# second call reads a small local file. The codes are the product's own class numbers.

# %%
import numpy as np

r = sources.read(P["source"], y, g, route=N["route"])
codes, counts = np.unique(r["codes"][np.isfinite(r["codes"])], return_counts=True)
from gismaps.landcover import classes as K

for c_, n_ in zip(codes, counts):
    print(f"product code {int(c_):>3}  {K.NATIVE[P['source']].get(int(c_), '?'):<28} {n_:>9,} cells")

# %% [markdown]
# ### Step 3 · Eight common classes
# Each product has its own list of classes; `classes.MAPS` says where each code goes, so that years and products can
# be compared. The table below is the one this product uses.

# %%
for code, common in sorted(K.MAPS[P["source"]].items()):
    if code in K.NATIVE[P["source"]]:
        print(f"{code:>3} {K.NATIVE[P['source']][code]:<34} -> {K.NAMES[common] if common >= 0 else 'no data'}")
cls = np.where(C.outline_mask(g, where.get("shape")), r["classes"], -1)

# %% [markdown]
# ### Step 4 · Areas
# A cell's area depends on its latitude (cells are a fixed step in degrees; nearer the pole they are narrower), so
# each row of the grid has its own km² per cell (`compare.cell_km2`). The area of a class is the sum over its cells.

# %%
A = C.areas(cls, K.N, g)
for i in np.argsort(-A):
    if A[i] > 0:
        print(f"{K.NAMES[i]:<20} {A[i]:>12,.0f} km²")

# %% [markdown]
# ### Step 5 · The page
# `classes.picture` gives every class its colour; `compare.Stage` is the page (title, borders and district lines,
# names, scale bar, north arrow, locator map, credits); `compare.single` puts the map on it with a panel beside.

# %%
st = C.Stage(where, g, theme=THEME, scale=0.5, title=f"{P['label']}: land cover {y}", subtitle="Built step by step in the notebook.",
             credits=[sources.credit(P["source"], [y], r["route"])], author=AUTHOR.strip() or None)


def panel(fr, info):
    explore.class_bars(fr, info["rects"]["chart"], A, title=f"AREA OF EACH CLASS, {y}")
    C.key(fr, info["rects"]["key"], [(K.COLOURS[i], K.NAMES[i]) for i in range(K.N) if A[i] > 0], cols=2, size=17, gap=26)


p = C.single(st, C.Layer(K.picture(cls), str(y)), OUT / "step_by_step.png", panel=panel)
nb.show(p)

# %% [markdown]
# ## [RUN] 5 · Other looks of this map
# The same map in other themes (only `theme=` changes). These pictures come from the gallery; any look can be made
# here by changing `THEME` in the settings cell.

# %%
from IPython.display import HTML, display

SITE = "https://shammun.github.io/gis-map-tutorials/media/explore"
looks = [P["theme"]] + list(explore.VARIANTS.get(PRESET, ()))
if nb.in_notebook():
    display(HTML("".join(f'<figure style="display:inline-block;width:31%;margin:4px"><img src="{SITE}/landcover_{PRESET}{"" if t == P["theme"] else "_" + t}_800.jpg" '
                         f'style="width:100%" alt="{t}"><figcaption>{t}</figcaption></figure>' for t in looks)))
else:
    print("looks:", looks)

# %% [markdown]
# ## [RUN] 6 · Make the video for any combination
# A single year is a still map. For a film, compare years (notebook 32 explains it). This cell prints the code and
# the command for a slider film of this place; set `MAKE_FILM = True` to make it here (a few minutes in quick size).

# %%
MAKE_FILM = False  #@param {type:"boolean"}
film_args = dict(country=P["country"], source=P["source"], years="2017,latest", kind="change", theme=THEME, outputs=("slider",), fast=not FULL_SIZE)
print(explore.code(**film_args))
print(f'python -m gismaps.landcover change --country "{P["country"]}" --source {P["source"]} --years 2017,latest --theme {THEME} --outputs slider')
if MAKE_FILM:
    nbtools.show(explore.make(route=USE, out_dir=OUT, **film_args))

# %% [markdown]
# ## [RUN] 7 · Check the outputs

# %%
checks = [(f"{k} written", made.get(k) is not None and os.path.exists(made[k])) for k in OUTPUTS]
checks.append(("record (JSON) written", os.path.exists(made["json"])))
checks.append(("areas add up to the mapped area (within 1 %)", abs(sum(N["areas_km2"][str(y)].values()) - N["mapped_km2"]) <= 0.01 * N["mapped_km2"] + 1))
nb.verify(checks)

# %% [markdown]
# ## [RUN] 8 · Download (Google Colab)

# %%
if nb.in_colab():
    nb.download(OUT, "landcover_outputs.zip")
