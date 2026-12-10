# %% [markdown]
# # The Himlung Himal avalanche of 27 September 2026: the 3-D film, reproduced step by step
#
# **What this notebook makes.** The film of the gallery, exactly: about 45 seconds on the avalanche that buried the
# base camp of Himlung Himal, Nepal, on 27 September 2026, with its poster, its GIF and its page of 3-D pictures.
# Fifteen expedition workers died and one was still missing in the latest reports found; the film is made with that in
# mind: facts with their sources, no pictures of people, and a line of remembrance.
#
# **To make the same kind of film for another mountain or another date**, use the second notebook,
# `12_avalanche_custom` ("Make your own"): it starts from these defaults and has a form for every option.
#
# **Everything is free data, read by this notebook. No key, no account.**
#
# | Layer | Source | What it gives |
# |---|---|---|
# | Heights | Copernicus DEM GLO-30 (30-m grid, files on AWS) | the 3-D terrain, slope angles |
# | Satellite pictures | Sentinel-2 L2A (Earth Search catalogue, files on AWS) | the mountain before and after, snow cover |
# | Weather | NOAA GFS analysis, hourly, 27-km cells (dynamical.org) | rain and snow of the storm days |
# | Names | OpenStreetMap (Overpass) | peaks, villages, the camp |
# | Borders | Natural Earth, geoBoundaries | country lines, the district |
#
# **It is all Python.** No graphics card, no 3-D package and no JavaScript: `gismaps.avalanche.render3d` is about 250
# lines of numpy. The height grid becomes points in space; a camera turns each point into a place on the picture; the
# points are painted from far to near, so the nearest wins. Any picture laid on the grid (shaded relief, slope classes,
# snowfall, a satellite image) is then read through that view. The film is the same block of ground seen again and
# again with a different layer on it, as in the block-diagram recipe of this collection.
#
# **What is not literal** is said on the pictures themselves: the snowfall is an estimate from a weather model whose
# cells are about 27 km wide; the slope map shows where a slab avalanche *can* start, not where one did; and the line
# drawn down to the camp is an illustration worked out from the heights, because no report says where the avalanche
# released.
#
# Steps: settings → 1 the event → 2 read the data → 3 the terrain in 3-D → 4 the storm → 5 the steep slopes → 6 before
# and after from space → 7 make the outputs → check → download.

# %% [markdown]
# ## Settings
# `MODE = "FAST"` (the default; right for free Google Colab): 60-m heights, 40-m satellite pictures, a film of
# 960 x 540 pixels at 15 frames a second. It is the same film as the one in the gallery, scene for scene, at half the
# size; it takes about 15 minutes on Colab. `MODE = "FULL"` makes the gallery's 1920 x 1080 film at 30 frames a second
# (about an hour and a half on Colab's two processors).

# %%
import os
import sys

MODE = "FAST"  #@param ["FAST", "FULL"]
MODE = "FULL" if "--full" in sys.argv else os.environ.get("GIS_MODE", MODE)
OUT_DIR = os.environ.get("GIS_OUT", "")

import numpy as np

from gismaps import nb
from gismaps.avalanche import make as mk
from gismaps.avalanche import presets, sources, terrain
from gismaps.avalanche.film import Movie
from gismaps.avalanche.project import Project, nice_day
from gismaps.avalanche.render3d import Camera, render

nb.stop_unless(MODE in ("FAST", "FULL"), f"MODE = {MODE!r} must be FAST or FULL")
OUT = nb.out_dir(OUT_DIR)
print(f"settings OK | mode: {MODE} | output folder: {OUT} | presets: {', '.join(presets.names())}")

# %% [markdown]
# ## 1 · The event
# Every choice of this film is fixed in the preset `himlung_2026` (`gismaps/avalanche/presets.py`): the summit, the
# camp (the point named "Himlung Base Camp" in OpenStreetMap; the reports give no coordinates), the event day, the
# seven days of weather, the 30 km by 24 km box, the look, and the two Sentinel-2 scenes by name. That is what makes
# the film the same on every run. The cell prints the choices and the one call that makes everything; the rest of the
# notebook does the same thing step by step, so that every picture can be looked at on the way.
#
# `AUTHOR` is the name in the line "Map created by ..." on every picture; empty leaves the line out.

