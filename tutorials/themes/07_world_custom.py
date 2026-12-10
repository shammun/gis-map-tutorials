# %% [markdown]
# # World in motion 7 · Make your own: any topic, any place, any years
#
# **The idea.** The six notebooks before this one each reproduce the maps of the site exactly. This one is for
# **your own map**. Choose a topic and fill in its options; the notebook writes the Python call and the one-line
# command for your choice, runs it, and shows the poster, the GIF and the video.
#
# It starts from choices that already work (the electricity map of Africa). Change one option, run again, and compare.
# Nothing needs a key or an account; the data are the same open sources as in notebooks 1 to 6.
#
# | Topic | What you can change |
# |---|---|
# | `population` | the country or a tapped point, the epochs 1975 to 2030, the view (terraces, light, change) |
# | `economy` | any World Bank indicator code, the region, the years, top or bottom ten; or the night lights of a country |
# | `animals` | the tracking study (three open ones), the years, the months, the centre of the map |
# | `vortex` | any winter since 1959-60, 10 or 50 hPa, height, temperature or wind, the first and last day |
# | `seaice` | Arctic or Antarctic, the month, the years |
# | `quakes` | the world, a region, a country or a circle round a point, the years, the smallest magnitude |
#
# Steps: Settings → 1 a place on the map (optional) → 2 a look by its picture → 3 your choices as code → 4 make the
# map → 5 worked examples → check → download.

# %% [markdown]
# ## Settings
# Set `TOPIC` first; only the options of that topic are used. Every option says what changes when you change it.
#
# **For every topic**
# * `TOPIC`: which kind of map. Changing it changes everything else that is read below.
# * `AUTHOR`: the name in the credit line "Map created by ..." on every picture and frame. Put your own name; empty = no line.
# * `MAKE_POSTER`, `MAKE_GIF`, `MAKE_VIDEO`: which files are made. A poster alone takes seconds; a GIF or video takes a minute or two.
# * `FULL_SIZE`: off = 1280 × 720 and a short clip (quick); on = poster 3840 × 2160 and video 1920 × 1080 (several minutes).
#
# **A place** (population, economy night lights, animals, quakes)
# * `PLACE`: a country ("Kenya"), a region (`world`, `africa`, `asia`, `south_asia`, `europe` ...). Changing it moves and
#   resizes the map; population and night lights need a country, an indicator map needs a region or `world`.
# * `POINT` (or a tap on the map of step 1): "lat, lon". The map is then drawn round that point instead of `PLACE`.
# * `SIZE`: how far the map reaches round the point: degrees of height for population, night lights and animals;
#   kilometres of radius for quakes. Larger = more area, less detail.
#
# **A time**
# * `YEARS`: first and last year ("1990-2023"; "1990-latest" ends at the newest data when you run it). Empty = the topic's default, which for growing data ends at the newest year. A shorter span makes a shorter film.
# * `MONTH`: sea ice: the month drawn every year (9 = the Arctic minimum). Changing it changes the season you compare.
# * `MONTHS`: animals: the part of the calendar played ("8-12" = the autumn migration only).
# * `WINTER`, `START`, `END`: polar vortex: the winter ("2018-19") and the first and last day (month-day). Another
#   winter is another story: some break down, some hold.
#
# **What is drawn**
# * `INDICATOR`: economy: a short name (`gdp_per_person`, `electricity`, `urban`, `life_expectancy`, `internet`,
#   `fertility`), **any World Bank code** (for example `SH.DYN.MORT`), or `night_lights`. It changes the whole subject of the map.
# * `RANK`: economy: the race shows the ten highest (`top`) or lowest (`bottom`) countries.
# * `STUDY`: animals: `turkey_vultures`, `ospreys` or `humpback_whales` (the open Movebank studies this package knows).
# * `VIEW`: population: `relief` (lit terraces), `glow` (light) or `change` (difference from the first epoch, centred on
#   zero); night lights: `glow` or `change`. Same data, a different question.
# * `EVERY`: population: years between epochs (5, 10, 15: fewer epochs = fewer downloads for a new country); night
#   lights: years between pictures.
# * `VARIABLE`, `LEVEL_HPA`: polar vortex: `height`, `temperature` or `wind`, at 10 or 50 hPa.
# * `HEMISPHERE`: sea ice: `north` or `south`.
# * `MIN_MAGNITUDE`: quakes: the smallest earthquake drawn. Lower = many more dots (and, below 5.5, a download).
# * `BOUNDARIES`: `default` (country + districts on a country map, borders on a larger one), `none`, `country`,
#   `admin1`, `admin2`. More lines help to find a place and clutter a small map.
#
# **Style** (step 2 shows every theme as a picture)
# * `THEME`: empty = the topic's own dark look, as on the site. A theme name (`paper_atlas`, `blueprint`,
#   `night_satellite` ...) redraws the map in that look: another ground, other colours and fonts, and a chart that
#   suits it. A themed map is drawn by the Map Studio of this package from the inputs that ship with it, so it takes
#   fewer choices: Bangladesh or Nigeria for population, the short-named indicators, the three animal studies, the
#   three shipped winters, the Arctic, the listed earthquake regions. A map the studio has no scene for (the
#   population change map, any country's night lights, the world GDP map, the Antarctic sea ice, the earthquakes of a
#   country or of a circle around a point) keeps its own layout and numbers and takes the colours, ground and palette
#   of a dark theme: `ocean_deep`, `chalkboard`, `blueprint`, `night_satellite`, `classic_dark` or `risograph_dark` (its glow of light
#   needs a dark ground). A light theme there is refused with a message that names the dark ones.
# * `CHART`, `ICON`: with a theme only: the chart beside the map (`auto` = the one that fits) and the symbol on what
#   moves. A chart that does not fit the data is refused with the list of those that do.
# * `BACKGROUND`, `PALETTE`: with a theme only: replace the theme's kind of ground or its data colours.
#
# The frame is landscape for every look.

