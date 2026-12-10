# %% [markdown]
# # Make your own mountain film: any peak, any storm days
#
# **What this notebook makes.** The same kind of film as `12_avalanche` (the Himlung Himal avalanche of 27 September
# 2026), for **the mountain and the days you choose**: a 3-D film, a poster, a GIF and a page of 3-D pictures with
# layer buttons. The form below starts with the values of the Himlung film already filled in, so Run all works at
# once; change one value and run again to see what it does.
#
# **Free data, read by the notebook. No key, no account**: Copernicus DEM GLO-30 (heights), Sentinel-2 (satellite
# pictures), NOAA GFS analysis from dynamical.org (weather, since May 2021), OpenStreetMap (names), Natural Earth and
# geoBoundaries (borders). **All Python**: the 3-D terrain is drawn by a small numpy renderer.
#
# **Please keep it honest.** The slope map shows where a slab avalanche *can* start, never where one did. The snowfall
# is an estimate from a weather model with 27-km cells. The line drawn down to the point is an illustration from the
# heights. If your film is about an event in which people were hurt, check every fact against its source before you
# print it; a film made here has no facts card unless you add one (see the end of this notebook).
#
# Steps: settings → 1 the form → 2 the code for your choices → 3 make it → 4 style: pick a look by its picture →
# 5 change this, get that (three examples) → check → download.

# %% [markdown]
# ## Settings
# `MODE = "FAST"` (the default; right for free Google Colab): 60-m heights, 40-m satellite pictures, a film of
# 960 x 540 pixels at 15 frames a second. `MODE = "FULL"`: 30-m heights, 15-m satellite pictures, 1920 x 1080 at 30
# frames a second (about an hour and a half for a film on Colab's two processors).

# %%
import os
import sys

MODE = "FAST"  #@param ["FAST", "FULL"]
MODE = "FULL" if "--full" in sys.argv else os.environ.get("GIS_MODE", MODE)
OUT_DIR = os.environ.get("GIS_OUT", "")

from gismaps import nb
from gismaps.avalanche import make as mk
from gismaps.avalanche.project import nice_day

nb.stop_unless(MODE in ("FAST", "FULL"), f"MODE = {MODE!r} must be FAST or FULL")
OUT = nb.out_dir(OUT_DIR)
print(f"settings OK | mode: {MODE} | output folder: {OUT}")

