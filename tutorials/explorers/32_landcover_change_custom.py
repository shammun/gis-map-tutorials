# %% [markdown]
# # Land cover change · make your own slider film and before/after maps
#
# The workshop of the change explorer. The form starts from the gallery's default (Dhaka, Esri 10 m, 2017 to the
# newest year). Change any value, then **Runtime ▸ Run all**: the notebook checks your choices, prints the Python code
# and the command line, runs them and shows the film, the slider poster, the side-by-side poster and the small
# multiples. Maps created by Shammunul Islam (change `AUTHOR` for your own name).

# %% [markdown]
# ## [CHANGE] 1 · Where
# * `WHERE`: `region` (a state, province, district), `point` (a point and a radius), `box`, or `country`.
# * Smaller places get finer cells: a city at 20-50 m, a country at several hundred metres.
# What changes: the map box, the outline inside which areas are counted, the lines and names drawn.

# %%
WHERE = "box"  #@param ["box", "point", "region", "country"]
COUNTRY = "Bangladesh"  #@param {type:"string"}
REGION = "Dhaka"  #@param {type:"string"}
LAT_LON = "23.78, 90.40"  #@param {type:"string"}
RADIUS_KM = 20  #@param {type:"slider", min:1, max:400, step:1}
BOX = "90.25, 23.62, 90.62, 23.98"  #@param {type:"string"}

# %% [markdown]
# ## [CHANGE] 2 · Which maps and which years
# * `SOURCE`: `esri` (10 m, 2017 on), `dynamicworld` (10 m, 2016 on, Earth Engine), `modis` (500 m, 2001 on, Earth
#   Engine), `cci` (300 m, 1992-2020, no key), `worldcover` (2020 and 2021 only: two versions of the method, so their
#   difference is partly the method, not the ground).
# * `YEARS`: `2017-latest` (every year), `2017,latest` (first and last only: a two-picture slider), `2001-latest/3`
#   (every third year), `2018,2021,2024`. What changes: the number of steps of the slider film and of small maps.
# * `FOCUS`: the class whose change is the big number (`auto` = the class that changed most).
# * `PROJECT_ID`: your Google Cloud project for Earth Engine (`"your-gcp-project"` = no Earth Engine).

# %%
SOURCE = "esri"  #@param ["esri", "dynamicworld", "modis", "cci", "worldcover"]
YEARS = "2017-latest"  #@param {type:"string"}
FOCUS = "Built-up"  #@param ["auto", "Built-up", "Crops", "Trees", "Water", "Shrub and grass", "Flooded vegetation", "Bare ground", "Snow and ice"]
PROJECT_ID = "your-gcp-project"  #@param {type:"string"}

# %% [markdown]
# ## [CHANGE] 3 · How it looks, and what to make
# * `THEME`, `BACKGROUND`, `ORIENTATION`: the look (the gallery below shows the looks of the Dhaka map).
# * `DIVIDER`: the slider line, `vertical` or `diagonal` (leaning 12°).
# * `MAKE_...`: the film (+ GIF), the slider poster, the side-by-side poster, the small multiples, the time-lapse film
#   (`view="timelapse"`: one large map, each year in turn, the changed cells flash then settle), the web page.
# * `FULL_SIZE`: 1920 × 1080 film and 3840 × 2160 posters instead of the quick 960 × 540 ones (several times slower).

# %%
THEME = "nordic_light"  #@param ["nordic_light", "paper_atlas", "classic_dark", "sand_terracotta", "ocean_deep", "night_satellite", "pastel_morning", "blueprint", "mono_newspaper", "tropical", "ink_wash", "chalkboard", "risograph"]
BACKGROUND = "theme"  #@param ["theme", "flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"]
ORIENTATION = "landscape"  #@param ["landscape", "portrait"]
DIVIDER = "vertical"  #@param ["vertical", "diagonal"]
MAKE_FILM = True  #@param {type:"boolean"}
MAKE_SLIDER_POSTER = True  #@param {type:"boolean"}
MAKE_SIDE_BY_SIDE = True  #@param {type:"boolean"}
MAKE_SMALL_MULTIPLES = True  #@param {type:"boolean"}
MAKE_TIMELAPSE = True  #@param {type:"boolean"}
MAKE_PAGE = False  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

from gismaps import nb
from gismaps.landcover import explore

SITE = "https://shammun.github.io/gis-map-tutorials/media/explore"
if nb.in_notebook():
    from IPython.display import HTML, display

    display(HTML("".join(f'<figure style="display:inline-block;width:23%;margin:3px"><img src="{SITE}/landcover_dhaka{"" if t == "nordic_light" else "_" + t}_800.jpg" '
                         f'style="width:100%" alt="{t}"><figcaption style="font-size:13px">{t}</figcaption></figure>'
                         for t in ["nordic_light"] + list(explore.VARIANTS["dhaka"]))))

# %% [markdown]
# ## [RUN] 4 · Check the choices, print the code, make it

# %%
import os

from gismaps.compare import nbtools
from gismaps.landcover import sources

nbtools.settings_from_env(globals())
OUT = nb.out_dir()
outs = tuple(k for k, on in (("slider", MAKE_FILM), ("slider_poster", MAKE_SLIDER_POSTER), ("pair", MAKE_SIDE_BY_SIDE), ("multiples", MAKE_SMALL_MULTIPLES),
                             ("timelapse", MAKE_TIMELAPSE), ("page", MAKE_PAGE)) if on) or ("slider_poster",)