# %%
import os
import sys

TOPIC = "economy"  #@param ["population", "economy", "animals", "vortex", "seaice", "quakes"]
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
PLACE = "africa"  #@param ["world", "africa", "europe", "asia", "south_asia", "southeast_asia", "east_asia", "middle_east", "north_america", "south_america", "americas", "oceania", "Bangladesh", "Nigeria", "Kenya", "India", "Japan", "Chile", "Turkey", "Brazil"] {allow-input: true}
POINT = ""  #@param {type:"string"}
SIZE = 0  #@param {type:"number"}
YEARS = "2000-latest"  #@param {type:"string"}
MONTH = 9  #@param {type:"slider", min:1, max:12, step:1}
MONTHS = "1-12"  #@param {type:"string"}
WINTER = "2020-21"  #@param ["2020-21", "2019-20", "2017-18", "2018-19", "2012-13", "2008-09"] {allow-input: true}
START = "12-01"  #@param {type:"string"}
END = "02-28"  #@param {type:"string"}
INDICATOR = "electricity"  #@param ["gdp_per_person", "electricity", "urban", "life_expectancy", "internet", "fertility", "night_lights", "SH.DYN.MORT", "SE.ADT.LITR.ZS", "EN.ATM.CO2E.PC"] {allow-input: true}
RANK = "bottom"  #@param ["top", "bottom"]
STUDY = "humpback_whales"  #@param ["turkey_vultures", "ospreys", "humpback_whales"]
VIEW = ""  #@param ["", "relief", "glow", "change"]
EVERY = 0  #@param [0, 1, 2, 4, 5, 8, 10, 15] {type:"raw"}
VARIABLE = "height"  #@param ["height", "temperature", "wind"]
LEVEL_HPA = 10  #@param [10, 50] {type:"raw"}
HEMISPHERE = "north"  #@param ["north", "south"]
MIN_MAGNITUDE = 6.0  #@param {type:"slider", min:2.5, max:8, step:0.5}
BOUNDARIES = "default"  #@param ["default", "none", "country", "admin1", "admin2"]
THEME = ""  #@param ["", "classic_dark", "paper_atlas", "ocean_deep", "blueprint", "risograph", "pastel_morning", "nordic_light", "sand_terracotta", "night_satellite", "mono_newspaper", "tropical", "ink_wash", "chalkboard"]
CHART = "auto"  #@param {type:"string"}
ICON = "auto"  #@param {type:"string"}
BACKGROUND = ""  #@param {type:"string"}
PALETTE = ""  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_VIDEO = False  #@param {type:"boolean"}
FULL_SIZE = False  #@param {type:"boolean"}
OUT_DIR = os.environ.get("GIS_OUT", "")          # output folder; "" = /content/out on Google Colab, ./out anywhere else

from gismaps import nb, themes                   # nb: show(), video(), STOP checks, PASS / FAIL; themes: the maps
from gismaps.themes import core, pick            # core: the code and command of a choice; pick: the map to tap

