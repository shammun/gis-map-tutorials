# %% [markdown]
# # World in motion 4 · Polar vortex: the winter stratosphere from above the pole
#
# **The idea.** Thirty kilometres above the Arctic a ring of fast west wind circles the pole every winter: the
# stratospheric polar vortex. In some winters it holds until spring. In others it is pushed off the pole or torn in
# two within days, the air above the pole warms by tens of degrees, and the wind at 60° N turns round and blows
# from the east: a sudden stratospheric warming. This recipe shows a winter from above the pole, day by day, next to
# the one number that tells the two kinds of winter apart.
#
# **What you get.** A poster (PNG), a GIF and a video (MP4): any of them, ticked in the form.
#
# **Data (open, no key, no account).** ERA5 reanalysis (Copernicus Climate Change Service / ECMWF) at 10 hPa or
# 50 hPa, read from the public copies on Google Cloud: the WeatherBench 2 copy for winters up to 2021-22 (daily means
# of the hourly fields) and ARCO-ERA5 for later winters (the 00 UTC analysis of each day; slow). The winters
# 2017-18, 2019-20 and 2020-21 ship with the repository at 10 hPa as small reduced files.
#
# **Read this before you trust the picture.** The chart is the zonal-mean west-to-east wind at 60° N and 10 hPa:
# the wind averaged all the way round that circle. The usual definition of a major warming is that this wind turns
# easterly in winter (Charlton and Polvani 2007). The date printed here is the first day whose daily mean is
# easterly; other reanalyses and other definitions can differ by a day or two. The shading on the map only lifts
# the colour steps: it is not relief.
#
# Steps: Settings → 1 the choices → 2 make the map → 3 the numbers → check → download.

# %% [markdown]
# ## Settings
# Fill in the form (on Google Colab it is a form with lists and tick boxes; anywhere else, edit the values). The
# checks at the bottom of the cell **stop** the notebook with a plain message if a setting cannot work.
#
# * `PRESET`: a ready-made map. Set it to `none` to use your own choices below it.
# * `WINTER`: the winter as "2020-21" (1959-60 onwards). Three winters are instant; another winter up to 2021-22 takes
#   a few minutes to read; a winter from 2022-23 takes tens of minutes.
# * `LEVEL_HPA`: 10 (about 31 km up) or 50 (about 20 km).
# * `VARIABLE`: `height` (the height of the pressure surface: low in the vortex), `temperature`, or `wind`
#   (west-to-east wind; diverging colours centred on zero).
# * `START` and `END`: the first and last day as month-day ("12-01", "02-28"); the data run 1 November to 31 March.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name when you
#   change the map; leave it empty for no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: the outputs. FAST (the default) draws 1280 × 720 px and a short clip at
#   12 frames a second: one to three minutes on free Colab. `FULL_SIZE` draws the poster at 3840 × 2160 px and the
#   video at 1920 × 1080 px, 30 frames a second.
#
# The same from a terminal, for any ready-made map:
# `python tutorials/themes/04_polar_vortex.py --preset ssw_2021 --outputs poster,gif,video --full`

# %%
import os
import sys

PRESET = "ssw_2021"  #@param ["ssw_2021", "stable_2020", "split_2018", "none"]
WINTER = "2020-21"  #@param ["2020-21", "2019-20", "2017-18", "2018-19", "2012-13", "2008-09", "1984-85"] {allow-input: true}
LEVEL_HPA = 10  #@param [10, 50] {type:"raw"}
VARIABLE = "height"  #@param ["height", "temperature", "wind"]
START = "12-01"  #@param {type:"string"}
END = "02-28"  #@param {type:"string"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import pick                  # the map to tap, and the form set from outside

pick.settings_from_env(globals())                # (--preset NAME --outputs poster,gif,video --full, or GIS_THEME_SETTINGS)
TOPIC = "vortex"
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
nb.stop_unless(PRESET == "none" or PRESET in themes.presets(TOPIC),
               f"PRESET = {PRESET!r}: choose none or one of {', '.join(themes.presets(TOPIC))}")