# %%
PRESET = "himlung_2026"
AUTHOR = "Shammunul Islam"  #@param {type:"string"}

author = AUTHOR.strip() or None
layers = mk.LAYERS
spec = mk.build_spec(preset=PRESET)
print(f"{spec.name} at {spec.lat:.4f}, {spec.lon:.4f} | event day {nice_day(spec.event_day)} | weather {spec.days[0]} to {spec.days[1]}")
print(f"box {spec.box_km[0]:g} km x {spec.box_km[1]:g} km | point: {spec.point_label} {spec.point} | look: {spec.theme}")
print(f"Sentinel-2 scenes: {spec.s2_ids[0]} (before), {spec.s2_ids[1]} (after)")
print("\nPython:\n")
print(f'from gismaps.avalanche import make_avalanche\nmade = make_avalanche(preset="{PRESET}", outputs=("poster", "video", "gif", "page"), mode="{MODE}", author={author!r})')
print("\nCommand line:\n")
print(mk.command(spec, ("poster", "video", "gif", "page"), MODE, PRESET, author))

# %% [markdown]
# ## 2 · Read the data
# `Project` reads every input for the box and the days, and keeps each one as a small file in the work folder
# (`./gismaps_work/avalanche/`), so running the cell again reads nothing twice.
#
# * **Heights**: only the part of each one-degree tile of the Copernicus DEM that the box touches is read.
# * **Region**: ETOPO 2022 at 1.8 km for the wide view.
# * **Weather**: three fields of the GFS analysis (precipitation, 2-m temperature, surface pressure), hourly.
# * **Satellite**: for the preset the two Sentinel-2 scenes are named, so every run shows the same pictures. For your
#   own place the catalogue is searched: the cloud share is measured around the point for every scene, the clear scene
#   closest before the event and the first clear one after it are taken. The lines printed show that choice.
# * **Names and borders**: OpenStreetMap, Natural Earth, geoBoundaries.
#
# If a server does not answer, the preset falls back to the reduced copy shipped with the repository and says so.

# %%
try:
    P = Project(spec, fast=MODE == "FAST", layers=tuple(layers))
except (ValueError, RuntimeError) as err:
    nb.stop_unless(False, str(err))
for n in P.notes:
    print("note:", n)
print(f"\nheights: {P.T.shape[1]} x {P.T.shape[0]} points, one every {P.T.dx:.0f} m, from {P.T.z.min():,.0f} to {P.T.z.max():,.0f} m")
print(f"place from open boundaries: {sources.text(P.admin['municipality']) or '-'}, {P.district or '-'}, {P.country}")

# %% [markdown]
# ## 3 · The terrain in 3-D
# Three small steps, the heart of the whole film:
#
# 1. `P.relief(P.T)` makes the **texture**: a quiet colour by height, times a hillshade (light from the north-west).
# 2. `Camera(...)` says where the eye is: `azimuth` is the compass direction it looks towards, `tilt` how far it looks
#    down, `distance` how far away it stands. `render` paints the height points from far to near.
# 3. `view.drape(texture)` reads the texture through that view. The same view can carry any other texture.
#
# The camera below is the film's own main camera (`movie.cam_main`): it looks from the point of interest towards the
# summit. Change `azimuth` or `tilt` and run the cell again to look from somewhere else.

# %%
movie = Movie(P, size=(960, 540), fps=15, ss=2, author=author)       # the film object also holds the cameras and the labels
cam = movie.cam_main
print(f"camera: looks towards {cam.azimuth % 360:.0f} degrees, {cam.tilt:.0f} degrees down, from {cam.distance / 1000:.0f} km")
view = render(P.T, cam, size=(960, 540), ss=2)                       # ss=2: worked out twice as large, averaged down
texture = P.relief(P.T)                                              # shaded relief as a picture on the height grid
picture = view.drape(texture, background=movie.bg, haze=0.3, haze_colour=movie.bg)
nb.picture(picture, 900)
print(f"vertical exaggeration: x{P.T.vertical:g}" + (" (true scale)" if P.T.vertical == 1 else ""))