PRESET = "none"                                  # (this notebook never uses a ready-made map; the name only serves the line below)
pick.settings_from_env(globals())                # (tests set the form from outside: GIS_THEME_SETTINGS="TOPIC=seaice;MONTH=3")
nb.stop_unless(TOPIC in themes.TOPICS, f"TOPIC = {TOPIC!r}: choose one of {', '.join(themes.TOPICS)}")
OUTPUTS = tuple(k for k, on in (("poster", MAKE_POSTER), ("gif", MAKE_GIF), ("video", MAKE_VIDEO)) if on)
nb.stop_unless(len(OUTPUTS) > 0, "tick at least one of MAKE_POSTER, MAKE_GIF, MAKE_VIDEO")
OUT = nb.out_dir(OUT_DIR)
print("topic:", TOPIC, "| outputs:", ", ".join(OUTPUTS), "|", "FULL" if FULL_SIZE else "FAST", "| folder:", OUT)

# %% [markdown]
# ## 1 · A place on the map (optional)
# Tap the map to choose a point for a population, night-lights, animal or earthquake map. On Google Colab the tap is
# sent to Python and the place is named under the map; then run the cells below again (Runtime ▸ Run after). Anywhere
# else, copy the "lat, lon" shown under the map into `POINT`. The code loads the map (Leaflet on OpenStreetMap tiles);
# you write no JavaScript.

# %%
pick.pick_on_map(start=(15.0, 60.0), zoom=2, prompt="Tap the map to choose a point.")

# %% [markdown]
# ## 2 · Style: pick a look by its picture
# The same ready-made map (the world's earthquakes) in the topic's own look and in each of the thirteen themes. Find
# the picture you like, read the name above it, and put it in `THEME` in the form (empty keeps the own look). The next
# step then writes `theme="..."` into the code for you.

# %%
pick.look_gallery()

# %% [markdown]
# And the ready-made maps of your `TOPIC` in the looks that are on their pages of the site (one row per map; the first
# picture is the topic's own look). A look you like there works here with the same name in `THEME`.

# %%
pick.map_looks(TOPIC)
LOOK = {k: v for k, v in dict(theme=THEME, chart=CHART, icon=ICON, background=BACKGROUND, palette=PALETTE).items()
        if THEME and str(v).strip() not in ("", "auto")}
print("the look:", LOOK or "the topic's own")

# %% [markdown]
# ## 3 · Your choices as code
# The form is turned into the options of the chosen topic (an option left empty keeps the topic's own default).
# `themes.clean` then fills in the rest and refuses what cannot work, with a plain message, before anything is
# downloaded. The cell prints the same choice twice: as Python and as a command for a terminal.


# %%
def choices_from_form() -> dict:
    """The options of the chosen topic, from the form (empty values are left to the topic's defaults)."""
    point = pick.point(POINT)
    regions = set(core.REGIONS)
    if TOPIC == "population":
        c = dict(country="" if point else PLACE, point=point, span=SIZE or None, view=VIEW or None, years=YEARS or None, every=EVERY or None,
                 boundaries=BOUNDARIES)
        nb.stop_unless(bool(point) or PLACE.lower() not in regions, f"population needs a country or a point; PLACE = {PLACE!r} is a region")
    elif TOPIC == "economy":
        lights = INDICATOR.strip().lower() == "night_lights"
        nb.stop_unless(not lights or bool(point) or PLACE.lower() not in regions, "night_lights needs a country in PLACE (or a point)")
        nb.stop_unless(lights or PLACE.lower() in regions, f"an indicator map needs a region in PLACE (world, africa, asia ...); got {PLACE!r}")
        c = dict(indicator=INDICATOR, region=PLACE, years=YEARS or None, rank=RANK, boundaries=BOUNDARIES)
        if lights:
            c.update(point=point, span=SIZE or None, every=EVERY or None, view=VIEW if VIEW in ("glow", "change") else None)
    elif TOPIC == "animals":
        c = dict(study=STUDY, years=YEARS if YEARS and int(YEARS[:4]) < 2014 else "", months=MONTHS, point=point, span=SIZE or None)
    elif TOPIC == "vortex":
        c = dict(winter=WINTER, level=LEVEL_HPA, variable=VARIABLE, start=START, end=END)
    elif TOPIC == "seaice":
        c = dict(hemisphere=HEMISPHERE, month=MONTH, years=YEARS if YEARS and int(YEARS[:4]) >= 1978 else None)
    else:
        c = dict(region=PLACE, point=point, radius_km=SIZE or None, years=YEARS or None, min_magnitude=MIN_MAGNITUDE, boundaries=BOUNDARIES)
    c = {k: v for k, v in c.items() if v is not None}
    c["author"] = AUTHOR
    return c


try:
    CHOICES = themes.clean(TOPIC, choices_from_form())
except (ValueError, TypeError) as err:
    nb.stop_unless(False, str(err))
