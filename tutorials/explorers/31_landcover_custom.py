# %% [markdown]
# # Land cover · make your own
#
# The workshop of the land-cover explorer. The form below starts from the gallery's default (Bangladesh, the newest
# Esri year, the paper atlas look). Change any value, then **Runtime ▸ Run all**: the notebook checks your choices,
# prints the Python code and the command line that make your map, runs them and shows the result. Every option has
# a line on what it changes. Maps created by Shammunul Islam (change `AUTHOR` for your own name).
#
# Need a change over the years (a slider film, small multiples)? The twin workshop is **32_landcover_change_custom**.

# %% [markdown]
# ## [CHANGE] 1 · Where
# * `WHERE`: `country` (a whole country), `region` (a state, province, division or district of a country), `point`
#   (a point and a radius) or `box` (west, south, east, north in degrees).
# * `COUNTRY` / `REGION`: names as in geoBoundaries ("Bangladesh", "Khulna"; "Kenya", "Nakuru"). Accents do not matter.
# * `LAT_LON` + `RADIUS_KM`: e.g. "23.81, 90.41" and 25 (1 to 400 km). `BOX`: "90.2, 23.6, 90.6, 24.0".
# What changes: the map box, the outline inside which areas are counted, the district lines and names drawn.

# %%
WHERE = "country"  #@param ["country", "region", "point", "box"]
COUNTRY = "Bangladesh"  #@param {type:"string"}
REGION = "Khulna"  #@param {type:"string"}
LAT_LON = "23.81, 90.41"  #@param {type:"string"}
RADIUS_KM = 25  #@param {type:"slider", min:1, max:400, step:1}
BOX = "90.2, 23.6, 90.6, 24.0"  #@param {type:"string"}

# %% [markdown]
# ## [CHANGE] 2 · Which map
# * `SOURCE`: `esri` (10 m, 2017 to the newest; the newest years need Earth Engine), `worldcover` (10 m, 2020 and
#   2021), `dynamicworld` (10 m, Earth Engine), `modis` (500 m, 2001 on, Earth Engine), `cci` (300 m, 1992-2020).
#   What changes: the detail, the years on offer, the class definitions (see notebook 31).
# * `YEAR`: `latest` (the newest the product has, asked now) or a year such as `2021`.
# * `PROJECT_ID`: your Google Cloud project for Earth Engine (`"your-gcp-project"` = no Earth Engine; guide in notebook 31).

# %%
SOURCE = "esri"  #@param ["esri", "worldcover", "dynamicworld", "modis", "cci"]
YEAR = "latest"  #@param {type:"string"}
PROJECT_ID = "your-gcp-project"  #@param {type:"string"}

# %% [markdown]
# ## [CHANGE] 3 · How it looks, and what to make
# * `THEME`: the look of the page; `BACKGROUND`: replace its ground (`theme` = as the theme has it); `ORIENTATION`:
#   `landscape` (16:9) or `portrait` (9:16, a phone).
# * `MAKE_POSTER`, `MAKE_PAGE`: the poster (PNG) and the interactive page. `FULL_SIZE`: 3840 × 2160 instead of a quick 960 × 540.
# * `AUTHOR`: the name in "Map created by ..."; empty = no such line.
#
# **The looks** (the same map in each; pictures from the gallery):

# %%
THEME = "paper_atlas"  #@param ["paper_atlas", "classic_dark", "nordic_light", "pastel_morning", "sand_terracotta", "ocean_deep", "blueprint", "night_satellite", "mono_newspaper", "tropical", "ink_wash", "chalkboard", "risograph"]
BACKGROUND = "theme"  #@param ["theme", "flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"]
ORIENTATION = "landscape"  #@param ["landscape", "portrait"]
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_PAGE = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

from gismaps import nb
from gismaps.landcover import explore

SITE = "https://shammun.github.io/gis-map-tutorials/media/explore"
if nb.in_notebook():
    from IPython.display import HTML, display

    display(HTML("".join(f'<figure style="display:inline-block;width:23%;margin:3px"><img src="{SITE}/landcover_bangladesh{"" if t == "paper_atlas" else "_" + t}_800.jpg" '
                         f'style="width:100%" alt="{t}"><figcaption style="font-size:13px">{t}</figcaption></figure>'
                         for t in ["paper_atlas"] + list(explore.VARIANTS["bangladesh"]))))

# %% [markdown]
# ## [RUN] 4 · Check the choices, print the code, make the map
# Invalid choices stop here with a plain message (nothing is downloaded before).

# %%
import os

from gismaps.compare import nbtools
from gismaps.landcover import sources

nbtools.settings_from_env(globals())
OUT = nb.out_dir()
choice = dict(kind="map", source=SOURCE, years=YEAR.strip() or "latest", theme=THEME, orientation=ORIENTATION,
              background=None if BACKGROUND == "theme" else BACKGROUND, outputs=tuple(k for k, on in (("poster", MAKE_POSTER), ("page", MAKE_PAGE)) if on) or ("poster",),
              fast=not FULL_SIZE, author=AUTHOR.strip() or None)
