# %% [markdown]
# # A flood before and after · make your own
#
# The workshop of the flood before/after explorer. Pick a flood from the open databases (GDACS, the DFO Flood
# Observatory, Copernicus EMS; through `gismaps.sar.events`) or give a place and two date windows; choose radar
# (Sentinel-1, sees through cloud) or optical (Sentinel-2, true or false colour); choose the look. **Runtime ▸ Run
# all** prints the Python code and the command line, runs them and shows the slider film, the slider poster and the
# side-by-side poster with the flooded area per district. Maps created by Shammunul Islam.

# %% [markdown]
# ## [CHANGE] 1 · Which flood
# * `PICK`: `database` (choose from the event list printed by cell 2) or `dates` (your own place and windows).
# * `COUNTRY`, `YEARS`: for the event list. `EVENT`: an id from that list, `newest` (the newest listed), or several
#   ids separated by commas (one map each).
# * `WHERE`, `REGION`, `LAT_LON`, `RADIUS_KM`, `BOX`: the place (for `dates`; for an event they narrow its area).
# * `BEFORE`, `AFTER`: date windows "YYYY-MM-DD:YYYY-MM-DD". Before: a calm month or two before the flood. After: the
#   days of the flood (the satellites pass every 5 to 12 days, so give at least a week).

# %%
PICK = "dates"  #@param ["dates", "database"]
COUNTRY = "Bangladesh"  #@param {type:"string"}
YEARS = "2024"  #@param {type:"string"}
EVENT = "newest"  #@param {type:"string"}
WHERE = "region"  #@param ["region", "point", "box"]
REGION = "Feni"  #@param {type:"string"}
LAT_LON = "23.01, 91.40"  #@param {type:"string"}
RADIUS_KM = 30  #@param {type:"slider", min:2, max:400, step:1}
BOX = "90.70, 22.55, 91.80, 23.45"  #@param {type:"string"}
BEFORE = "2024-06-20:2024-08-15"  #@param {type:"string"}
AFTER = "2024-08-22:2024-09-02"  #@param {type:"string"}

# %% [markdown]
# ## [CHANGE] 2 · How the flood is found
# * `METHOD`: `s1` (radar: change detection with an Otsu threshold, permanent-water and terrain masks) or `s2`
#   (optical: clearest dates, cloud mask, water index).
# * `WATER_INDEX` (s2): `mndwi` (green vs short-wave infrared, Xu 2006: best in towns and muddy water) or `ndwi`
#   (green vs near infrared, McFeeters 1996). `TARGET` (s2): `water` (new standing water) or `mud` (the scar a flash
#   flood leaves in a dry valley). `VIEW` (s2): `true` or `false` colour.
# * `CHANGE_DB` (s1): how much darker after than before counts as change (−3 dB = half the power comes back).
# * `PROJECT_ID`: Earth Engine for the radar route (optional; `"your-gcp-project"` = no key, the Planetary Computer).

# %%
METHOD = "s1"  #@param ["s1", "s2"]
WATER_INDEX = "mndwi"  #@param ["mndwi", "ndwi"]
TARGET = "water"  #@param ["water", "mud"]
VIEW = "true"  #@param ["true", "false"]
CHANGE_DB = -3.0  #@param {type:"slider", min:-10, max:-1, step:0.5}
PROJECT_ID = "your-gcp-project"  #@param {type:"string"}

# %% [markdown]
# ## [CHANGE] 3 · How it looks, and what to make

# %%
THEME = "nordic_light"  #@param ["nordic_light", "classic_dark", "paper_atlas", "sand_terracotta", "ocean_deep", "pastel_morning", "night_satellite", "blueprint", "mono_newspaper", "tropical", "ink_wash", "chalkboard", "risograph"]
BACKGROUND = "theme"  #@param ["theme", "flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"]
ORIENTATION = "landscape"  #@param ["landscape", "portrait"]
DIVIDER = "vertical"  #@param ["vertical", "diagonal"]
MAKE_FILM = True  #@param {type:"boolean"}
MAKE_SLIDER_POSTER = True  #@param {type:"boolean"}
MAKE_SIDE_BY_SIDE = True  #@param {type:"boolean"}
MAKE_PAGE = False  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

from gismaps import nb
from gismaps.floodchange import explore

SITE = "https://shammun.github.io/gis-map-tutorials/media/explore"
if nb.in_notebook():
    from IPython.display import HTML, display

    display(HTML("".join(f'<figure style="display:inline-block;width:23%;margin:3px"><img src="{SITE}/floodchange_sylhet_2022{"" if t == "classic_dark" else "_" + t}_800.jpg" '
                         f'style="width:100%" alt="{t}"><figcaption style="font-size:13px">{t}</figcaption></figure>'
                         for t in ["classic_dark"] + list(explore.VARIANTS["sylhet_2022"]))))

# %% [markdown]
# ## [RUN] 4 · The flood databases (for `PICK = "database"`)
# Asked now, so the newest events are there. Dead and displaced are early reports, for ranking only.

# %%
import os

from gismaps.compare import nbtools

nbtools.settings_from_env(globals())
OUT = nb.out_dir()
events = []
if PICK == "database":
    from gismaps.sar import catalogue

    events = catalogue.events(country=COUNTRY.strip(), years=YEARS.strip())
    print(catalogue.table(events, most=30))
    nb.stop_unless(bool(events), f"no flood listed for {COUNTRY} in {YEARS}: widen YEARS, or use PICK = 'dates'")

