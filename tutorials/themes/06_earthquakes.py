# %% [markdown]
# # World in motion 6 · Earthquakes: half a century of ruptures, added up as light
#
# **The idea.** One earthquake is a dot. Fifty years of them, each adding the same small light, draw the edges of
# the plates without a single line being drawn: the brightness is how often the ground broke there. The largest
# earthquakes ring when they happen, the bars count every year, and the big year and the playhead of the bars are
# the same clock.
#
# **What you get.** A poster (PNG), a GIF and a video (MP4): any of them, ticked in the form.
#
# **Data (open, no key, no account).** The ANSS Comprehensive Earthquake Catalog (ComCat) of the U.S. Geological
# Survey (public domain). The world's earthquakes of magnitude 5.5 and above since 1960 ship with the repository as
# one small file; a lower magnitude for a country, or a circle round a point, is read from the USGS event service
# and cached.
#
# **Read this before you trust the picture.** A dot is far smaller than the fault that broke: the rupture of a
# magnitude 9 earthquake is hundreds of kilometres long. Every earthquake adds the same light whatever its size, so
# the map shows how often, not how much energy. The catalogue holds fewer moderate earthquakes in its early decades,
# when there were fewer instruments, and the last year is not complete.
#
# Steps: Settings → 1 a place on the map (optional) → 2 the choices → 3 make the map → 4 the numbers → check → download.

# %% [markdown]
# ## Settings
# Fill in the form (on Google Colab it is a form with lists and tick boxes; anywhere else, edit the values). The
# checks at the bottom of the cell **stop** the notebook with a plain message if a setting cannot work.
#
# * `PRESET`: a ready-made map. Set it to `none` to use your own choices below it.
# * `DATA`: `latest` (the default) makes the ready-made map up to the newest data on record when you run it (the
#   newest month of earthquakes, the newest year of sea ice or of the World Bank table); `recorded` makes it with the
#   years recorded on the site, for an exact copy of the pictures there. The data version used is printed under the
#   map and written in the JSON record.
# * `REGION`: `world`, a region from the list, or a country ("Japan", "Chile", "Turkey").
# * `POINT` (or a tap on the map of step 1) with `RADIUS_KM`: the earthquakes within that distance of the point.
# * `YEARS`: first and last year. `MIN_MAGNITUDE`: the smallest magnitude to draw (5.5 and above need no download;
#   for the whole world at least 4.5).
# * `BOUNDARIES`: `default` (country borders; the districts on a country map), `none`, `country`, `admin1`, `admin2`.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name when you
#   change the map; leave it empty for no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: the outputs. FAST (the default) draws 1280 × 720 px and a short clip at
#   12 frames a second: one to three minutes on free Colab. `FULL_SIZE` draws the poster at 3840 × 2160 px and the
#   video at 1920 × 1080 px, 30 frames a second.
#
# The same from a terminal, for any ready-made map:
# `python tutorials/themes/06_earthquakes.py --preset world_m6 --outputs poster,gif,video --full` (add `--data recorded` for the years recorded on the site)

# %%
import os
import sys

PRESET = "world_m6"  #@param ["world_m6", "japan", "sumatra", "none"]
DATA = "latest"  #@param ["latest", "recorded"]
REGION = "world"  #@param ["world", "pacific_rim", "asia", "south_asia", "southeast_asia", "east_asia", "middle_east", "europe", "africa", "north_america", "south_america", "oceania", "Japan", "Indonesia", "Chile", "Turkey", "Nepal", "Bangladesh", "Italy", "New Zealand"] {allow-input: true}
POINT = ""  #@param {type:"string"}
RADIUS_KM = 800  #@param {type:"slider", min:100, max:3000, step:100}
YEARS = "1973-latest"  #@param {type:"string"}
MIN_MAGNITUDE = 6.0  #@param {type:"slider", min:2.5, max:8, step:0.5}
BOUNDARIES = "default"  #@param ["default", "none", "country", "admin1", "admin2"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import pick                  # the map to tap, and the form set from outside

pick.settings_from_env(globals())                # (--preset NAME --outputs poster,gif,video --full, or GIS_THEME_SETTINGS)
TOPIC = "quakes"
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(PRESET == "none" or PRESET in themes.presets(TOPIC),
               f"PRESET = {PRESET!r}: choose none or one of {', '.join(themes.presets(TOPIC))}")