# %% [markdown]
# ## 1 · The form: every option, and what changes if you change it
#
# **Place**
# * `PLACE`: the name printed on the film. If `LAT_LON` is empty the name is also looked up in OpenStreetMap.
#   *Change it → another mountain.*
# * `LAT_LON`: the summit as `lat, lon`. *Change it → the middle of the 3-D box moves; use it when the name finds the
#   wrong place.*
# * `POINT_LAT_LON`, `POINT_LABEL`: a place below the mountain (a camp, a village). *Change it → the red marker, the
#   storm chart and the illustrative line move there; the camera looks from it towards the summit. Empty → no line,
#   the chart is read at the summit.*
# * `RADIUS_KM`: half the east-west size of the 3-D box (the box is 2 × radius wide and 1.6 × radius deep).
#   *Larger → more mountains, smaller detail, a slower run.*
#
# **Days**
# * `EVENT_DAY`: the day the film is about. *Change it → another storm.* The weather store starts in May 2021.
# * `DAYS_BEFORE`, `DAYS_AFTER`: the days of weather shown before and after it. *More days → a longer chart; the
#   scenes keep their length.*
# * `S2_BEFORE_DAY`, `S2_AFTER_DAY`: empty = the notebook searches (the clear scene closest before the event, the first
#   clear one after it). *Give a day → the Sentinel-2 scene nearest to that day is used (within five days).*
#
# **Layers** (untick → that scene or element is left out)
# * `LAYER_PRECIPITATION`: rain and snow adding up over the region. *Off → the region scene only shows where the place is.*
# * `LAYER_SNOWFALL`: estimated snow adding up on the mountain, with the chart. *Off → that scene is dropped.*
# * `LAYER_SLOPE`: the 30° to 45° band and the illustrative line. *Off → that scene is dropped.*
# * `LAYER_SATELLITE`: the Sentinel-2 before/after swipe. *Off → that scene is dropped (and nothing is read from Sentinel-2).*
# * `LAYER_LABELS`: names of peaks and villages. *Off → only the point of interest is marked.*
#
# **Look**
# * `VERTICAL`: vertical exaggeration of the mountain (1 = true scale; it is printed on every picture).
#   *Larger → steeper-looking relief; keep 1 for high mountains, 1.5 to 2 for hills.*
# * `THEME`: ground, colours and fonts from `gismaps.look` (thirteen looks). *Change it → every frame changes look;
#   calm light looks suit this subject. Step 4 shows a picture of each, made from your own place.*
# * `BACKGROUND`: the kind of ground behind the terrain. *Empty → flat, in the theme's colour; `paper`, `wash`,
#   `gradient`, `grid`, `vignette`, `halftone`, `stars` → that texture.*
# * `PALETTE`: the colours of the rain and snow layers. *Empty → this film's blues; a palette of the look kit
#   (`sea`, `mako`, `viridis`, `cividis`, `ink`, ...) → those colours, light for little, dark for much.*
# * `CHART`: the chart of the storm scene. *`bars` → snow and rain per 3 hours; `timeline` → the running total as a
#   line with a playhead; `area_stack` → snow and rain as stacked areas.*
# * `ORIENTATION`: `landscape` (16:9) or `portrait` (9:16, for phones). *Changes the film only.*
# * `TZ_HOURS`, `TZ_NAME`: local time = UTC + hours. *Changes the clock on the storm scenes.*
# * `AUTHOR`: the name in "Map created by ...". *Empty → the line is left out.*
#
# **Outputs**: `MAKE_POSTER`, `MAKE_VIDEO`, `MAKE_GIF`, `MAKE_PAGE`. The film takes most of the time (about 15 minutes
# on Colab in FAST mode); the poster and the layer page take two to three minutes.

# %%
PLACE = "Himlung Himal"  #@param {type:"string"}
LAT_LON = "28.7723, 84.4218"  #@param {type:"string"}
POINT_LAT_LON = "28.7713, 84.3389"  #@param {type:"string"}
POINT_LABEL = "Himlung base camp"  #@param {type:"string"}
RADIUS_KM = 15  #@param {type:"slider", min:6, max:40, step:1}
EVENT_DAY = "2026-09-27"  #@param {type:"date"}
DAYS_BEFORE = 5  #@param {type:"slider", min:1, max:10, step:1}
DAYS_AFTER = 1  #@param {type:"slider", min:0, max:5, step:1}
S2_BEFORE_DAY = ""  #@param {type:"string"}
S2_AFTER_DAY = ""  #@param {type:"string"}
LAYER_PRECIPITATION = True  #@param {type:"boolean"}
LAYER_SNOWFALL = True  #@param {type:"boolean"}
LAYER_SLOPE = True  #@param {type:"boolean"}
LAYER_SATELLITE = True  #@param {type:"boolean"}
LAYER_LABELS = True  #@param {type:"boolean"}
VERTICAL = 1.0  #@param {type:"slider", min:0.5, max:3, step:0.25}
THEME = "nordic_light"  #@param ["nordic_light", "ink_wash", "paper_atlas", "pastel_morning", "sand_terracotta", "mono_newspaper", "tropical", "risograph", "classic_dark", "ocean_deep", "night_satellite", "blueprint", "chalkboard"]
BACKGROUND = ""  #@param ["", "flat", "gradient", "paper", "grid", "halftone", "wash", "vignette", "stars"]
PALETTE = ""  #@param ["", "sea", "mako", "viridis", "cividis", "ink", "blueprint", "plum", "moss", "sepia", "terracotta", "ember"]
CHART = "bars"  #@param ["bars", "timeline", "area_stack"]
ORIENTATION = "landscape"  #@param ["landscape", "portrait"]
TZ_HOURS = 5.75  #@param {type:"number"}
TZ_NAME = "Nepal time"  #@param {type:"string"}
AUTHOR = "Shammunul Islam"  #@param {type:"string"}
MAKE_POSTER = True  #@param {type:"boolean"}
MAKE_VIDEO = False  #@param {type:"boolean"}
MAKE_GIF = False  #@param {type:"boolean"}
MAKE_PAGE = True  #@param {type:"boolean"}
WORKERS = 2  #@param {type:"slider", min:1, max:8, step:1}