try:
    if WHERE == "country":
        nb.stop_unless(bool(COUNTRY.strip()), "write a country in COUNTRY")
        choice["country"] = COUNTRY.strip()
    elif WHERE == "region":
        nb.stop_unless(bool(COUNTRY.strip() and REGION.strip()), "write a country in COUNTRY and a region in REGION")
        choice.update(country=COUNTRY.strip(), region=REGION.strip())
    elif WHERE == "point":
        la, lo = (float(v) for v in LAT_LON.split(","))
        nb.stop_unless(-85 <= la <= 85 and -180 <= lo <= 360, "LAT_LON must be 'latitude, longitude', e.g. '23.81, 90.41'")
        choice.update(lat=la, lon=lo, radius_km=float(RADIUS_KM))
    else:
        b = tuple(float(v) for v in BOX.split(","))
        nb.stop_unless(len(b) == 4 and b[0] < b[2] and b[1] < b[3], "BOX must be 'west, south, east, north' with west < east and south < north")
        choice["box"] = b
except ValueError as e:
    raise ValueError(f"STOP - check the place: {e}") from None
nb.stop_unless(YEAR.strip() in ("", "latest") or YEAR.strip().isdigit(), "YEAR must be 'latest' or a year such as 2021")
if YEAR.strip().isdigit():
    choice["years"] = int(YEAR)
GEE_READY = nbtools.start_earth_engine(PROJECT_ID)
if SOURCE in ("dynamicworld", "modis") and not GEE_READY:
    nbtools.banner("stop", f"{sources.SOURCES[SOURCE]['title']} needs Earth Engine", "Set PROJECT_ID, or choose SOURCE = esri, worldcover or cci (no key).")
    raise SystemExit("STOP - this product needs Earth Engine")
print("Python:\n" + explore.code(**choice))
print("\nCommand line:\n" + explore.cli(**choice))
made = explore.make(route="auto" if GEE_READY else "stac", out_dir=OUT, **choice)
print("\nDATA USED:", made["numbers"]["data_versions"])
nbtools.show(made)

# %% [markdown]
# ## [CHANGE] 4b · Up to three looks at once
# The same map in up to three looks (themes). All looks are printed below with a small picture of each (ground,
# sea and land, data colours, accent). Put up to three names into `styles` (or `"default"` for the gallery's own look)
# and run: each look is made with the place and choices above. `MAKE_VIDEO = True` also makes the slider film (first year against the newest) of each look.

# %%
from gismaps.compare import nbtools

print("LOOKS:", ", ".join(["default"] + nbtools.looks()))
nb.show(nbtools.looks_sheet(OUT / "looks.png"))
styles = ["paper_atlas", "ocean_deep", "risograph"]   # pick up to 3 from LOOKS (printed above), or "default"
MAKE_VIDEO = False  #@param {type:"boolean"}
nbtools.settings_from_env(globals())
for m in nbtools.make_styles(explore.make, styles, **dict(choice, outputs=("poster",)), route="auto" if GEE_READY else "stac", out_dir=OUT):
    nbtools.show(m)
if MAKE_VIDEO:
    for m in nbtools.make_styles(explore.make, styles, **dict(choice, kind="change", years="2017,latest" if SOURCE == "esri" else "all", outputs=("slider",)),
                                 route="auto" if GEE_READY else "stac", out_dir=OUT):
        nbtools.show(m)

# %% [markdown]
# ## [RUN] 5 · Three worked examples: change this → get that
# Set `RUN_EXAMPLES = True` to make them (each a minute or two in quick size).
# 1. **A city instead of a country:** `WHERE = "point"`, `LAT_LON = "-1.29, 36.82"`, `RADIUS_KM = 30` → Nairobi
#    and its surroundings at a much finer grid (a few tens of metres).
# 2. **Another product:** `SOURCE = "worldcover"`, `YEAR = "2021"` → the same place in ESA WorldCover's classes
#    (mangroves and wetlands are separate there; they show as Trees and Flooded vegetation here).
# 3. **A dark phone poster:** `THEME = "night_satellite"`, `ORIENTATION = "portrait"`.

# %%
RUN_EXAMPLES = False  #@param {type:"boolean"}
examples = [dict(kind="map", lat=-1.29, lon=36.82, radius_km=30, source="esri", outputs=("poster",)),
            dict(kind="map", country="Bangladesh", region="Khulna", source="worldcover", years=2021, outputs=("poster",)),
            dict(kind="map", country="Bangladesh", theme="night_satellite", orientation="portrait", outputs=("poster",))]
for ex in examples:
    print(explore.cli(**ex))
    if RUN_EXAMPLES:
        nbtools.show(explore.make(route="auto" if GEE_READY else "stac", out_dir=OUT, **ex))

# %% [markdown]
# ## [RUN] 6 · Make the video for any combination
# A film needs two or more years: the same place through the years with the slider (notebook 32 explains it).

# %%
film = dict(choice, kind="change", years="2017,latest" if SOURCE == "esri" else "all", outputs=("slider",))
film.pop("theme", None)
print(explore.code(**film))
print(explore.cli(**film))

# %% [markdown]
# ## [RUN] 7 · Check the outputs, and download them

# %%
checks = [(f"{k} written", made.get(k) is not None and os.path.exists(made[k])) for k in choice["outputs"]]
checks.append(("record written", os.path.exists(made["json"])))
nb.verify(checks)
if nb.in_colab():
    nb.download(OUT, "my_landcover.zip")