# %% [markdown]
# ## [RUN] 5 · Check the choices, print the code, make it

# %%
GEE_READY = nbtools.start_earth_engine(PROJECT_ID) if METHOD == "s1" else False
outs = tuple(k for k, on in (("slider", MAKE_FILM), ("slider_poster", MAKE_SLIDER_POSTER), ("pair", MAKE_SIDE_BY_SIDE), ("page", MAKE_PAGE)) if on) or ("slider_poster",)
base = dict(method=METHOD, theme=THEME, background=None if BACKGROUND == "theme" else BACKGROUND, orientation=ORIENTATION, divider=DIVIDER, outputs=outs,
            fast=not FULL_SIZE, author=AUTHOR.strip() or None)
if METHOD == "s2":
    base.update(view=VIEW, water_index=WATER_INDEX, target=TARGET)
else:
    base["change_db"] = float(CHANGE_DB)
place = {}
try:
    if WHERE == "region" and REGION.strip():
        place = dict(country=COUNTRY.strip(), region=REGION.strip())
    elif WHERE == "point":
        la, lo = (float(v) for v in LAT_LON.split(","))
        place = dict(lat=la, lon=lo, radius_km=float(RADIUS_KM))
    elif WHERE == "box":
        place = dict(box=tuple(float(v) for v in BOX.split(",")), country=COUNTRY.strip() or None)
except ValueError as e:
    raise ValueError(f"STOP - check the place: {e}") from None
runs = []
if PICK == "database":
    ids = [events[-1]["id"]] if EVENT.strip() in ("", "newest") else [s.strip() for s in EVENT.split(",") if s.strip()]
    runs = [dict(base, event=i, **({} if WHERE != "region" else place)) for i in ids]
else:
    nb.stop_unless(":" in BEFORE and ":" in AFTER, "BEFORE and AFTER must be windows such as '2024-06-20:2024-08-15'")
    runs = [dict(base, before=BEFORE.strip(), after=AFTER.strip(), **place)]
made = None
for ch in runs:
    print("Python:\n" + explore.code(**ch))
    print("\nCommand line:\n" + explore.cli(**ch) + "\n")
    made = explore.make(route="auto" if GEE_READY else "stac", out_dir=OUT, **ch)
    N = made["numbers"]
    print(f"\nDATA USED: before {', '.join(N['before_dates'])}; after {N['after_date']}; {N['flooded_km2']:,.1f} km² found")
    nbtools.show(made)

# %% [markdown]
# ## [CHANGE] 5b · Up to three looks at once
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
for m in nbtools.make_styles(explore.make, styles, **dict(runs[0], outputs=("slider_poster", "pair") + (("slider",) if MAKE_VIDEO else ())),
                             route="auto" if GEE_READY else "stac", out_dir=OUT):
    nbtools.show(m)

# %% [markdown]
# ## [RUN] 6 · Worked examples: change this → get that
# 1. **Optical instead of radar:** `METHOD = "s2"` → true-colour pictures, the clearest date of each window, water by
#    MNDWI (if the after window is cloudy, the map says how much was seen).
# 2. **False colour:** `METHOD = "s2"`, `VIEW = "false"` → short-wave infrared, near infrared and red: water black,
#    wet ground dark, plants bright green; the flood stands out even in muddy water.
# 3. **A flash flood in a desert valley:** the Derna preset: `WHERE = "box"`, `BOX = "22.56, 32.70, 22.70, 32.79"`,
#    `COUNTRY = "Libya"`, `BEFORE = "2023-08-20:2023-09-09"`, `AFTER = "2023-09-12:2023-09-30"`, `METHOD = "s2"`,
#    `TARGET = "mud"` → the scar along the wadi.

# %%
RUN_EXAMPLES = False  #@param {type:"boolean"}
examples = [dict(country="Bangladesh", region="Feni", before="2024-06-20:2024-08-15", after="2024-08-22:2024-09-02", method="s2", outputs=("pair",)),
            dict(country="Bangladesh", region="Feni", before="2024-06-20:2024-08-15", after="2024-08-22:2024-09-02", method="s2", view="false", outputs=("slider_poster",)),
            dict(box=(22.56, 32.70, 22.70, 32.79), country="Libya", before="2023-08-20:2023-09-09", after="2023-09-12:2023-09-30", method="s2", target="mud",
                 outputs=("pair",))]
for ex in examples:
    print(explore.cli(**ex))
    if RUN_EXAMPLES:
        nbtools.show(explore.make(out_dir=OUT, **ex))

# %% [markdown]
# ## [RUN] 7 · Make the video for any combination
# The film is the output `slider`: the line starts at the right edge (all before), sweeps slowly left (all after),
# back, and stops in the middle. Any of the choices above with `MAKE_FILM = True`; or this call:

# %%
film = dict(runs[0], outputs=("slider",), theme="paper_atlas")
print(explore.code(**film))
print(explore.cli(**film))

# %% [markdown]
# ## [RUN] 8 · Check the outputs, and download them

# %%
key = {"slider": "video"}
checks = [(f"{k} written", made.get(key.get(k, k)) is not None and os.path.exists(made[key.get(k, k)])) for k in outs]
checks.append(("record written", os.path.exists(made["json"])))
nb.verify(checks)
if nb.in_colab():
    nb.download(OUT, "my_flood_before_after.zip")