def lat_lon(text, what):
    """'28.77, 84.42' -> (28.77, 84.42); empty -> None; anything else stops with a plain message."""
    text = str(text).strip()
    if not text:
        return None
    try:
        a, b = (float(v) for v in text.replace(";", ",").split(",")[:2])
    except ValueError:
        nb.stop_unless(False, f'{what} = {text!r} could not be read: write it as "lat, lon", for example "28.7723, 84.4218"')
    nb.stop_unless(-90 <= a <= 90 and -180 <= b <= 180, f"{what}: latitude must be between -90 and 90, longitude between -180 and 180 (lat comes first)")
    return a, b


def choices():
    """Read the form into the arguments of ``make_avalanche``; stop with a plain message when a choice cannot work."""
    centre, point = lat_lon(LAT_LON, "LAT_LON"), lat_lon(POINT_LAT_LON, "POINT_LAT_LON")
    nb.stop_unless(bool(PLACE.strip()) or centre is not None, "give PLACE (a name) or LAT_LON")
    nb.stop_unless(str(EVENT_DAY)[:10] >= "2021-05-06", "EVENT_DAY must be 6 May 2021 or later: the weather store starts in May 2021")
    if point and centre:
        far = (((point[0] - centre[0]) * 111.2) ** 2 + ((point[1] - centre[1]) * 111.2 * 0.87) ** 2) ** 0.5
        nb.stop_unless(far < RADIUS_KM * 1.5, f"the point is {far:.0f} km from the summit, outside the box: move it closer or raise RADIUS_KM")
    layers = ["terrain"] + [k for k, on in (("precip", LAYER_PRECIPITATION), ("snow", LAYER_SNOWFALL), ("slope", LAYER_SLOPE),
                                            ("satellite", LAYER_SATELLITE), ("labels", LAYER_LABELS)) if on]
    outputs = [k for k, on in (("poster", MAKE_POSTER), ("video", MAKE_VIDEO), ("gif", MAKE_GIF), ("page", MAKE_PAGE)) if on]
    nb.stop_unless(bool(outputs), "tick at least one output")
    return dict(place=PLACE.strip() or None, lat=centre[0] if centre else None, lon=centre[1] if centre else None, event_day=str(EVENT_DAY)[:10],
                point=point, point_label=POINT_LABEL.strip(), days_before=int(DAYS_BEFORE), days_after=int(DAYS_AFTER),
                box_km=(2.0 * RADIUS_KM, 1.6 * RADIUS_KM), layers=tuple(layers), theme=THEME, vertical=float(VERTICAL), tz_hours=float(TZ_HOURS),
                tz_name=TZ_NAME.strip() or "UTC", s2_dates=(S2_BEFORE_DAY.strip(), S2_AFTER_DAY.strip()) if (S2_BEFORE_DAY.strip() or S2_AFTER_DAY.strip()) else (),
                orientation=ORIENTATION, background=BACKGROUND or None, palette=PALETTE or None, chart=CHART, outputs=tuple(outputs), mode=MODE,
                author=AUTHOR.strip() or None, workers=int(WORKERS))


def code_for(a):
    """The Python call and the command line for a set of choices, as text."""
    keys = ("lat", "lon", "event_day", "point", "point_label", "days_before", "days_after", "box_km", "layers", "theme", "vertical", "tz_hours",
            "tz_name", "s2_dates", "orientation", "background", "palette", "chart", "outputs", "mode", "author", "workers")
    lines = [f'    "{a["place"]}",'] + [f"    {k}={a[k]!r}," for k in keys]
    py = "from gismaps.avalanche import make_avalanche\n\nmade = make_avalanche(\n" + "\n".join(lines) + "\n)"
    spec = mk.build_spec(a["place"], None, a["lat"], a["lon"], a["event_day"], a["point"], a["point_label"], a["days_before"], a["days_after"],
                         a["box_km"], a["theme"], a["vertical"], a["tz_hours"], a["tz_name"], a["s2_dates"], a["background"], a["palette"], a["chart"],
                         log=lambda *_: None)
    return py, mk.command(spec, a["outputs"], a["mode"], None, a["author"], a["layers"], a["orientation"]) + f" --workers {a['workers']}"


