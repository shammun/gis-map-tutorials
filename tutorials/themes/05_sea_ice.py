# %% [markdown]
# # World in motion 5 · Sea ice: one month of the Arctic, every year since 1979
#
# **The idea.** Satellites have measured the ice on the polar seas since late 1978. Put the same month of every
# year in a row and the trend plays as a film: each September the Arctic ice pulls back from a line that marks
# where it reached in 1979. The bars are the ice extent of every year, the big year is the clock, and the playhead of
# the bars is the same clock again.
#
# **What you get.** A poster (PNG), a GIF and a video (MP4): any of them, ticked in the form.
#
# **Data (open, no key, no account).** NOAA/NSIDC Sea Ice Index, Version 4 (Fetterer and others, National Snow and
# Ice Data Center): the monthly mean ice concentration on a 25 km polar grid and the monthly extent. One small
# picture (0.7 MB) per year is downloaded and cached. NSIDC asks for the citation, which the frame carries.
#
# **Read this before you trust the picture.** A monthly mean is not one day: the yearly minimum of a single day is
# lower than the September mean. Extent counts every cell with at least 15 % ice as ice, so it is larger than the
# true ice area. From 2025 the index is made from a newer sensor (AMSR2). The small circle round the pole that the satellites cannot see is drawn as ice. Between two years
# the film blends the maps.
#
# Steps: Settings → 1 the choices → 2 make the map → 3 the numbers → check → download.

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
# * `HEMISPHERE`: `north` (Arctic) or `south` (Antarctic).
# * `MONTH`: 1 to 12. September is the Arctic's minimum and March its maximum; the Antarctic's are February and
#   September.
# * `YEARS`: first and last year (1979 to the newest year on record).
# * `BOUNDARIES`: `none` (the coast alone) or `country`.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name when you
#   change the map; leave it empty for no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: the outputs. FAST (the default) draws 1280 × 720 px and a short clip at
#   12 frames a second: one to three minutes on free Colab. `FULL_SIZE` draws the poster at 3840 × 2160 px and the
#   video at 1920 × 1080 px, 30 frames a second.
#
# The same from a terminal, for any ready-made map:
# `python tutorials/themes/05_sea_ice.py --preset arctic_september --outputs poster,gif,video --full` (add `--data recorded` for the years recorded on the site)

# %%
import os
import sys

PRESET = "arctic_september"  #@param ["arctic_september", "arctic_march", "antarctic_february", "none"]
DATA = "latest"  #@param ["latest", "recorded"]
HEMISPHERE = "north"  #@param ["north", "south"]
MONTH = 9  #@param {type:"slider", min:1, max:12, step:1}
YEARS = "1979-latest"  #@param {type:"string"}
BOUNDARIES = "none"  #@param ["none", "country"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import pick                  # the map to tap, and the form set from outside

pick.settings_from_env(globals())                # (--preset NAME --outputs poster,gif,video --full, or GIS_THEME_SETTINGS)
TOPIC = "seaice"
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(PRESET == "none" or PRESET in themes.presets(TOPIC),
               f"PRESET = {PRESET!r}: choose none or one of {', '.join(themes.presets(TOPIC))}")
OUT = nb.out_dir(OUT_DIR)
nb.stop_unless(DATA in ("latest", "recorded"), f"DATA = {DATA!r}: choose latest or recorded")
print("ready-made map:", PRESET, "| data:", DATA, "| outputs:", ", ".join(OUTPUTS), "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · The choices
# A ready-made map is a named set of choices; with `PRESET = "none"` the choices are the values of the form.
# `themes.clean` fills in every choice you did not make and refuses a value that cannot work, before anything is
# downloaded. `python -m gismaps.themes seaice list` prints the same list in a terminal.

# %%
if PRESET != "none":
    CHOICES = dict(themes.presets(TOPIC)[PRESET]["params"])
    print("ready-made map:", themes.presets(TOPIC)[PRESET]["title"])
else:
    CHOICES = dict(hemisphere=HEMISPHERE, month=MONTH, years=YEARS, boundaries=BOUNDARIES)
try:
    CHOICES = themes.clean(TOPIC, CHOICES)
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
CHOICES["author"] = AUTHOR
for name, value in CHOICES.items():
    print(f"  {name:<14} = {value!r}")

from gismaps.themes import seaice

print()
print(seaice.listing())

# %% [markdown]
# ## 2 · Make the map
# One call does the work: `themes.make`. It

# 1. downloads the month's concentration picture of every year and the table of monthly extent (cached);
# 2. reads the 16-bit pictures with a few lines of Python (no extra package) and draws them in their own polar
#    stereographic projection;
# 3. traces the 15 % ice edge of the first year and keeps it on every frame;
# 4. adds the year, the extent, the change since the first year, the bars and the credits.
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
# ## 3 · What the picture is made of
# `made["facts"]` holds the extent of every year as the index gives it, the years with the least and the most ice,
# and the straight-line trend per decade.

# %%
import json

facts = made["facts"]
print(f"{facts['hemisphere']} hemisphere, {facts['month']}, {facts['years'][0]} to {facts['years'][1]}")
print(f"least ice: {facts['least']['year']} ({facts['least']['extent']:.2f} million km2) | most: {facts['most']['year']} ({facts['most']['extent']:.2f} million km2)")
print(f"straight-line trend: {facts['trend_million_km2_per_decade']:+.2f} million km2 per decade "
      f"({facts['trend_percent_per_decade_of_first_ten_years']:+.1f} % of the first ten years' mean per decade)")
for year, value in list(facts["extent_million_km2"].items())[::5]:
    print(f"  {year}: {value:5.2f}  " + "#" * int(value * 4))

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
checks += [("the extent table has the drawn years", len(facts["extent_million_km2"]) >= 2),
           ("the least-ice year is in the range", facts["years"][0] <= facts["least"]["year"] <= facts["years"][1])]
if PRESET == "arctic_september":
    checks.append(("September 2012 holds the record low of the series (3.57 million km2)", facts["least"]["year"] == 2012 and abs(facts["least"]["extent"] - 3.57) < 0.01))
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Change it
# * **The winter maximum**: `PRESET = "arctic_march"`. It changes far less than the September minimum.
# * **The Antarctic**: `PRESET = "antarctic_february"`, or `HEMISPHERE = "south"` with `MONTH = 9` for its maximum.
# * **A shorter film**: `YEARS = "2000-latest"`; the amber line is then the ice edge of 2000.
# * **In Python**: `themes.make("seaice", hemisphere="north", month=6, outputs=("poster", "gif"))`.
# * **Credits to keep**: Sea Ice Index, Version 4, NOAA / National Snow and Ice Data Center (Fetterer and others);
#   Natural Earth.
