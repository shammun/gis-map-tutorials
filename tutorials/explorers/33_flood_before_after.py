# %% [markdown]
# # A flood before and after · slider film and side-by-side maps from Sentinel-1 and Sentinel-2
#
# Two pictures of the same place, one from before a flood and one from after it, tell what the water did. This
# notebook makes them comparable (same grid, same colours), finds the flood with a proper method, and shows it two
# ways: a **slider** (one map, a line sweeping across it, before on its left and after on its right) and a **static
# poster** with before, after and the flood extent side by side and the flooded area per district.
#
# **Two satellites, two methods**
#
# | | Sentinel-1 (radar), `method="s1"` | Sentinel-2 (optical), `method="s2"` |
# |---|---|---|
# | sees | through cloud, day and night | colours like a camera; blocked by cloud |
# | water looks | black (smooth water sends the radar pulse away) | dark in the infrared: a water index finds it |
# | method | change detection (UN-SPIDER recommended practice): dark after (split-based Otsu threshold) AND ≥ 3 dB darker than before; permanent water (JRC Global Surface Water), steep slopes and high ground (Copernicus DEM) masked; small patches dropped | clearest date of each window; cloud mask from the scene classification; MNDWI = (green − SWIR1) / (green + SWIR1) > 0 (Xu 2006) on each date; new water = water after, not before, not permanent |
# | misses | water under trees and between buildings | anything under cloud; a flood that drained before the first clear day |
# | key needed | none (Planetary Computer) or Earth Engine | none |
#
# For a flash flood in a dry valley (Derna, 2023) the water is gone within hours; the optical method then maps the
# **scar** instead: cells that lost their plants (NDVI down) and became barer (bare soil index up, Rikimaru et al. 2002).
#
# Presets: `sylhet_2022` (radar, north-east Bangladesh, June 2022), `sindh_2022` (radar, Pakistan), `feni_2024`
# (radar, south-east Bangladesh), `derna_2023` (Sentinel-2, Libya), `valencia_2024` (Sentinel-2, Spain). The radar
# method is the one of explorer 13 (`gismaps.sar`); this notebook reuses it unchanged. The workshop with a form is
# **33_flood_before_after_custom**.
#
# **Credits.** Contains modified Copernicus Sentinel data (the years are printed on each map). Permanent water: JRC
# Global Surface Water, source EC JRC/Google (Pekel et al. 2016). Heights: Copernicus DEM © DLR e.V. 2010-2014 and
# © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA. Borders: Natural
# Earth; districts: geoBoundaries. Maps created by Shammunul Islam.

# %% [markdown]
# ## [CHANGE] 1 · Settings
# * `PRESET`: which flood. The dates and the place come with it.
# * `PROJECT_ID`, `ROUTE`: for the radar presets, Earth Engine is optional (see notebook 31 for the first-time guide).
# * `THEME`: the look (empty = the preset's own). `VIEW` (Sentinel-2): `true` colour or `false` colour (SWIR1, NIR,
#   red: water black, wet soil dark, plants green).
# * `MAKE_...`: the outputs. `FULL_SIZE`: off = quick, on = full (3840 × 2160 posters, 1920 × 1080 film).
# * `AUTHOR`: the name in "Map created by ..."; empty = no such line.

# %%
import os

PRESET = "sylhet_2022"  #@param ["sylhet_2022", "sindh_2022", "feni_2024", "derna_2023", "valencia_2024"]
PROJECT_ID = "your-gcp-project"  #@param {type:"string"}
ROUTE = "auto"  #@param ["auto", "stac", "gee"]
THEME = ""  #@param ["", "classic_dark", "nordic_light", "paper_atlas", "sand_terracotta", "ocean_deep", "pastel_morning", "night_satellite", "blueprint", "mono_newspaper", "tropical", "ink_wash", "chalkboard", "risograph"]
VIEW = "true"  #@param ["true", "false"]
MAKE_FILM = True  #@param {type:"boolean"}
MAKE_SLIDER_POSTER = True  #@param {type:"boolean"}
MAKE_SIDE_BY_SIDE = True  #@param {type:"boolean"}
MAKE_PAGE = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

from gismaps import nb
from gismaps.compare import nbtools
from gismaps.floodchange import explore

