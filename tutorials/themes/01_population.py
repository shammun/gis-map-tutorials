# %% [markdown]
# # World in motion 1 · Population change: where the people of a country live, 1975 to 2030
#
# **The idea.** A population grid says how many people live in every square kilometre. Drawn once it is a map of
# cities. Drawn for twelve epochs it is a film: the dense places rise like terraces, new ones appear, and a counter
# adds up the people inside the country's outline. This recipe draws it for **the country you choose** (or a box
# round a point you tap), in three views: lit terraces, light, or a change map centred on zero.
#
# **What you get.** A poster (PNG), a GIF and a video (MP4): any of them, ticked in the form.
#
# **Data (open, no key, no account).** GHS-POP R2023A, the population grid of the Global Human Settlement Layer
# (European Commission, Joint Research Centre; CC BY 4.0): people per 30-arc-second cell, every five years from 1975
# to 2030. Bangladesh and Nigeria ship with the repository as small reduced files; any other country is read from the
# JRC's 10-degree tiles (5 to 10 MB per tile and epoch, so a first run takes some minutes; `EVERY = 10` halves it).
# Boundary lines: Natural Earth and geoBoundaries.
#
# **Read this before you trust the numbers.** GHSL spreads the people of each census unit over the built-up area
# that satellites see. A cell is an estimate, not a head count, and the counter is the sum of the cells inside the
# Natural Earth outline of the country, so it differs a little from the official figure. **2025 and 2030 are
# projections.** Between two epochs the film blends the maps.
#
# Steps: Settings → 1 a place on the map (optional) → 2 the choices → 3 make the map → 4 the numbers → check → download.

# %% [markdown]
# ## Settings
# Fill in the form (on Google Colab it is a form with lists and tick boxes; anywhere else, edit the values). The
# checks at the bottom of the cell **stop** the notebook with a plain message if a setting cannot work.
#
# * `PRESET`: a ready-made map. Set it to `none` to use your own choices below it.
# * `COUNTRY`: a name or an ISO code ("Bangladesh", "NGA"). With `POINT` (or a tap on the map of step 1) the map is a
#   box round that point, `SPAN_DEG` degrees tall, and is not cut to a country.
# * `VIEW`: `relief` (people per km² as lit terraces), `glow` (as light), `change` (more or fewer people per km² than
#   in the first epoch; diverging colours centred on zero).
# * `YEARS` and `EVERY`: the first and last epoch, and the years between epochs (5, 10 or 15).
# * `BOUNDARIES`: `default` draws the country border and its districts (admin level 2); or `none`, `country`,
#   `admin1`, `admin2`, `admin3`. A level that does not exist falls back to the next coarser one.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name when you
#   change the map; leave it empty for no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: the outputs. FAST (the default) draws 1280 × 720 px and a short clip at
#   12 frames a second: one to three minutes on free Colab. `FULL_SIZE` draws the poster at 3840 × 2160 px and the
#   video at 1920 × 1080 px, 30 frames a second.
#
# The same from a terminal, for any ready-made map:
# `python tutorials/themes/01_population.py --preset bangladesh --outputs poster,gif,video --full`

# %%
import os
import sys

PRESET = "bangladesh"  #@param ["bangladesh", "nigeria", "bangladesh_change", "none"]
COUNTRY = "Bangladesh"  #@param ["Bangladesh", "Nigeria", "India", "Pakistan", "Nepal", "Sri Lanka", "Indonesia", "Vietnam", "Philippines", "Egypt", "Ethiopia", "Kenya", "Ghana", "Tanzania", "Brazil", "Mexico", "Colombia", "Turkey", "France", "Germany", "United Kingdom", "Japan"] {allow-input: true}
POINT = ""  #@param {type:"string"}
SPAN_DEG = 6  #@param {type:"slider", min:2, max:20, step:1}
VIEW = "relief"  #@param ["relief", "glow", "change"]
YEARS = "1975-2030"  #@param {type:"string"}
EVERY = 5  #@param [5, 10, 15] {type:"raw"}
BOUNDARIES = "default"  #@param ["default", "none", "country", "admin1", "admin2", "admin3"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import pick                  # the map to tap, and the form set from outside

pick.settings_from_env(globals())                # (--preset NAME --outputs poster,gif,video --full, or GIS_THEME_SETTINGS)
TOPIC = "population"
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(PRESET == "none" or PRESET in themes.presets(TOPIC),
               f"PRESET = {PRESET!r}: choose none or one of {', '.join(themes.presets(TOPIC))}")