choice = dict(kind="change", source=SOURCE, years=YEARS.strip(), focus=None if FOCUS == "auto" else FOCUS, theme=THEME, orientation=ORIENTATION, divider=DIVIDER,
              background=None if BACKGROUND == "theme" else BACKGROUND, outputs=outs, fast=not FULL_SIZE, author=AUTHOR.strip() or None)
nb.stop_unless(any(ch in YEARS for ch in "-,") or YEARS.strip() == "all", "YEARS must name two or more years, e.g. '2017-latest' or '2017,latest'")
try:
    if WHERE == "country":
        choice["country"] = COUNTRY.strip()
    elif WHERE == "region":
        nb.stop_unless(bool(COUNTRY.strip() and REGION.strip()), "write a country in COUNTRY and a region in REGION")
        choice.update(country=COUNTRY.strip(), region=REGION.strip())
    elif WHERE == "point":
        la, lo = (float(v) for v in LAT_LON.split(","))
        choice.update(lat=la, lon=lo, radius_km=float(RADIUS_KM))
    else:
        b = tuple(float(v) for v in BOX.split(","))
        nb.stop_unless(len(b) == 4 and b[0] < b[2] and b[1] < b[3], "BOX must be 'west, south, east, north'")
        choice["box"] = b
except ValueError as e:
    raise ValueError(f"STOP - check the place: {e}") from None
GEE_READY = nbtools.start_earth_engine(PROJECT_ID)
if SOURCE in ("dynamicworld", "modis") and not GEE_READY:
    nbtools.banner("stop", f"{sources.SOURCES[SOURCE]['title']} needs Earth Engine", "Set PROJECT_ID, or choose SOURCE = esri or cci (no key).")
    raise SystemExit("STOP - this product needs Earth Engine")
print("Python:\n" + explore.code(**choice))
print("\nCommand line:\n" + explore.cli(**choice))
made = explore.make(route="auto" if GEE_READY else "stac", out_dir=OUT, **choice)
N = made["numbers"]
print("\nDATA USED:", N["data_versions"], ("| left out (incomplete): " + ", ".join(map(str, N["years_left_out"]))) if N.get("years_left_out") else "")
nbtools.show(made)

# %% [markdown]
# ## [CHANGE] 4b · Up to three looks at once
# The same map in up to three looks (themes). All looks are printed below with a small picture of each (ground,
# sea and land, data colours, accent). Put up to three names into `styles` (or `"default"` for the gallery's own look)
# and run: each look is made with the place and choices above. `MAKE_VIDEO = True` also makes the slider film of each look.

# %%
from gismaps.compare import nbtools

print("LOOKS:", ", ".join(["default"] + nbtools.looks()))
nb.show(nbtools.looks_sheet(OUT / "looks.png"))
styles = ["paper_atlas", "ocean_deep", "risograph"]   # pick up to 3 from LOOKS (printed above), or "default"
MAKE_VIDEO = False  #@param {type:"boolean"}
nbtools.settings_from_env(globals())
for m in nbtools.make_styles(explore.make, styles, **dict(choice, outputs=("slider_poster",) + (("slider",) if MAKE_VIDEO else ())),
                             route="auto" if GEE_READY else "stac", out_dir=OUT):
    nbtools.show(m)

# %% [markdown]
# ## [RUN] 5 · Worked examples: change this → get that
# 1. **Two pictures only:** `YEARS = "2017,latest"` → the film is the single slow sweep (right → left → right →
#    middle), about 12 s.
# 2. **A long series at coarse cells:** `SOURCE = "cci"`, `YEARS = "1992-2020/4"`, `WHERE = "region"`, `COUNTRY =
#    "Brazil"`, `REGION = "Rondônia"` → forest turning into pasture over three decades, 300 m cells, no key.
# 3. **A diagonal line on a dark map:** `THEME = "night_satellite"`, `DIVIDER = "diagonal"`.
# Set `RUN_EXAMPLES = True` to make them (quick size, posters only).

# %%
RUN_EXAMPLES = False  #@param {type:"boolean"}
examples = [dict(kind="change", box=(90.25, 23.62, 90.62, 23.98), country="Bangladesh", source="esri", years="2017,latest", outputs=("slider_poster",)),
            dict(kind="change", country="Brazil", region="Rondônia", source="cci", years="1992-2020/4", focus="Trees", outputs=("multiples",)),
            dict(kind="change", box=(90.25, 23.62, 90.62, 23.98), country="Bangladesh", source="esri", years="2017,latest", theme="night_satellite",
                 divider="diagonal", outputs=("slider_poster",))]
for ex in examples:
    print(explore.cli(**ex))
    if RUN_EXAMPLES:
        nbtools.show(explore.make(route="auto" if GEE_READY else "stac", out_dir=OUT, **ex))

# %% [markdown]
# ## [RUN] 6 · Make the video for any combination
# The film is the output `slider`. For any of the choices above set `MAKE_FILM = True` (the default) and run cell 4
# again; this cell prints the shortest call for a film of your place in another look.

# %%
film = dict(choice, outputs=("slider",), theme="paper_atlas")
print(explore.code(**film))
print(explore.cli(**film))

# %% [markdown]
# ## [RUN] 7 · Check the outputs, and download them

# %%
key = {"slider": "video"}
checks = [(f"{k} written", made.get(key.get(k, k)) is not None and os.path.exists(made[key.get(k, k)])) for k in outs]
checks.append(("two or more years compared", len(N["years"]) >= 2))
nb.verify(checks)
if nb.in_colab():
    nb.download(OUT, "my_landcover_change.zip")