print("In Python:\n")
print(core.python_call(TOPIC, CHOICES, OUTPUTS, FULL_SIZE, look=LOOK))
print("\nIn a terminal:\n")
print(core.cli_command(TOPIC, CHOICES, OUTPUTS, FULL_SIZE, look=LOOK))

# %% [markdown]
# ### Make the video for any combination
# On the site every look of a ready-made map is a poster (the pictures in step 2), and a few maps have a film. A film
# of any combination is made here: choose the topic and its options (`TOPIC`, `PLACE`, `YEARS`, `INDICATOR`, `WINTER`,
# `MONTH`, `MIN_MAGNITUDE` ...), a look (`THEME`, optional `CHART`, `ICON`, `BACKGROUND`, `PALETTE`), tick
# `MAKE_VIDEO` (and `MAKE_GIF`) in the form and run the notebook again; `FULL_SIZE` gives the 1920 × 1080 film of the
# site instead of the quick 1280 × 720 one. The cell below prints the exact call and command of a film for your
# current choices, so you can also run it anywhere else. Example: `TOPIC = "seaice"`, `MONTH = 9`,
# `THEME = "nordic_light"`, `MAKE_VIDEO = True` gives the September sea-ice film in the nordic_light look.

# %%
FILM = ("timelapse",)                           # the time-lapse: one map, the periods in turn (= the film + its GIF)
print("A film of your choices, in Python:\n")
print(core.python_call(TOPIC, CHOICES, FILM, FULL_SIZE, look=LOOK))
print("\nIn a terminal:\n")
print(core.cli_command(TOPIC, CHOICES, FILM, FULL_SIZE, look=LOOK))

# %% [markdown]
# ## 4 · Make the map
# The call printed above, run here. A choice that cannot be drawn (a country with no values, a winter that is not in
# the store yet, a magnitude with no earthquakes) stops with a message that says what to change.

# %%
try:
    if LOOK:                                         # a theme: only the choices that differ from the defaults go to the Map Studio
        made = themes.make(TOPIC, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, **core._changed(TOPIC, CHOICES), **LOOK)
    else:
        made = themes.make(TOPIC, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, **CHOICES)
except (ValueError, OSError, ImportError) as err:
    nb.stop_unless(False, str(err))
print("data used:", (made.get("facts") or {}).get("data_version", "see the JSON record"))   # the exact data version of this map
if made["poster"]:
    nb.show(made["poster"])

# %%
if made["video"]:
    nb.video(made["video"])
if made["gif"]:
    pick.show_gif(made["gif"])
print("the numbers on the frame:", {k: v for k, v in list((made.get("facts") or {}).items())[:6]})

# %% [markdown]
# ### Up to three styles at once
# Your map (the choices of the form: topic, place, years, variable ...) in up to three looks. Put up to three names
# in `styles` (the list is printed below; the pictures are in step 2), or `"default"` for the topic's own look. Each
# style makes the poster, and the GIF and film too when `MAKE_VIDEO` / `MAKE_GIF` are ticked. A style that cannot
# draw your map (a light look on a map that keeps its own dark layout) is skipped with a message that names the
# styles that work.

# %%
styles = ["paper_atlas", "ocean_deep", "risograph"]   # pick up to 3 from LOOKS (printed above), or "default"

from gismaps.look import themes as look_themes   # the names of the looks

LOOKS = ["default", *look_themes.names()]
print("LOOKS:", ", ".join(LOOKS))
nb.stop_unless(all(st in LOOKS for st in styles), f"styles must come from LOOKS; got {styles}")
for st in styles[:3]:
    print(f"\n--- style {st!r} ---")
    try:
        if st == "default":                          # the topic's own look: every choice of the form
            made_st = themes.make(TOPIC, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, stem=f"style_default", **CHOICES)
        else:                                        # a look: only the choices that differ from the defaults, plus the look
            made_st = themes.make(TOPIC, outputs=OUTPUTS, fast=not FULL_SIZE, out_dir=OUT, stem=f"style_{st}",
                                  **core._changed(TOPIC, CHOICES), theme=st)
    except (ValueError, OSError, ImportError) as err:
        print("skipped:", err)
        continue
    if made_st["poster"]:
        nb.show(made_st["poster"])
    if made_st["video"]:
        nb.video(made_st["video"])

# %% [markdown]
# ## 5 · Worked examples: change this, get that
# Each cell changes one or two options of a call and draws the poster (a few seconds each; the second one reads 48
# small files the first time).
#
# **Example 1: another indicator.** Change `indicator` from electricity to the Internet, and the region to Asia: the
# same kind of map, a different story. Any World Bank code works in its place.