# %% [markdown]
# ## 4 · The storm
# The weather model gives precipitation for cells about 27 km wide, far wider than a valley. To say how much of it fell
# as snow on the real ground, the air temperature there is estimated from the model's 2-m temperature with a fixed
# lapse rate of 6.5 °C per kilometre of height difference between the model's smooth ground and the real ground.
# Precipitation counts as **snow where that temperature is at or below 1 °C** (`terrain.snowfall`). It is an estimate,
# and the film says so.
#
# The cell prints the totals at the point and draws the estimated snow total on the mountain.

# %%
if P.series is not None:
    s = P.series
    print(f"at {spec.point_label or spec.name} ({s['z']:,.0f} m; the model's ground there is at {float(s['zs']):,.0f} m):")
    print(f"  precipitation {spec.days[0]} to {spec.days[1]}: {s['total']:,.0f} mm of water, of which about {s['snow_total']:,.0f} mm as snow")
    print(f"  estimated air temperature at the ground: {s['t'].min():.1f} to {s['t'].max():.1f} degC")
    day = np.array([P.local(h).strftime('%d %b') for h in s["time"]])
    for d in dict.fromkeys(day):
        print(f"  {d}: {s['precip'][day == d].sum():6.1f} mm")
    nb.picture(movie.still("snow"), 900)
else:
    print("no weather layer for this run")

# %% [markdown]
# ## 5 · The steep slopes
# Most slab avalanches start on slopes between about **30° and 45°**: flatter slopes rarely slide, steeper ones shed
# new snow in small amounts before a thick slab can form. `terrain.slope_aspect` turns the heights into slope angles;
# the picture colours the band in three classes.
#
# **The line is an illustration.** `terrain.line_to_point` looks for the steepest way down from a slope of the band to
# the point: every cell of the grid points to its lowest neighbour, and the cells that drain to the point are followed
# uphill. It shows how snow released above can reach a place below. It is not an observation of the avalanche.

# %%
slope, aspect = terrain.slope_aspect(P.T.z, P.T.dx, P.T.dy)
band = terrain.steep_band(slope)
print(f"{band.mean() * 100:.0f}% of the box lies between 30 and 45 degrees")
if "slope" in P.layers:
    nb.picture(movie.still("slope"), 900)
if P.line is not None:
    L = P.line
    print(f"illustrative line: starts on a {L['start_slope']:.0f} degree slope, falls {L['drop']:,.0f} m over {L['length']:,.0f} m, "
          f"ends {L['miss']:,.0f} m from the point")

# %% [markdown]
# ## 6 · Before and after from space
# Two Sentinel-2 pictures in true colour, laid on the same 3-D view. Snow is counted with the usual index
# (NDSI = (green − short-wave infrared) / (green + short-wave infrared) above 0.4) on the ground the scene
# classification calls clear.

# %%
if P.s2 is not None:
    for tag in ("before", "after"):
        print(f"{tag}: {sources.text(P.s2['id_' + tag])} · {nice_day(sources.text(P.s2['date_' + tag]))} · cloud near the point "
              f"{float(P.s2['cloud_' + tag]) * 100:.0f}% · snow on {float(P.s2['snow_' + tag]) * 100:.0f}% of the clear ground")
    nb.picture(np.hstack([movie.still("before", labels=False), movie.still("after", labels=False)]), 960)
else:
    print("no satellite layer for this run")

