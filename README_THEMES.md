# World in motion: every command

Maps of things that change: where people live, how economies grow, how animals travel, how the polar vortex breaks down, how the Arctic ice shrinks, where the Earth quakes. Each one is a poster, a GIF and a short video, made by one command on open data that needs no key and no account.

Install (Python 3.10 or newer; no key, no account):

```
pip install "gismaps[themes] @ git+https://github.com/shammun/gis-map-tutorials"
```

From a clone of the repository: `pip install -e ".[themes]"`. List the topics and the choices of one topic:

```
python -m gismaps.themes list
python -m gismaps.themes population list
```

Every ready-made map of the site is made by one of the commands below (add `--full` for the size on the site: poster 3840 × 2160, video 1920 × 1080). Next to each picture the code writes a JSON file with the parameters, the command and the numbers printed on the frame; the copies for the site are in `docs/media/themes/`. `python tools/check_themes.py --presets` runs every recorded command again in a fresh virtual environment.

**Newest data.** Sea ice, World Bank indicators, night lights and earthquakes grow every month or year. Without a preset their years end at `latest` (for example `--years 1990-latest`): the newest data on record when you run the command, and the frame, the JSON record (`data_version`) and the notebooks say which version was used. A ready-made map keeps the years recorded on the site, for an exact copy; add `--data latest` to make the same map up to the newest data (`DATA = "latest"`, the default in the notebooks).

**Looks.** Every ready-made map is on the site in its own look and in three themes, as posters; the item page lets you pick one and shows its command (`--theme <name>`), which makes the poster, the GIF and the film of that look. A few looks also have their film on the site. `python tools/check_themes_combos.py` runs nine representative combinations of choices at FAST size (posters and short test clips).

**Make your own** (Choose a topic and fill in its options (any World Bank indicator, any country, any winter, any years, your name in the credit line): the notebook writes the code and the command for your choice, runs it and shows the result, with three worked examples.) `tutorials/themes/07_world_custom.py` · [notebook](tutorials/themes/07_world_custom.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/07_world_custom_colab.ipynb). Every map carries the credit line "Map created by Shammunul Islam"; `--author "Your Name"` changes it and `--no-author` leaves it out.

## 1 · Population change

Where the people of a country live, every five years from 1975 to 2030: lit terraces of people per km², a counter, and a change map centred on zero.