args = choices()
print(f"{args['place']} | event day {nice_day(args['event_day'])} | box {args['box_km'][0]:g} km x {args['box_km'][1]:g} km | look: {args['theme']}")
print(f"layers: {', '.join(args['layers'])} | outputs: {', '.join(args['outputs'])} | film: {args['orientation']}")

# %% [markdown]
# ## 2 · The code for your choices
# The form only fills in the arguments of one function. This cell prints that call, and the same thing as one command
# line, so you can copy it into your own script.

# %%
try:
    py, cli = code_for(args)
except ValueError as err:
    nb.stop_unless(False, str(err))
print("Python:\n")
print(py)
print("\nCommand line:\n")
print(cli)

# %% [markdown]
# ## 3 · Make it
# `make_avalanche` reads the data (kept in `./gismaps_work/avalanche/`, so a second run with the same place reads
# nothing again), prints what it chose (the Sentinel-2 scenes with their cloud share near the point), and writes the
# outputs. The numbers printed at the end are the numbers on the pictures.

# %%
try:
    made = mk.make_avalanche(out_dir=OUT, **args)
except (ValueError, RuntimeError) as err:
    nb.stop_unless(False, str(err))
for n in made["notes"]:
    print("note:", n)
print("\nto make this again:", made["command"])
if made["poster"]:
    nb.picture(made["poster"], 760)
if made["video"]:
    nb.video(made["video"], width=960 if ORIENTATION == "landscape" else 420, max_mb=9)
if made["page"]:
    print("layer page:", made["page"])
print()
for k, v in made["numbers"].items():
    print(f"{k:18s} {v}")

# %% [markdown]
# ## Up to three styles at once
# Pick **up to three looks** from the list the cell prints (`LOOKS`), or `"default"` for the map's own look. The cell
# draws the map of your form (place, dates, fields, ...) once in each of them: a poster each, and a film each when
# `MAKE_VIDEO_STYLES` is ticked. Every other choice of the form stays as it is, so any combination works: another
# place, other fields or days, and three looks. The pictures of the looks are in the Style section above.

# %%
from gismaps.look import themes as look_themes   # STYLES_DONE_MARK

LOOKS = ["default"] + list(look_themes.names())
print("LOOKS:", ", ".join(LOOKS), "  (default = nordic_light, the film's own look)")
styles = ["paper_atlas", "ocean_deep", "risograph"]   # pick up to 3 from LOOKS (printed above), or "default"
MAKE_VIDEO_STYLES = False  #@param {type:"boolean"}

unknown = [s for s in styles if s not in LOOKS]
nb.stop_unless(1 <= len(styles) <= 3 and not unknown, f"choose 1 to 3 names from LOOKS; not known: {unknown}")
styled = {}
for s in styles:
    kw = dict(args, theme="nordic_light" if s == "default" else s, outputs=("poster", "video") if MAKE_VIDEO_STYLES else ("poster",))
    styled[s] = mk.make_avalanche(out_dir=OUT, **kw)
    print(f"{s}: {styled[s]['command']}")
    nb.picture(styled[s]["poster"], 760)
    if styled[s].get("video"):
        nb.video(styled[s]["video"], width=960, max_mb=9)