# %% [markdown]
# ## 7 · Make the outputs
# One call, `make_avalanche`, with the preset. It reuses what step 2 read.
#
# * **poster**: 2000 x 2828 pixels.
# * **video**: seven scenes: the globe, the region with the storm adding up, the mountain, the snow hour by hour with
#   a chart, the steep slopes and the illustrative line, the satellite swipe, the closing card.
# * **gif**: a small copy of the film (under 5 MB).
# * **page**: a web page of 3-D pictures with layer and view buttons (plain HTML and CSS written by Python).
#
# `WORKERS` is the number of processes that make film frames at the same time (2 suits free Colab).
#
# **Where the film is defined**, if you want to read or change it: `gismaps/avalanche/film.py`. `SCENES` at the top
# lists the scenes with their seconds; `Movie._cameras` sets the three cameras the film moves between; each scene is
# one method (`scene_region`, `scene_storm`, ...). Nothing else decides what a frame shows.

# %%
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_VIDEO = True  #@param {type:"boolean"}
MAKE_GIF = True  #@param {type:"boolean"}
MAKE_PAGE = True  #@param {type:"boolean"}
WORKERS = 2  #@param {type:"slider", min:1, max:8, step:1}

outputs = [k for k, on in (("poster", MAKE_POSTER), ("video", MAKE_VIDEO), ("gif", MAKE_GIF), ("page", MAKE_PAGE)) if on]
nb.stop_unless(bool(outputs), "tick at least one output")
try:
    made = mk.make_avalanche(preset=PRESET, outputs=outputs, mode=MODE, out_dir=OUT, author=author, workers=WORKERS)
except (ValueError, RuntimeError) as err:
    nb.stop_unless(False, str(err))
print("\nto make this again:", made["command"])
if made["poster"]:
    nb.picture(made["poster"], 760)
if made["video"]:
    nb.video(made["video"], width=960, max_mb=9)
if made["page"]:
    print("layer page:", made["page"])

# %% [markdown]
# ## The numbers behind the pictures
# Every number a picture prints, and for a preset the facts with their sources.

# %%
for k, v in made["numbers"].items():
    print(f"{k:18s} {v}")
if made["facts"]:
    print("\nfacts on the closing card:")
    for ln in made["facts"]["lines"]:
        print(" -", ln)
    print("sources:", "; ".join(made["facts"]["sources"]))
    print(made["facts"]["position_note"])

# %% [markdown]
# ## Check the outputs

# %%
num = made["numbers"]
checks = [("the heights were read (the summit is above the point)", num["summit_m"] > (num["point_m"] or 0)),
          ("between 5% and 70% of the box is 30-45 degrees steep", 0.05 < num["steep_band_share"] < 0.7)]
if P.series is not None:
    checks.append(("the film has the seven scenes and lasts 45 seconds", made["video"] is None or abs(Movie(P, (960, 540), 15, 1).n / 15 - 45.0) < 0.2))
    checks.append(("the weather has an hour for every hour of the span", P.gfs["time"].size == (spec.days_before + spec.days_after + 1) * 24))
    checks.append(("snow is not more than all precipitation", num["snow_mm"] <= num["precip_mm"] + 0.1))
if P.s2 is not None:
    checks.append(("the satellite scene before is before the event, the one after is after", num["s2_before"][10:18] < spec.event_day.replace("-", "") < num["s2_after"][10:18]))
checks.append(("the preset shows the two named Sentinel-2 scenes", (num["s2_before"], num["s2_after"]) == tuple(spec.s2_ids)))
if made["poster"]:
    checks += [("the poster exists", made["poster"].exists()), ("the poster is 2000 x 2828 px", nb.image_size(made["poster"]) == (2000, 2828))]
if made["video"]:
    checks.append(("the film exists and is not empty", made["video"].exists() and made["video"].stat().st_size > 300_000))
    checks.append(("the film is under 15 MB", made["video"].stat().st_size < 15e6))
if made["gif"]:
    checks.append(("the GIF is under 5 MB", made["gif"].stat().st_size < 5e6))
if made["page"]:
    checks.append(("the layer page is written", made["page"].exists()))
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and the film of the output folder and offers them as one download; anywhere else it
# only says where they are. Set `DOWNLOAD = False` to skip it.

# %%
DOWNLOAD = True  #@param {type:"boolean"}
if DOWNLOAD:
    nb.download(OUT)