Tutorial: `tutorials/themes/01_population.py` · [notebook](tutorials/themes/01_population.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/01_population_colab.ipynb) · [explorer page](https://shammun.github.io/gis-map-tutorials/explore-population.html)

| Ready-made map | Command | Parameters |
|---|---|---|
| Where the people of Bangladesh live, 1975 to 2030 | `python -m gismaps.themes population make --preset bangladesh --outputs poster,gif,video --full` | [JSON](docs/media/themes/population_bangladesh.json) |
| Where the people of Nigeria live, 1975 to 2030 | `python -m gismaps.themes population make --preset nigeria --outputs poster,gif,video --full` | [JSON](docs/media/themes/population_nigeria.json) |
| Bangladesh: more or fewer people per km² than in 1975 | `python -m gismaps.themes population make --preset bangladesh_change --outputs poster,gif,video --full` | [JSON](docs/media/themes/population_bangladesh_change.json) |

The same from the tutorial script: `python tutorials/themes/01_population.py --preset bangladesh --outputs poster,gif,video --full`.

Data: GHS-POP R2023A, Global Human Settlement Layer population grid 1975-2030, European Commission Joint Research Centre (CC BY 4.0; cite Schiavina, Freire, Carioli and MacManus (2023), doi:10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE); Natural Earth land, coast, borders and places (public domain); Boundary lines of districts: geoBoundaries gbOpen (drawn on country maps) (each layer under its own open licence, named on the frame (most are CC BY 4.0); cite Runfola et al. (2020)).

## 2 · Economic activity and indicators

Any World Bank indicator as an animated country map beside a bar-chart race, and a country's lights at night year by year.

Tutorial: `tutorials/themes/02_economy.py` · [notebook](tutorials/themes/02_economy.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/02_economy_colab.ipynb) · [explorer page](https://shammun.github.io/gis-map-tutorials/explore-economy.html)

| Ready-made map | Command | Parameters |
|---|---|---|
| GDP per person, country by country, 1990 to 2023 | `python -m gismaps.themes economy make --preset gdp_world --outputs poster,gif,video --full` | [JSON](docs/media/themes/economy_gdp_world.json) |
| Who has electricity: Africa, 2000 to 2023 | `python -m gismaps.themes economy make --preset electricity_africa --outputs poster,gif,video --full` | [JSON](docs/media/themes/economy_electricity_africa.json) |
| Bangladesh at night, 1992 to 2024 | `python -m gismaps.themes economy make --preset lights_bangladesh --outputs poster,gif,video --full` | [JSON](docs/media/themes/economy_lights_bangladesh.json) |

The same from the tutorial script: `python tutorials/themes/02_economy.py --preset gdp_world --outputs poster,gif,video --full`.

Data: World Bank Open Data: World Development Indicators, read from the Indicators API (CC BY 4.0); Harmonised DMSP + VIIRS night lights 1992-2024 (Li, Zhou, Zhao and Zhao 2020), figshare (CC BY 4.0; cite Li et al., Scientific Data 7, 168 (2020)); Natural Earth land, coast, borders and places (public domain); Boundary lines of districts: geoBoundaries gbOpen (drawn on country maps) (each layer under its own open licence, named on the frame (most are CC BY 4.0); cite Runfola et al. (2020)).

## 3 · Animal movement

Tagged vultures, ospreys and humpback whales: every tracked year on one calendar, the tracks adding up as light, with the distance travelled a day in each month.

Tutorial: `tutorials/themes/03_animals.py` · [notebook](tutorials/themes/03_animals.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/03_animals_colab.ipynb) · [explorer page](https://shammun.github.io/gis-map-tutorials/explore-animals.html)

| Ready-made map | Command | Parameters |
|---|---|---|
| A year of turkey vultures: tracks across the Americas | `python -m gismaps.themes animals make --preset turkey_vultures --outputs poster,gif,video --full` | [JSON](docs/media/themes/animals_turkey_vultures.json) |
| A year of humpback whales: from the Great Barrier Reef to the Antarctic ice | `python -m gismaps.themes animals make --preset humpback_whales --outputs poster,gif,video --full` | [JSON](docs/media/themes/animals_humpback_whales.json) |
| A year of ospreys: from North America to the Amazon | `python -m gismaps.themes animals make --preset ospreys --outputs poster,gif,video --full` | [JSON](docs/media/themes/animals_ospreys.json) |

The same from the tutorial script: `python tutorials/themes/03_animals.py --preset turkey_vultures --outputs poster,gif,video --full`.

Data: Turkey vultures in North and South America: Bildstein, Barber and Bechard (2014), Movebank Data Repository (CC0 1.0; cite the data package and Dodge et al. (2014), doi:10.1098/rstb.2013.0195); Osprey in North and South America 1995-2002: Martell and Douglas (2019), Movebank Data Repository (CC0 1.0; cite the data package and Martell et al. (2001)); Movements of Australia's east coast humpback whales: Andrews-Goff et al. (2023), Movebank Data Repository (CC0 1.0; cite the data package and Andrews-Goff et al. (2023), doi:10.3897/BDJ.11.e114729); Natural Earth land, coast, borders and places (public domain).

## 4 · Polar vortex

The winter stratosphere seen from above the North Pole, day by day, with the 60° N wind at 10 hPa: a sudden stratospheric warming and a quiet winter for contrast.

Tutorial: `tutorials/themes/04_polar_vortex.py` · [notebook](tutorials/themes/04_polar_vortex.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/04_polar_vortex_colab.ipynb) · [explorer page](https://shammun.github.io/gis-map-tutorials/explore-polar-vortex.html)

| Ready-made map | Command | Parameters |
|---|---|---|
| The polar vortex breaks down: winter 2020-21 | `python -m gismaps.themes vortex make --preset ssw_2021 --outputs poster,gif,video --full` | [JSON](docs/media/themes/vortex_ssw_2021.json) |
| The polar vortex holds: winter 2019-20 | `python -m gismaps.themes vortex make --preset stable_2020 --outputs poster,gif,video --full` | [JSON](docs/media/themes/vortex_stable_2020.json) |
| The polar vortex splits in two: February 2018 | `python -m gismaps.themes vortex make --preset split_2018 --outputs poster,gif,video --full` | [JSON](docs/media/themes/vortex_split_2018.json) |

The same from the tutorial script: `python tutorials/themes/04_polar_vortex.py --preset ssw_2021 --outputs poster,gif,video --full`.

Data: ERA5 reanalysis (Copernicus Climate Change Service / ECMWF), read from the public WeatherBench 2 and ARCO-ERA5 stores on Google Cloud (Copernicus licence (CC BY 4.0): "Contains modified Copernicus Climate Change Service information"; cite Hersbach et al. (2020), Rasp et al. (2024), Carver and Merose (2023)); Natural Earth land, coast, borders and places (public domain).

## 5 · Sea ice

The Arctic (or Antarctic) ice cover of one month, year after year since 1979, with the first year's ice edge kept as a line and the extent as bars.

Tutorial: `tutorials/themes/05_sea_ice.py` · [notebook](tutorials/themes/05_sea_ice.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/05_sea_ice_colab.ipynb) · [explorer page](https://shammun.github.io/gis-map-tutorials/explore-sea-ice.html)

| Ready-made map | Command | Parameters |
|---|---|---|
| The Arctic's summer ice, every September since 1979 | `python -m gismaps.themes seaice make --preset arctic_september --outputs poster,gif,video --full` | [JSON](docs/media/themes/seaice_arctic_september.json) |
| The Arctic's winter ice, every March since 1979 | `python -m gismaps.themes seaice make --preset arctic_march --outputs poster,gif,video --full` | [JSON](docs/media/themes/seaice_arctic_march.json) |
| Antarctic sea ice at its summer minimum, every February since 1979 | `python -m gismaps.themes seaice make --preset antarctic_february --outputs poster,gif,video --full` | [JSON](docs/media/themes/seaice_antarctic_february.json) |

The same from the tutorial script: `python tutorials/themes/05_sea_ice.py --preset arctic_september --outputs poster,gif,video --full`.

Data: Sea Ice Index, Version 4 (G02135): Fetterer, Knowles, Meier, Savoie, Windnagel and Stafford, NOAA / National Snow and Ice Data Center (free to use; NSIDC asks for the citation, doi:10.7265/a98x-0f50); Natural Earth land, coast, borders and places (public domain).

## 6 · Earthquakes

Every earthquake above a magnitude added up as light since 1973: the plate boundaries draw themselves, the largest get a ring, and the bars count each year.

Tutorial: `tutorials/themes/06_earthquakes.py` · [notebook](tutorials/themes/06_earthquakes.ipynb) · [Colab](https://colab.research.google.com/github/shammun/gis-map-tutorials/blob/main/tutorials/themes/06_earthquakes_colab.ipynb) · [explorer page](https://shammun.github.io/gis-map-tutorials/explore-earthquakes.html)

| Ready-made map | Command | Parameters |
|---|---|---|
| Every earthquake of magnitude 6 and above, 1973 to 2026 | `python -m gismaps.themes quakes make --preset world_m6 --outputs poster,gif,video --full` | [JSON](docs/media/themes/quakes_world_m6.json) |
| Japan: earthquakes of magnitude 5.5 and above, 1973 to 2026 | `python -m gismaps.themes quakes make --preset japan --outputs poster,gif,video --full` | [JSON](docs/media/themes/quakes_japan.json) |
| Around Sumatra: earthquakes within 1,500 km of the 2004 rupture | `python -m gismaps.themes quakes make --preset sumatra --outputs poster,gif,video --full` | [JSON](docs/media/themes/quakes_sumatra.json) |

The same from the tutorial script: `python tutorials/themes/06_earthquakes.py --preset world_m6 --outputs poster,gif,video --full`.

Data: ANSS Comprehensive Earthquake Catalog (ComCat), U.S. Geological Survey (U.S. public domain; credit the USGS); Natural Earth land, coast, borders and places (public domain); Boundary lines of districts: geoBoundaries gbOpen (drawn on country maps) (each layer under its own open licence, named on the frame (most are CC BY 4.0); cite Runfola et al. (2020)).