# %% [markdown]
# ## 4 · Style: pick a look by its picture
# The look kit of this collection (`gismaps.look`) has thirteen themes. The cell draws the storm scene of **your**
# film once in each of them (nothing is read again; about a minute) and lays the pictures side by side with the value
# to type above each. Pick one, then:
#
# * set `LOOK` below to its name and run this cell again: it prints the code and the command with that look filled
#   in, and shows the poster-size picture of that look;
# * or set `THEME` in the form of step 1 to the same name and run steps 1 to 3 again to make all outputs in that look.
#
# `BACKGROUND`, `PALETTE` and `CHART` of step 1 are applied to these pictures too, so you can see them here first.
# The same pictures for the Himlung film are on the explorer page of the site.
#
# **The Himlung film in four looks** (the gallery's own variants; each picture is the poster made with that `THEME`):
#
# | `nordic_light` (default) | `ink_wash` | `paper_atlas` | `sand_terracotta` |
# |---|---|---|---|
# | ![nordic_light](https://shammun.github.io/gis-map-tutorials/media/explore/avalanche_himlung_2026_poster_800.jpg) | ![ink_wash](https://shammun.github.io/gis-map-tutorials/media/explore/avalanche_himlung_2026_ink_wash_poster_800.jpg) | ![paper_atlas](https://shammun.github.io/gis-map-tutorials/media/explore/avalanche_himlung_2026_paper_atlas_poster_800.jpg) | ![sand_terracotta](https://shammun.github.io/gis-map-tutorials/media/explore/avalanche_himlung_2026_sand_terracotta_poster_800.jpg) |

# %%
LOOK = "ink_wash"  #@param ["nordic_light", "ink_wash", "paper_atlas", "pastel_morning", "sand_terracotta", "mono_newspaper", "tropical", "risograph", "classic_dark", "ocean_deep", "night_satellite", "blueprint", "chalkboard"]

P = made["project"]
stills = mk.look_stills(P, OUT / "looks", size=(480, 270), author=args["author"])
nb.picture(mk.look_sheet(stills, cols=3), 960)
styled = dict(args, theme=LOOK)
py_s, cli_s = code_for(styled)
print(f'\nwith theme="{LOOK}":\n')
print(cli_s)
big = mk.look_stills(P, OUT / "looks_big", themes=[LOOK], size=(960, 540), author=args["author"])
nb.picture(big[LOOK], 900)

# %% [markdown]
# ## The film of any combination
# The Himlung film is shown in four looks above as **posters**; the gallery also has two of them as short films
# (`ink_wash`, `paper_atlas`). Any combination (place, days, layers, look, orientation) can be made as a film: tick
# `MAKE_VIDEO` in the form of step 1 and run steps 1 to 3, or use the cell below. `scenes` makes a shorter cut (any of open,
# region, mountain, storm, slope, satellite, close); leave it out for the whole film. Off by default
# (`MAKE_EXAMPLE_FILM = False`) so that Run all stays quick.

# %%
MAKE_EXAMPLE_FILM = False  #@param {type:"boolean"}

film_code = """made_film = mk.make_avalanche(preset="himlung_2026", theme="sand_terracotta", outputs=("video", "gif"), mode="FAST",
                              scenes=("mountain", "storm", "slope"), out_dir=OUT)"""
print(film_code)                                           # the code: change any value and run the cell again
if MAKE_EXAMPLE_FILM:
    exec(film_code)
    nb.video(made_film["video"], max_mb=16.0 if nb.in_colab() else 0.0)
else:
    print("\n(tick MAKE_EXAMPLE_FILM to run it; the same with the command line:)\n"
          "python -m gismaps.avalanche make --preset himlung_2026 --theme sand_terracotta --outputs video,gif --size FAST --scenes mountain,storm,slope")