# %%
ex1 = themes.make("economy", indicator="internet", region="asia", years="2000-latest", rank="top", author=AUTHOR,
                  outputs=("poster",), out_dir=OUT, stem="example_1_internet_asia")
nb.show(ex1["poster"])
print("middle country:", ex1["facts"]["median_first"], "% in", ex1["facts"]["years"][0], "->", ex1["facts"]["median_last"], "% in", ex1["facts"]["years"][1])

# %% [markdown]
# **Example 2: another season.** The sea-ice map of September shows the summer minimum. Change `month` to 3 and the
# same code shows the winter maximum, which has shrunk far less.

# %%
ex2 = themes.make("seaice", hemisphere="north", month=3, author=AUTHOR, outputs=("poster",), out_dir=OUT, stem="example_2_seaice_march")
nb.show(ex2["poster"])
print("March: least ice in", ex2["facts"]["least"]["year"], "| trend", ex2["facts"]["trend_million_km2_per_decade"], "million km2 per decade")

# %% [markdown]
# **Example 3: another place and another threshold.** The world map of earthquakes uses magnitude 6 and above. Change
# `region` to a country and lower `min_magnitude` to 5.5: a closer map with more dots, still without a download.

# %%
ex3 = themes.make("quakes", region="Chile", min_magnitude=5.5, author=AUTHOR, outputs=("poster",), out_dir=OUT, stem="example_3_quakes_chile")
nb.show(ex3["poster"])
print(ex3["facts"]["earthquakes"], "earthquakes; the largest: M", ex3["facts"]["largest"][0]["magnitude"], "on", ex3["facts"]["largest"][0]["day"])

# %% [markdown]
# **Example 4: another look.** Add `theme="paper_atlas"` to a call and the same earthquakes are drawn as an atlas plate.

# %%
ex4 = themes.make("quakes", region="world", theme="paper_atlas", author=AUTHOR, outputs=("poster",), out_dir=OUT, stem="example_4_quakes_paper_atlas")
nb.show(ex4["poster"])

# %% [markdown]
# A choice that cannot work is refused before anything is drawn, with a message that names the way out:

# %%
for topic, bad in (("population", dict(country="Atlantis")), ("seaice", dict(month=13)), ("vortex", dict(level=30)),
                   ("economy", dict(indicator="NOT.A.CODE", region="world"))):
    try:
        themes.make(topic, outputs=("poster",), out_dir=OUT, **bad)
    except (ValueError, TypeError, OSError) as err:
        print(f"{topic} {bad}: {err}")

# %% [markdown]
# ## Check the outputs
# The cell checks that every output asked for exists and is what it should be, and prints PASS or FAIL per check.

# %%
import json

size = (3840, 2160) if FULL_SIZE else ((1920, 1080) if LOOK else (1280, 720))     # (a themed quick poster is 1920 x 1080)
record = json.loads(made["json"].read_text(encoding="utf-8"))
checks = [("the record of the choices exists", bool(record))]
if not LOOK:
    checks += [("the record names the author", record["author"] == (AUTHOR.strip() or None)),
               ("the recorded command names the topic", record["command"].startswith(f"python -m gismaps.themes {TOPIC} make"))]
if "poster" in OUTPUTS:
    checks.append((f"the poster is {size[0]} x {size[1]} px", made["poster"] is not None and nb.image_size(made["poster"]) == size))
if "video" in OUTPUTS:
    checks.append(("the video exists and is not empty", made["video"] is not None and made["video"].stat().st_size > 20_000))
if "gif" in OUTPUTS:
    checks.append(("the GIF exists and is not empty", made["gif"] is not None and made["gif"].stat().st_size > 20_000))
checks += [("the four example posters were drawn", all(e["poster"].exists() for e in (ex1, ex2, ex3, ex4)))]
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and videos of the output folder and offers them as one download; anywhere else it
# only says where they are.

# %%
nb.download(OUT)

# %% [markdown]
# ## Credits to keep
# Whatever you change, the frame keeps the credits of its data: GHS-POP R2023A (European Commission JRC, CC BY 4.0);
# World Bank Open Data (CC BY 4.0); the night-light series of Li, Zhou, Zhao and Zhao 2020 (CC BY 4.0); the Movebank
# Data Repository studies (CC0, with their citations); ERA5 (Copernicus Climate Change Service / ECMWF); the Sea Ice
# Index of NOAA / NSIDC; the USGS earthquake catalogue; Natural Earth; geoBoundaries where districts are drawn. Put
# your own name in `AUTHOR` for a map you made.