nbtools.settings_from_env(globals())
nb.stop_unless(PRESET in explore.PRESETS, f"PRESET must be one of {', '.join(explore.PRESETS)}")
P = explore.preset_choices(PRESET)
OUT = nb.out_dir()
OUTPUTS = tuple(k for k, on in (("slider", MAKE_FILM), ("slider_poster", MAKE_SLIDER_POSTER), ("pair", MAKE_SIDE_BY_SIDE), ("page", MAKE_PAGE)) if on) or ("slider_poster",)
print(P["label"], "| method", P["method"], "| before", P["before"], "| after", P["after"], "| outputs", OUTPUTS)

# %% [markdown]
# ## [RUN] 2 · Earth Engine (optional, radar presets only)

# %%
GEE_READY = nbtools.start_earth_engine(PROJECT_ID) if (ROUTE != "stac" and P["method"] == "s1") else False
USE = ROUTE if (GEE_READY or ROUTE == "stac") else "stac"

# %% [markdown]
# ## [RUN] 3 · Everything in one call

# %%
made = explore.make(preset=PRESET, theme=THEME or None, view=VIEW, route=USE, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT,
                    author=AUTHOR.strip() or None)
N = made["numbers"]
print(f"\nDATA USED: pictures before {', '.join(N['before_dates'])}; after {N['after_date']} | grid {N['cell_m']:g} m | route {N['route']}")
nbtools.show(made)

# %% [markdown]
# **How to read it.** Left of the line: before; right of the line: after (the chips give the dates). Orange is new
# water (or, for Derna, the scar of the flood); pale blue is water that was already there before; deep blue is
# permanent water. On the side-by-side poster, the third map shows only the classes over a pale copy of the picture
# before. The bars give the flooded km² per district and the share of the district that the satellite saw.

# %%
print(f"{made['numbers']['flooded_km2']:,.1f} km² on {N['after_date']} (of {N['seen_km2']:,.0f} km² seen on both dates)")
for r in N["detail"].get("districts", [])[:8]:
    print(f"  {r['name']:<24} {r['km2']:>9,.1f} km²  {100 * r['share']:>4.0f} % of the part seen")
import json

rec = json.loads(open(made["json"], encoding="utf-8").read())
print("\nMethod:")
for s in rec["method_steps"]:
    print(" -", s)
for f in rec.get("facts", []):
    print("\nReported at the time:", f["text"], "\n  source:", f["source"], f["url"])

# %% [markdown]
# ## [RUN] 4 · The optical method, one step at a time (Sentinel-2)
# The radar steps are explained cell by cell in notebook **13_sar_floods**. Here the Sentinel-2 route, on the
# Valencia preset (cached after the first run).
#
# ### Step 1 · The clearest picture of each window
# Every Sentinel-2 scene comes with a scene classification layer (SCL) that labels each pixel: vegetation, bare soil,
# water, cloud, cloud shadow, thin cirrus ... `s2.best_date` reads it on a coarse grid for each date and keeps the
# date with the largest clear share.

# %%
import numpy as np

from gismaps import compare as C
from gismaps.floodchange import s2
from gismaps.sar import s1 as S1

V = explore.preset_choices("valencia_2024")
where = C.locate(box=V["box"])
g = C.grid(where["box"], max_cells=1.2e6)
days_b = s2.search(g["box"], *V["before"])
days_a = s2.search(g["box"], *V["after"])
db = s2.best_date(days_b, g)
da = s2.best_date(days_a, g)
print("before:", db["date"], f"{100 * db['clear']:.0f} % clear | after:", da["date"], f"{100 * da['clear']:.0f} % clear")

# %% [markdown]
# ### Step 2 · Reflectance and the cloud mask
# The bands are read onto the grid (the overview just finer than the cells, averaged). Scenes of processing
# baseline 04.00 and later carry an offset of 1000 that is removed before dividing by 10 000. Cells whose SCL class
# is cloud, shadow, cirrus or no data are left out.

# %%
rb, ra = s2.read_date(db, g), s2.read_date(da, g)
print("clear on both dates:", f"{100 * (s2.clear(rb) & s2.clear(ra)).mean():.0f} % of the grid")
print("median reflectance after (B02, B03, B04, B08, B11):", [round(float(np.nanmedian(ra[b])), 3) for b in ("B02", "B03", "B04", "B08", "B11")])