# %% [markdown]
# ## 5 · Change this, get that: three examples
#
# **Example A · another Himalayan peak, the same storm.** Manaslu (8,163 m) stands about 25 km south-east of Himlung
# and was hit by the same storm of late September 2026. Three values change in the form:
#
# | Form value | Himlung (default) | Manaslu |
# |---|---|---|
# | `PLACE` | `Himlung Himal` | `Manaslu` |
# | `LAT_LON` | `28.7723, 84.4218` | `28.5497, 84.5597` |
# | `POINT_LAT_LON`, `POINT_LABEL` | `28.7713, 84.3389`, `Himlung base camp` | `28.5847, 84.6440`, `Samagaon` |
#
# The cell below makes that poster (two to three minutes: new heights, weather and satellite pictures are read).
#
# **Example B · the same mountain, another date.** Set `EVENT_DAY` to another day, for example `2025-10-06`, and
# leave everything else: the terrain is reused from the work folder, the weather and the Sentinel-2 pair are read for
# the new days, and the storm chart shows that week instead. A quiet week gives an almost empty chart; that is a
# result too.
#
# **Example C · the same film for a phone, in another look.** Set `ORIENTATION = "portrait"`,
# `THEME = "ink_wash"` and tick `MAKE_VIDEO`: the scenes are the same, the frame is 9:16 and the ground, colours and
# fonts change. Nothing new is read.
#
# Set `RUN_EXAMPLE_A = False` to skip the example.

# %%
RUN_EXAMPLE_A = True  #@param {type:"boolean"}

example = dict(args, theme=THEME, place="Manaslu", lat=28.5497, lon=84.5597, point=(28.5847, 84.6440), point_label="Samagaon", outputs=("poster",),
               s2_dates=(), orientation="landscape")
py_a, cli_a = code_for(example)
print(cli_a)
made_a = None
if RUN_EXAMPLE_A:
    try:
        made_a = mk.make_avalanche(out_dir=OUT, **example)
        nb.picture(made_a["poster"], 760)
        for k, v in made_a["numbers"].items():
            print(f"{k:18s} {v}")
    except (ValueError, RuntimeError) as err:
        print("the example could not be made:", err)

# %% [markdown]
# ## A facts card for your own film (optional)
# The Himlung film ends with a card of facts, each with its source. Your own film ends with the data credits only. To
# add a card, give `Spec.facts` a dictionary like the one in `gismaps/avalanche/presets.py`:
#
# ```python
# from gismaps.avalanche import presets
# presets.PRESETS["my_event"] = dict(name=..., lat=..., lon=..., event_day=..., point=..., point_label=...,
#     facts=dict(headline="...", lines=["one checked fact per line", "..."],
#                sources=["who reported it, and when"], remembrance="", position_note=""))
# made = mk.make_avalanche(preset="my_event", outputs=("video",))
# ```
#
# Write only what a named source reports, give the source, and say so where sources disagree.

# %% [markdown]
# ## Check the outputs

# %%
num = made["numbers"]
checks = [("the heights were read (the summit is above the lowest point of the box)", num["summit_m"] > 0),
          ("between 1% and 80% of the box is 30-45 degrees steep", 0.01 < num["steep_band_share"] < 0.8)]
if "precip_mm" in num:
    checks.append(("snow is not more than all precipitation", num["snow_mm"] <= num["precip_mm"] + 0.1))
if "s2_before" in num:
    checks.append(("the satellite scene before is older than the one after", num["s2_before"].split("_")[2] < num["s2_after"].split("_")[2]))
if made["poster"]:
    checks += [("the poster exists", made["poster"].exists()), ("the poster is 2000 x 2828 px", nb.image_size(made["poster"]) == (2000, 2828))]
if made["video"]:
    checks.append(("the film exists and is under 15 MB", made["video"].exists() and 300_000 < made["video"].stat().st_size < 15e6))
if made["gif"]:
    checks.append(("the GIF is under 5 MB", made["gif"].stat().st_size < 5e6))
if made["page"]:
    checks.append(("the layer page is written", made["page"].exists()))
checks.append(("a picture of every look was drawn", len(stills) == 13 and all(p.exists() for p in stills.values())))
if made_a is not None:
    checks.append(("example A: the poster of the other peak exists", made_a["poster"].exists()))
    checks.append(("example A: a different place gives different heights", made_a["numbers"]["summit_m"] != num["summit_m"]))
nb.verify(checks)

# %% [markdown]
# ## Download (Google Colab)
# On Colab this zips the pictures and the film of the output folder and offers them as one download; anywhere else it
# only says where they are. Set `DOWNLOAD = False` to skip it.

# %%
DOWNLOAD = True  #@param {type:"boolean"}
if DOWNLOAD:
    nb.download(OUT)