OUT = nb.out_dir(OUT_DIR)
print("ready-made map:", PRESET, "| outputs:", ", ".join(OUTPUTS), "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · A place on the map (optional)
# Tap the map: the map becomes a box round that point (set `PRESET` to `none` to use it). On Google Colab the tap is sent to Python and the place is named under the map; then
# run the cells below again (Runtime ▸ Run after). Anywhere else, copy the "lat, lon" shown under the map into `POINT`.
# The map is a Leaflet map on OpenStreetMap tiles; the code loads it, you write no JavaScript.

# %%
pick.pick_on_map(start=(23.7, 90.4), zoom=5, prompt="Tap the map to choose a point.")

# %% [markdown]
# ## 2 · The choices
# A ready-made map is a named set of choices; with `PRESET = "none"` the choices are the values of the form.
# `themes.clean` fills in every choice you did not make and refuses a value that cannot work, before anything is
# downloaded. `python -m gismaps.themes population list` prints the same list in a terminal.

# %%
if PRESET != "none":
    CHOICES = dict(themes.presets(TOPIC)[PRESET]["params"])
    print("ready-made map:", themes.presets(TOPIC)[PRESET]["title"])
else:
    CHOICES = dict(country=COUNTRY, point=pick.point(POINT), span=SPAN_DEG, view=VIEW, years=YEARS, every=EVERY, boundaries=BOUNDARIES)
try:
    CHOICES = themes.clean(TOPIC, CHOICES)
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
CHOICES["author"] = AUTHOR
for name, value in CHOICES.items():
    print(f"  {name:<14} = {value!r}")

from gismaps.themes import population

print()
print(population.listing())

# %% [markdown]
# ## 3 · Make the map
# One call does the work: `themes.make`. It

# 1. finds the country (Natural Earth) and its map box, and loads the population grids: the shipped file for Bangladesh
#    and Nigeria, else the JRC tiles (cached in `gismaps_work/themes`, so a second run is quick);
# 2. divides the people of every cell by the cell's area: people per km²;
# 3. marks the cells inside the country's outline and adds them up for the counter;
# 4. samples the density onto an equal-area pixel grid, cuts it into eleven bands and lights them as terraces;
# 5. draws the boundary lines, the year, the counter, the bars and the credits.
#
# Next to the pictures it writes a small JSON file with the choices, the command and the numbers printed on the
# frame, so the same map can be made again later.

# %%
try:
    if PRESET != "none":
        made = themes.make(TOPIC, preset=PRESET, author=AUTHOR, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT)
    else:
        made = themes.make(TOPIC, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, **CHOICES)
except (ValueError, OSError, ImportError) as err:
    nb.stop_unless(False, str(err))
if made["poster"]:
    nb.show(made["poster"])

# %%
if made["video"]:
    nb.video(made["video"])
if made["gif"]:
    pick.show_gif(made["gif"])

# %% [markdown]
# ## 4 · What the picture is made of
# `made["facts"]` holds the numbers the frames print. Three are worth reading:
#
# * **The people inside the outline**, epoch by epoch. Compare one with the census or the UN figure for that year:
#   they should agree within a few per cent.
# * **The share in cells above 1,500 people per km²**: a plain measure of how concentrated the people are. It depends
#   on the cell size, which the frame names.
# * **The projections**: the epochs after 2020 are GHSL's projection, drawn as pale bars.

# %%
import json

facts = made["facts"]
print(f"{facts['place']}: cells of about {facts['cell_km']} km")
for year, people in facts["people_million"].items():
    share = facts["share_above_1500_per_km2"][year]
    print(f"  {year}: {people:8.1f} million people, {share * 100:4.0f} % above 1,500 per km2" + ("   (projection)" if int(year) in facts["projections"] else ""))
print("densest cell in 2020 (or the last epoch):", f"{facts['densest_cell_per_km2']:,}", "people per km2")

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
people = list(facts["people_million"].values())
checks += [("at least two epochs were drawn", len(people) >= 2),
           ("every epoch has people inside the outline", min(people) > 0),
           ("the frame names its projections", all(int(y) > 2020 for y in facts["projections"]))]
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Change it
# * **Another country**: set `PRESET = "none"` and `COUNTRY`. The first run downloads the tiles (some minutes: the
#   JRC server is slow), later runs use the cache. `EVERY = 10` reads six epochs instead of twelve.
# * **A city region**: tap the map of step 1 (or type `POINT = "23.8, 90.4"`) and set `SPAN_DEG = 3`.
# * **The change map**: `VIEW = "change"`. Orange cells gained people since the first epoch, blue cells lost them;
#   the colour scale is symmetric and centred on zero.
# * **In Python**: `themes.make("population", country="Kenya", view="glow", outputs=("poster", "gif"))`.
# * **Credits to keep**: GHS-POP R2023A, European Commission JRC (CC BY 4.0; Schiavina et al. 2023), Natural Earth,
#   and geoBoundaries when districts are drawn (the frame names the layer and its licence).