# %% [markdown]
# ### Step 3 · The water index
# MNDWI = (green − SWIR1) / (green + SWIR1). Water reflects green light but almost no short-wave infrared, so it
# scores above 0; soil, plants and buildings score below. The histogram has two humps: land and water.

# %%
mi = s2.index(ra, "mndwi")
h, edges = np.histogram(mi[np.isfinite(mi)], bins=20, range=(-1, 1))
for k, v in enumerate(h):
    print(f"{edges[k]:+.1f} .. {edges[k + 1]:+.1f} {'#' * int(60 * v / h.max())}")

# %% [markdown]
# ### Step 4 · New water
# Water after AND not water before AND not permanent water (JRC Global Surface Water: water in at least 10 months of
# the year) AND clear on both dates; patches of fewer than 8 cells are dropped. `kept` counts the cells after each step.

# %%
perm = np.nan_to_num(S1.surface_water(g, "seasonality"), nan=0) >= 10
det = s2.detect(rb, ra, perm, "mndwi", 0.0, 8)
print(det["kept"])
print(f"new water: {C.areas(det['flood'].astype(int), 2, g)[1]:,.1f} km²")

# %% [markdown]
# ### Step 5 · The same colours on both dates
# `s2.stretch` takes the 2nd and 98th percentile of all clear cells of both dates together, so the two pictures are
# stretched the same way and a change of colour is a change on the ground.

# %%
look = s2.stretch([rb, ra])
st = C.Stage(where, g, theme="nordic_light", scale=0.5, title="Valencia, step by step", subtitle="Sentinel-2, true colour",
             credits=[s2.CREDIT.format(years="2024"), explore.GSW_CREDIT], author=AUTHOR.strip() or None)
after = look(ra)
C.paint(after, det["flood"], explore.colours("nordic_light")["flood"], 0.6)
nb.show(C.slider_poster(st, C.Layer(look(rb), f"Before · {db['date']}"), C.Layer(after, f"After · {da['date']}"), OUT / "step_s2_slider.png"))

# %% [markdown]
# ## [RUN] 5 · Other looks of this map

# %%
from IPython.display import HTML, display

SITE = "https://shammun.github.io/gis-map-tutorials/media/explore"
looks = [P["theme"]] + list(explore.VARIANTS.get(PRESET, ()))
if nb.in_notebook():
    display(HTML("".join(f'<figure style="display:inline-block;width:31%;margin:4px"><img src="{SITE}/floodchange_{PRESET}{"" if t == P["theme"] else "_" + t}_800.jpg" '
                         f'style="width:100%" alt="{t}"><figcaption>{t}</figcaption></figure>' for t in looks)))
print("looks of this preset:", ", ".join(looks))

# %% [markdown]
# ## [RUN] 6 · Make the video for any combination
# Any place, dates, method and look: change the values and set `RUN_IT = True`. The command line does the same.

# %%
RUN_IT = False  #@param {type:"boolean"}
combo = dict(lat=39.42, lon=-0.42, radius_km=10, method="s2", before="2024-10-05:2024-10-28", after="2024-10-30:2024-11-12", view="false",
             theme="classic_dark", divider="diagonal", outputs=("slider",), fast=True)
print("from gismaps.floodchange import explore\nmade = explore.make(" + ", ".join(f"{k}={v!r}" for k, v in combo.items()) + ")")
print("python -m gismaps.floodchange --lat 39.42 --lon -0.42 --radius-km 10 --method s2 --before 2024-10-05:2024-10-28 --after 2024-10-30:2024-11-12 "
      "--view false --theme classic_dark --divider diagonal --outputs slider")
if RUN_IT:
    nbtools.show(explore.make(out_dir=OUT, **combo))

# %% [markdown]
# ## [RUN] 7 · Check the outputs

# %%
checks = [(f"{k} written", made.get({"slider": "video"}.get(k, k)) is not None) for k in OUTPUTS]
checks.append(("record (JSON) written", os.path.exists(made["json"])))
checks.append(("flooded area not larger than the area seen", N["flooded_km2"] <= N["seen_km2"] + 1e-6))
nb.verify(checks)

# %% [markdown]
# ## [RUN] 8 · Download (Google Colab)

# %%
if nb.in_colab():
    nb.download(OUT, "flood_before_after_outputs.zip")
