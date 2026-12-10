# %% [markdown]
# # World in motion 2 · Economic activity: a World Bank indicator as a map and a race, and lights at night
#
# **The idea.** A table of countries and years becomes readable when it moves: the map colours each country by its
# class, year after year, while the ten highest (or lowest) countries race as bars beside it and a line follows the
# middle country. The same recipe works for **any indicator of the World Bank**, any region and any span of years.
# A second kind of picture needs no statistics office at all: **the lights of a country at night**, seen from space.
#
# **What you get.** A poster (PNG), a GIF and a video (MP4): any of them, ticked in the form.
#
# **Data (open, no key, no account).** World Bank Open Data (World Development Indicators), read from the
# Indicators API in one request (CC BY 4.0). Night lights: the harmonised DMSP + VIIRS series 1992-2024 of Li,
# Zhou, Zhao and Zhao (2020) on figshare (CC BY 4.0; one 20 to 40 MB file per year, so the night-light map takes a few
# minutes the first time). Borders: Natural Earth.
#
# **Read this before you trust the picture.** A country is one colour although the number differs inside it, and a
# large country takes a large share of the map whatever its population. Years with no value between two known
# years are filled along a straight line; nothing is filled before the first or after the last value. The night
# lights join two kinds of satellite at 2013/2014, on a scale that stops at 63 in city centres.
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
# * `INDICATOR`: a short name (`gdp_per_person`, `electricity`, `urban`, `life_expectancy`, `internet`, `fertility`),
#   any World Bank code (for example `SH.DYN.MORT`), or `night_lights`.
# * `REGION`: `world`, a continent or a region from the list. For `night_lights` it is a country ("Bangladesh").
# * `YEARS`: first and last year. `RANK`: the race shows the ten highest (`top`) or lowest (`bottom`).
# * `MIN_PEOPLE_MILLION`: countries with fewer people are left out of the race and the median (not of the map).
# * `EVERY` and `VIEW` belong to `night_lights`: the years between pictures, and `glow` or `change`.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name when you
#   change the map; leave it empty for no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: the outputs. FAST (the default) draws 1280 × 720 px and a short clip at
#   12 frames a second: one to three minutes on free Colab. `FULL_SIZE` draws the poster at 3840 × 2160 px and the
#   video at 1920 × 1080 px, 30 frames a second.
#
# The same from a terminal, for any ready-made map:
# `python tutorials/themes/02_economy.py --preset electricity_africa --outputs poster,gif,video --full` (add `--data recorded` for the years recorded on the site)

# %%
import os
import sys

PRESET = "electricity_africa"  #@param ["electricity_africa", "gdp_world", "lights_bangladesh", "none"]
DATA = "latest"  #@param ["latest", "recorded"]
INDICATOR = "electricity"  #@param ["gdp_per_person", "electricity", "urban", "life_expectancy", "internet", "fertility", "night_lights"] {allow-input: true}
REGION = "africa"  #@param ["world", "africa", "europe", "asia", "south_asia", "southeast_asia", "east_asia", "middle_east", "north_america", "south_america", "americas", "oceania"] {allow-input: true}
YEARS = "2000-latest"  #@param {type:"string"}
RANK = "bottom"  #@param ["top", "bottom"]
MIN_PEOPLE_MILLION = 1  #@param {type:"number"}
EVERY = 4  #@param {type:"slider", min:1, max:8, step:1}
VIEW = "glow"  #@param ["glow", "change"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import pick                  # the map to tap, and the form set from outside

pick.settings_from_env(globals())                # (--preset NAME --outputs poster,gif,video --full, or GIS_THEME_SETTINGS)
TOPIC = "economy"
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
# downloaded. `python -m gismaps.themes economy list` prints the same list in a terminal.

# %%
if PRESET != "none":
    CHOICES = dict(themes.presets(TOPIC)[PRESET]["params"])
    print("ready-made map:", themes.presets(TOPIC)[PRESET]["title"])
else:
    CHOICES = dict(indicator=INDICATOR, region=REGION, years=YEARS, rank=RANK, min_people=MIN_PEOPLE_MILLION, every=EVERY, view=VIEW)
try:
    CHOICES = themes.clean(TOPIC, CHOICES)
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
CHOICES["author"] = AUTHOR
for name, value in CHOICES.items():
    print(f"  {name:<14} = {value!r}")

from gismaps.themes import economy

print()
print(economy.listing())

# %% [markdown]
# ## 2 · Make the map
# One call does the work: `themes.make`. It

# 1. asks the Indicators API for every country and year of the indicator (cached in `gismaps_work/themes`);
# 2. matches the World Bank's country codes to the Natural Earth countries and fills single missing years;
# 3. rasterises the countries once and samples them through the map projection (Equal Earth for the world);
# 4. gives every country the colour of its class, ranks the countries of the map, and draws the race, the middle
#    country's line and the credits.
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
# `made["facts"]` holds the numbers the frames print: the indicator's full name as the World Bank gives it, the day
# the World Bank last updated it, the middle country at the start and at the end, the race of the last year, and how
# many values were filled between two known years.

# %%
import json

facts = made["facts"]
if "indicator" in facts:
    print(facts["indicator"], "=", facts["name"], "| World Bank update of", facts["world_bank_last_updated"])
    print(f"{facts['region']}, {facts['years'][0]} to {facts['years'][1]}: {facts['countries_with_values']} countries with values, "
          f"{facts['filled_values']} values filled between known years")
    print(f"the middle country: {facts['median_first']:,} in {facts['years'][0]}, {facts['median_last']:,} in {facts['years'][1]}")
    print("the race in the last year:")
    for name, value in facts["race_last_year"]:
        print(f"  {name:<28} {value:>12,.1f}")
else:
    print(facts["place"], "| sum of lights, first year = 100:")
    for year, value in facts["sum_of_lights_index"].items():
        print(f"  {year}: {value:7.1f}   lit land: {facts['lit_share'][year] * 100:4.1f} %")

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
if "indicator" in facts:
    checks += [("at least three countries have values", facts["countries_with_values"] >= 3),
               ("the race lists up to ten countries", 1 <= len(facts["race_last_year"]) <= 10)]
else:
    checks.append(("the first year of the light index is 100", abs(list(facts["sum_of_lights_index"].values())[0] - 100) < 0.01))
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Change it
# * **Another indicator**: any code from data.worldbank.org works, for example `INDICATOR = "SH.DYN.MORT"` (deaths
#   of children under five per 1,000 births) with `RANK = "top"`. The colour classes are then chosen from the data.
# * **The world**: `PRESET = "gdp_world"`, or `REGION = "world"`.
# * **Lights at night**: `INDICATOR = "night_lights"`, `REGION = "Kenya"`, `YEARS = "1992-2024"`, `EVERY = 4`
#   (needs `rasterio`, which the Colab setup cell installs). `VIEW = "change"` draws the last year minus the first.
# * **In Python**: `themes.make("economy", indicator="internet", region="asia", years="2000-latest")`.
# * **Credits to keep**: World Bank Open Data (CC BY 4.0); for the lights Li, Zhou, Zhao and Zhao (2020), CC BY 4.0;
#   Natural Earth.