OUT = nb.out_dir(OUT_DIR)
print("ready-made map:", PRESET, "| outputs:", ", ".join(OUTPUTS), "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · The choices
# A ready-made map is a named set of choices; with `PRESET = "none"` the choices are the values of the form.
# `themes.clean` fills in every choice you did not make and refuses a value that cannot work, before anything is
# downloaded. `python -m gismaps.themes vortex list` prints the same list in a terminal.

# %%
if PRESET != "none":
    CHOICES = dict(themes.presets(TOPIC)[PRESET]["params"])
    print("ready-made map:", themes.presets(TOPIC)[PRESET]["title"])
else:
    CHOICES = dict(winter=WINTER, level=LEVEL_HPA, variable=VARIABLE, start=START, end=END)
try:
    CHOICES = themes.clean(TOPIC, CHOICES)
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
CHOICES["author"] = AUTHOR
for name, value in CHOICES.items():
    print(f"  {name:<14} = {value!r}")

from gismaps.themes import vortex

print()
print(vortex.listing())

# %% [markdown]
# ## 2 · Make the map
# One call does the work: `themes.make`. It

# 1. loads the winter's daily fields on a small northern grid (shipped, cached, or read from the cloud);
# 2. projects them onto a map centred on the North Pole, down to 10° N;
# 3. cuts the field into colour steps with a contour on every step, and draws the 60° N ring;
# 4. draws the chart of the 60° N wind at 10 hPa with its zero line and playhead, and finds the day it turns easterly.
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
# ## 3 · What the picture is made of
# `made["facts"]` holds the winter's numbers: the day or days the 60° N wind turns easterly (none in a quiet winter),
# its lowest and highest value from December to February, and the coldest and warmest mean temperature north of
# 60° N.

# %%
import json

facts = made["facts"]
print(f"winter {facts['winter']}, {facts['level_hPa']} hPa, {facts['variable']}, {facts['days'][0]} to {facts['days'][1]} ({facts['sampling']})")
print("the 60 N, 10 hPa wind turns easterly on:", ", ".join(facts["wind_reverses_on"]) or "no day (the vortex holds all winter)")
lo, hi = facts["u60_10hPa_min_dec_feb"], facts["u60_10hPa_max_dec_feb"]
print(f"its lowest value from December to February: {lo['value']:+.1f} m/s on {lo['day']}; its highest: {hi['value']:+.1f} m/s on {hi['day']}")
cap = facts["polar_cap_temperature_c"]
print(f"mean temperature north of 60 N at this level: {cap['min']} to {cap['max']} deg C (warmest on {cap['warmest_day']})")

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
checks.append(("the wind chart has a lowest and a highest value", lo["value"] < hi["value"]))
if PRESET == "ssw_2021":
    checks.append(("the wind turns easterly on 5 January 2021 (the published date of this warming)", "2021-01-05" in facts["wind_reverses_on"]))
if PRESET == "stable_2020":
    checks.append(("the wind stays westerly from December to February", lo["value"] > 0))
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Change it
# * **The quiet winter for contrast**: `PRESET = "stable_2020"`. The two posters side by side are the lesson.
# * **The split of February 2018 in temperature**: `PRESET = "split_2018"`.
# * **Another winter**: `PRESET = "none"`, `WINTER = "2018-19"` (a warming at the start of January 2019), or
#   `"2008-09"` (a split in late January 2009). The first run reads about 230 pieces from the cloud.
# * **Lower down**: `LEVEL_HPA = 50`. The chart stays at 10 hPa, where warmings are defined.
# * **In Python**: `themes.make("vortex", winter="2012-13", variable="wind", outputs=("poster", "video"))`.
# * **Credits to keep**: ERA5, Copernicus Climate Change Service / ECMWF ("Contains modified Copernicus Climate
#   Change Service information"); the WeatherBench 2 / ARCO-ERA5 copies on Google Cloud; Natural Earth.
