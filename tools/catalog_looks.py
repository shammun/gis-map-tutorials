"""The catalogue of the looks section: the two notebooks (first-cell entries for build_notebooks through
catalog.TUTORIALS), the pages they belong to, and the data sources with their licences. Shared by
build_looks_notebooks.py, looks_site.py and check_looks.py."""
from __future__ import annotations

REPO = "shammun/gis-map-tutorials"
GITHUB = f"https://github.com/{REPO}"
BLOB = f"{GITHUB}/blob/main"
COLAB = f"https://colab.research.google.com/github/{REPO}/blob/main"
PAGES = "https://shammun.github.io/gis-map-tutorials"
AUTHOR = "Map created by Shammunul Islam"
PIP = f"pip install git+{GITHUB}"

TUTORIALS = {
    "explorers/08_looks": dict(
        n="Looks", title="Looks: choose a theme, a chart and an icon for any map", page="looks.html",
        one="Shows the thirteen themes, the fifteen chart kinds and the twenty-eight icons, then makes one map in the look you choose.",
        pip=""),
    "explorers/09_map_studio": dict(
        n="Map Studio", title="Map Studio: choose the data, the place, the years and the look", page="studio.html",
        one="Prints the exact Python code for your choices, runs it, shows the poster, the GIF and the video, and walks through the code block by block.",
        pip=""),
}

#: data sources of the studio's explorers: (what, link, licence)
SOURCES = {
    "animals": [("Tagged animals: Movebank Data Repository (Andrews-Goff et al. 2023, doi:10.5441/001/1.294; Martell and Douglas 2019, "
                 "doi:10.5441/001/1.sv6335t3; Bildstein, Barber and Bechard 2014, doi:10.5441/001/1.46ft1k05)",
                 "https://www.movebank.org/cms/movebank-content/data-repository", "CC0 1.0")],
    "cyclones": [("IBTrACS v04r01 tropical-cyclone best tracks, NOAA NCEI", "https://www.ncei.noaa.gov/products/international-best-track-archive",
                  "free to use without restriction; cite Knapp et al. (2010)")],
    "storm": [("IBTrACS v04r01 tropical-cyclone best tracks, NOAA NCEI", "https://www.ncei.noaa.gov/products/international-best-track-archive",
               "free to use without restriction; cite Knapp et al. (2010)")],
    "population": [("GHS-POP R2023A population grid 1975-2030, European Commission Joint Research Centre",
                    "https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php", "CC BY 4.0; cite Schiavina et al. (2023)")],
    "economy": [("World Bank Open Data: World Development Indicators, read from the Indicators API", "https://data.worldbank.org", "CC BY 4.0")],
    "vortex": [("ERA5 reanalysis, Copernicus Climate Change Service / ECMWF, from the WeatherBench 2 copy", "https://cds.climate.copernicus.eu",
                "Copernicus licence (CC BY 4.0); contains modified Copernicus Climate Change Service information")],
    "quakes": [("ANSS Comprehensive Earthquake Catalog (ComCat), U.S. Geological Survey", "https://earthquake.usgs.gov/earthquakes/search/",
                "U.S. public domain")],
    "air": [("Air trajectories computed from ERA5 winds (ECMWF / Copernicus C3S, via WeatherBench 2)", "https://cds.climate.copernicus.eu",
             "Copernicus licence (CC BY 4.0)")],
    "river": [("Sentinel-2 L2A (ESA / Copernicus), read from Element 84 Earth Search", "https://earth-search.aws.element84.com/v1",
               "free and open; contains modified Copernicus Sentinel data")],
    "pressure": [("ERA5 hourly data on single levels, Copernicus Climate Change Service / ECMWF", "https://cds.climate.copernicus.eu",
                  "Copernicus licence (CC BY 4.0); contains modified Copernicus Climate Change Service information")],
    "sea_ice": [("Sea Ice Index, Version 4 (G02135), NSIDC / NOAA", "https://nsidc.org/data/g02135", "free to use; cite Fetterer et al.")],
}
NE = ("Natural Earth land, coast and borders", "https://www.naturalearthdata.com", "public domain")
FONTS = ("Open fonts from Google Fonts (DM Serif Display, Bebas Neue, Space Mono, Poppins, Abril Fatface, Crimson Text, Archivo Black)",
         "https://fonts.google.com", "SIL Open Font License 1.1")


def colab_url(stem: str) -> str:
    return f"{COLAB}/tutorials/{stem}_colab.ipynb"


def badge(stem: str) -> str:
    return f'<a href="{colab_url(stem)}" target="_blank"><img src="https://colab.research.google.com/assets/colab-badge.svg" alt="Open In Colab"/></a>'
