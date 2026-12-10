# Looks and the Map Studio

The same data as an old atlas plate, a blueprint, a two-ink print or lights on a night map. A *look* has three parts
that are chosen separately: a **theme** (ground, colours, open fonts, frame, and data colours that read on that
ground), a **chart** beside the map that grows with the film's clock, and an **icon** on whatever moves.

**Gallery: <https://shammun.github.io/gis-map-tutorials/looks.html>** ·
**Map Studio: <https://shammun.github.io/gis-map-tutorials/studio.html>**

Maps created by Shammunul Islam.

| | What it is | Notebook |
|---|---|---|
| **Looks** | The thirteen themes, the fifteen chart kinds and the twenty-eight icons, then one map in the look you choose | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/explorers/08_looks_colab.ipynb) · [notebook](tutorials/explorers/08_looks.ipynb) · [.py](tutorials/explorers/08_looks.py) |
| **Map Studio** | Choose the explorer, the data, the place, the years and the look; the notebook prints the exact code, runs it and shows the poster, the GIF and the video, then walks through the code block by block | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/explorers/09_map_studio_colab.ipynb) · [notebook](tutorials/explorers/09_map_studio.ipynb) · [.py](tutorials/explorers/09_map_studio.py) |

## One call

```python
from gismaps import studio

studio.options()                 # the explorers
studio.options("cyclones")       # what one of them accepts: its data choices, the charts and icons that fit
made = studio.studio(explorer="cyclones", area="bay_of_bengal", years="1980-2025",
                     theme="paper_atlas", chart="ridgeline", icon="auto",
                     outputs=("poster", "gif", "video"))
print(studio.code(explorer="quakes", theme="night_satellite", chart="beeswarm")["python"])   # the code for any choices
```

```
python -m gismaps.studio options
python -m gismaps.studio make --explorer cyclones --area bay_of_bengal --theme paper_atlas --chart ridgeline --outputs poster,gif,video
python -m gismaps.look list
python -m gismaps.look make --variant whales_ocean_deep --outputs poster,gif,video --full
```

* `theme=` is a bundle; `background=` and `palette=` replace its kind of ground or its data colours.
* `chart=` must fit the data (a wind rose needs directions, a bump chart needs ranks over time). A choice that does
  not fit stops with a plain message before anything is drawn.
* `icon="auto"` is the explorer's own; the cyclone symbol turns anticlockwise north of the Equator and clockwise
  south of it.
* `author=` is the name in "Map created by ..." (default "Shammunul Islam"; `author=None` or `--no-author` for no
  line). The data credits always stay on the map.
* Without `fast=False` (`--full`) the outputs are quick small versions: a 1920 × 1080 poster and a 960 × 540 film.
  Full size is a 3840 × 2160 poster and a 1920 × 1080 film at 30 frames a second.
* In a film every track draws from its start to its end with a glowing head (`gismaps.look.track_draw`).

## What is in `gismaps.look`

| Module | What it holds |
|---|---|
| `themes` | thirteen themes (`themes.names()`): classic dark, paper atlas, ocean deep, blueprint, risograph, pastel morning, nordic light, sand & terracotta, night satellite, mono newspaper, tropical, ink & wash, chalkboard; eight kinds of ground; eleven one-direction palettes; contrast check |
| `charts` | ridgeline, year clock, horizon, stream, bump, waffle, beeswarm, sparklines, rose, slope, calendar, dumbbell, gauge, stacked areas, timeline: each takes plain arrays, a theme and `t` (0 to 1) |
| `icons` | twenty-eight icons drawn in this repository as matplotlib paths |
| `track_draw` | a track that grows along its length with a glowing head; many tracks one after another |
| `mapkit` | a themed frame (title, big number, credits, frame ornament), a themed base map (Natural Earth), the film writer |
| `scenes` | the studio's explorers: animals, cyclones, storm, population, economy, vortex, quakes, air, river, pressure, sea_ice |
| `variants` | thirteen ready-made designs (`python -m gismaps.look list`) |
| `studio` | `studio()`, `options()`, `validate()`, `code()`, `scene()`; also `python -m gismaps.studio` |
| `hooks` | the small door through which another explorer can offer `theme=`, `chart=` and `icon=` |

## Data and credits

Every picture carries its credit lines. Tropical-cyclone tracks: IBTrACS v04r01, NOAA NCEI (Knapp et al. 2010).
Tagged animals: Movebank Data Repository (CC0 1.0). Population: GHS-POP R2023A, European Commission JRC (CC BY 4.0).
Indicators: World Bank, World Development Indicators (CC BY 4.0). 10 hPa fields, pressure, wind and air trajectories:
ERA5, Copernicus Climate Change Service / ECMWF. Earthquakes: ANSS ComCat, U.S. Geological Survey (public domain).
River water: Sentinel-2 (contains modified Copernicus Sentinel data). Sea ice: Sea Ice Index, NSIDC / NOAA. Land,
coast and borders: Natural Earth (public domain). Fonts: SIL Open Font License 1.1 (`data/fonts/LICENCES.md`). Icons:
drawn for this repository (`data/icons/LICENCES.md`).

## Checks

```
python -m pytest -q tests/test_look.py
python tools/looks_site.py                    # the pictures and pages of the section
python tools/build_looks_notebooks.py         # the two notebooks and their Colab twins
python tools/check_looks.py --browser         # files, links, sizes; phone widths; the page's code against Python's
```
