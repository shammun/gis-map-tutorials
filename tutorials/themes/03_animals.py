# %% [markdown]
# # World in motion 3 · Animal movement: a year of tracks, glowing as they add up
#
# **The idea.** A tracking study is a long table of positions. Laid on one calendar, 1 January to 31 December, it
# becomes a picture of a habit: the lines glow where many tracks pass, the dots are the animals on that day of the
# year, and twelve bars show in which months an animal travels far. This recipe draws it for three published studies:
# turkey vultures and ospreys across the Americas, and the humpback whales of Australia's east coast.
#
# **What you get.** A poster (PNG), a GIF and a video (MP4): any of them, ticked in the form.
#
# **Data (open, no key, no account).** Three data packages of the Movebank Data Repository, each dedicated to the
# public domain (CC0 1.0) by its owners and downloadable without an account. A reduced copy (one position a day)
# ships with the repository; the code can rebuild it from the published files. Each study has its own citation,
# printed on the frame and at the end of this notebook. Only openly licensed studies are used: most studies on
# Movebank are not open, and this recipe does not touch them.
#
# **Read this before you trust the picture.** Every tracked year of every animal is folded onto one calendar, so
# animals of different years fly together here. A few tagged animals are not the whole species. Gaps of up to six
# days are joined by straight lines, which may cross land or sea the animal did not.
#
# Steps: Settings → 1 a place on the map (optional) → 2 the choices → 3 make the map → 4 the numbers → check → download.

# %% [markdown]
# ## Settings
# Fill in the form (on Google Colab it is a form with lists and tick boxes; anywhere else, edit the values). The
# checks at the bottom of the cell **stop** the notebook with a plain message if a setting cannot work.
#
# * `PRESET`: a ready-made map. Set it to `none` to use your own choices below it.
# * `STUDY`: `turkey_vultures`, `ospreys` or `humpback_whales`.
# * `YEARS`: keep only these years ("2005-2010"); empty = every tracked year.
# * `MONTHS`: the part of the calendar to play ("1-12" = the whole year; "8-12" = August to December).
# * `POINT` (or a tap on the map of step 1): centre the map on that point, `SPAN_DEG` degrees tall, instead of
#   showing all the tracks.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name when you
#   change the map; leave it empty for no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: the outputs. FAST (the default) draws 1280 × 720 px and a short clip at
#   12 frames a second: one to three minutes on free Colab. `FULL_SIZE` draws the poster at 3840 × 2160 px and the
#   video at 1920 × 1080 px, 30 frames a second.
#
# The same from a terminal, for any ready-made map:
# `python tutorials/themes/03_animals.py --preset humpback_whales --outputs poster,gif,video --full`

# %%
import os
import sys

PRESET = "humpback_whales"  #@param ["humpback_whales", "turkey_vultures", "ospreys", "none"]
STUDY = "humpback_whales"  #@param ["turkey_vultures", "ospreys", "humpback_whales"]
YEARS = ""  #@param {type:"string"}
MONTHS = "1-12"  #@param {type:"string"}
POINT = ""  #@param {type:"string"}
SPAN_DEG = 40  #@param {type:"slider", min:10, max:120, step:5}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import pick                  # the map to tap, and the form set from outside

pick.settings_from_env(globals())                # (--preset NAME --outputs poster,gif,video --full, or GIS_THEME_SETTINGS)
TOPIC = "animals"
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(PRESET == "none" or PRESET in themes.presets(TOPIC),
               f"PRESET = {PRESET!r}: choose none or one of {', '.join(themes.presets(TOPIC))}")
OUT = nb.out_dir(OUT_DIR)
print("ready-made map:", PRESET, "| outputs:", ", ".join(OUTPUTS), "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · A place on the map (optional)
# Tap the map: the map is centred on that point (set `PRESET` to `none` to use it). On Google Colab the tap is sent to Python and the place is named under the map; then
# run the cells below again (Runtime ▸ Run after). Anywhere else, copy the "lat, lon" shown under the map into `POINT`.
# The map is a Leaflet map on OpenStreetMap tiles; the code loads it, you write no JavaScript.

# %%
pick.pick_on_map(start=(10.0, -80.0), zoom=3, prompt="Tap the map to choose a point.")

# %% [markdown]
# ## 2 · The choices
# A ready-made map is a named set of choices; with `PRESET = "none"` the choices are the values of the form.
# `themes.clean` fills in every choice you did not make and refuses a value that cannot work, before anything is
# downloaded. `python -m gismaps.themes animals list` prints the same list in a terminal.

# %%
if PRESET != "none":
    CHOICES = dict(themes.presets(TOPIC)[PRESET]["params"])
    print("ready-made map:", themes.presets(TOPIC)[PRESET]["title"])
else:
    CHOICES = dict(study=STUDY, years=YEARS, months=MONTHS, point=pick.point(POINT), span=SPAN_DEG)
try:
    CHOICES = themes.clean(TOPIC, CHOICES)
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
CHOICES["author"] = AUTHOR
for name, value in CHOICES.items():
    print(f"  {name:<14} = {value!r}")

from gismaps.themes import animals

print()
print(animals.listing())

# %% [markdown]
# ## 3 · Make the map
# One call does the work: `themes.make`. It

# 1. loads one position a day for every animal (the shipped reduced file, else the published file from Movebank);
# 2. cuts the positions into one track per animal and calendar year and joins short gaps;
# 3. projects the tracks onto an equal-area map of their whole range;
# 4. for every frame adds the light of every piece of track up to that day, draws the animals of the day and rings the
#    longest traveller;
# 5. adds the day, the counters, the monthly bars and the citation.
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
# `made["facts"]` holds the study's numbers: how many animals and animal-years, how far one animal travels a day in
# each month (the bars), the busiest month, and the longest single track.

# %%
import json

facts = made["facts"]
print(facts["study"], "| doi:" + facts["doi"], "|", facts["species"])
print(f"{facts['animals']} animals, {facts['animal_years']} animal-years, tracked {facts['tracked'][0]} to {facts['tracked'][1]}, "
      f"{facts['days_tracked']:,} days with a position")
for month, km in facts["km_a_day_by_month"].items():
    print(f"  {month}: " + ("no tracked animal" if km is None else f"{km:6.1f} km a day  " + "#" * int(km / 4)))
lt = facts["longest_track"]
print(f"busiest month: {facts['busiest_month']} | longest track: animal {lt['animal']} in {lt['year']}, {lt['km']:,} km")
print("credit:", made["scene"].credits[0])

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
checks += [("the study has animals", facts["animals"] >= 1),
           ("the busiest month is a month", facts["busiest_month"] in facts["km_a_day_by_month"])]
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Change it
# * **Another study**: `PRESET = "none"` and `STUDY`. The autumn rush of the vultures: `MONTHS = "8-12"`.
# * **A closer look**: tap the map of step 1 on the Isthmus of Panama (or `POINT = "9, -80"`) and set
#   `SPAN_DEG = 25`: every migrating vulture and osprey squeezes through it.
# * **In Python**: `themes.make("animals", study="ospreys", months="8-11", outputs=("poster", "video"))`.
# * **Add a study**: `gismaps/themes/animals.py` holds a small table `STUDIES` (file id of the Movebank Data
#   Repository, citation, licence). Add only studies whose licence allows it (CC0 or CC BY), and keep the citation.
# * **Credits to keep**: the citation of the study as printed above (CC0 1.0), and Natural Earth.