OUT = nb.out_dir(OUT_DIR)
nb.stop_unless(DATA in ("latest", "recorded"), f"DATA = {DATA!r}: choose latest or recorded")
print("ready-made map:", PRESET, "| data:", DATA, "| outputs:", ", ".join(OUTPUTS), "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · A place on the map (optional)
# Tap the map: the map shows the earthquakes within `RADIUS_KM` of that point (set `PRESET` to `none` to use it). On Google Colab the tap is sent to Python and the place is named under the map; then
# run the cells below again (Runtime ▸ Run after). Anywhere else, copy the "lat, lon" shown under the map into `POINT`.
# The map is a Leaflet map on OpenStreetMap tiles; the code loads it, you write no JavaScript.

# %%
pick.pick_on_map(start=(20.0, 110.0), zoom=3, prompt="Tap the map to choose a point.")

# %% [markdown]
# ## 2 · The choices
# A ready-made map is a named set of choices; with `PRESET = "none"` the choices are the values of the form.
# `themes.clean` fills in every choice you did not make and refuses a value that cannot work, before anything is
# downloaded. `python -m gismaps.themes quakes list` prints the same list in a terminal.

# %%
if PRESET != "none":
    CHOICES = dict(themes.presets(TOPIC)[PRESET]["params"])
    print("ready-made map:", themes.presets(TOPIC)[PRESET]["title"])
else:
    CHOICES = dict(region=REGION, point=pick.point(POINT), radius_km=RADIUS_KM, years=YEARS, min_magnitude=MIN_MAGNITUDE, boundaries=BOUNDARIES)
try:
    CHOICES = themes.clean(TOPIC, CHOICES)
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
CHOICES["author"] = AUTHOR
for name, value in CHOICES.items():
    print(f"  {name:<14} = {value!r}")

from gismaps.themes import quakes

print()
print(quakes.listing())

# %% [markdown]
# ## 3 · Make the map
# One call does the work: `themes.make`. It

# 1. takes the earthquakes from the shipped catalogue, or asks the USGS event service in pieces of at most 20,000;
# 2. projects the epicentres (Equal Earth centred on the Pacific for the world, Lambert azimuthal for a region);
# 3. for every frame adds one dot of light per earthquake so far, blurs the sum at two scales and tone-maps it;
# 4. rings the largest earthquakes, names the largest so far, counts every year in the bars and adds the credits.
#
# Next to the pictures it writes a small JSON file with the choices, the command and the numbers printed on the
# frame, so the same map can be made again later.

# %%
try:
    if PRESET != "none":
        made = themes.make(TOPIC, preset=PRESET, data=DATA, author=AUTHOR, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT)
    else:
        made = themes.make(TOPIC, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, **CHOICES)
except (ValueError, OSError, ImportError) as err:
    nb.stop_unless(False, str(err))
print("data used:", made["facts"].get("data_version", "see the JSON record"))     # the exact data version of this map
if made["poster"]:
    nb.show(made["poster"])

# %%
if made["video"]:
    nb.video(made["video"])
if made["gif"]:
    pick.show_gif(made["gif"])

# %% [markdown]
# ## 4 · What the picture is made of
# `made["facts"]` holds the count, the mean per year, the busiest year and the six largest earthquakes with the day
# and the place as the USGS names it.

# %%
import json

facts = made["facts"]
print(f"{facts['place']}, {facts['years'][0]} to {facts['years'][1]} (newest earthquake drawn: {facts['last_day']}): "
      f"{facts['earthquakes']:,} earthquakes of magnitude {facts['min_magnitude']:g} and above, {facts['mean_per_year']} a year")
print(f"busiest year: {facts['busiest_year']['year']} ({facts['busiest_year']['count']})")
print("the largest:")
for q in facts["largest"]:
    print(f"  M {q['magnitude']:.1f}  {q['day']}  {q['place']}")

# %% [markdown]
# **The first and the last frame side by side.** `made["scene"]` is the object that drew the frames:
# `scene.draw(position, file, scale)` draws any moment again (position 0 is the first step, `scene.steps - 1` the
# last). Every frame says what is not literal in it, shows the clock twice (the big date and the playhead of the
# chart) and carries the credits of its data.

# %%
scene = made["scene"]
first = scene.draw(0, OUT / "frame_first.png", 0.5)
last = scene.draw(scene.steps - 1, OUT / "frame_last.png", 0.5)
nb.strip([first, last])
print("made again with:", json.loads(made["json"].read_text(encoding="utf-8"))["command"])

# %% [markdown]
# ## Check the outputs
# The cell checks that every output asked for exists and is what it should be, and prints PASS or FAIL per check.

# %%
size = (3840, 2160) if FULL_SIZE else (1280, 720)
checks = [("the record of the choices exists", made["json"].exists()),
          ("the record names the author of the credit line", json.loads(made["json"].read_text(encoding="utf-8"))["author"] == (AUTHOR.strip() or None))]
if "poster" in OUTPUTS:
    checks.append((f"the poster is {size[0]} x {size[1]} px", made["poster"] is not None and nb.image_size(made["poster"]) == size))
if "video" in OUTPUTS:
    checks.append(("the video exists and is not empty", made["video"] is not None and made["video"].stat().st_size > 20_000))
if "gif" in OUTPUTS:
    checks.append(("the GIF exists and is not empty", made["gif"] is not None and made["gif"].stat().st_size > 20_000))
checks += [("there are earthquakes on the map", facts["earthquakes"] >= 3),
           ("the largest is at least the smallest magnitude asked for", facts["largest"][0]["magnitude"] >= facts["min_magnitude"])]
if PRESET == "world_m6":
    checks.append(("the two largest are the magnitude 9.1 earthquakes of 2004 (Sumatra) and 2011 (Tohoku)",
                   {q["day"] for q in facts["largest"][:2]} == {"2004-12-26", "2011-03-11"}))
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Change it
# * **A country**: `PRESET = "none"`, `REGION = "Chile"`, `MIN_MAGNITUDE = 5.5`.
# * **A place you tap**: tap the map of step 1 (or `POINT = "38.3, 142.4"`) and set `RADIUS_KM = 600`,
#   `MIN_MAGNITUDE = 4.5`: the code asks the USGS for that circle.
# * **A longer history**: `YEARS = "1900-2026"` with `MIN_MAGNITUDE = 7`: only the largest earthquakes are on record
#   that far back.
# * **In Python**: `themes.make("quakes", region="Turkey", min_magnitude=5.0, years="1990-latest")`.
# * **Credits to keep**: ANSS Comprehensive Catalog (ComCat), U.S. Geological Survey; Natural Earth; geoBoundaries
#   when districts are drawn.
