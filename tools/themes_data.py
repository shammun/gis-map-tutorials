"""Build the small reduced inputs of the "World in motion" section that ship in ``data/themes/``.

    python tools/themes_data.py                 # everything (downloads several GB the first time; cached)
    python tools/themes_data.py quakes animals  # some of them

Each file is made from its public source by the same functions the tutorials use, so anyone can make it again:

  population_BGD.npz, population_NGA.npz   GHS-POP R2023A tiles (JRC), twelve epochs, cells added up to about 1,100 a side
  animals_<study>.npz                      Movebank Data Repository studies (CC0), one position a day
  vortex_<year>_10hPa.npz                  ERA5 (WeatherBench 2 copy), daily means, 1 November to 31 March, 1.4 x 2.8 degrees
  quakes_m55_1960.npz                      USGS ComCat, magnitude 5.5 and above since 1960
"""
from __future__ import annotations

import datetime as dt
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "themes"

SOURCES = """# data/themes: reduced inputs of the "World in motion" section

Every file here is a reduced copy of an open dataset, made by `python tools/themes_data.py`. The sources keep their
licences; keep these credits with any copy.

| File | Source | Licence | What was done |
|---|---|---|---|
| `population_BGD.npz`, `population_NGA.npz` | GHS-POP R2023A, Global Human Settlement Layer, European Commission Joint Research Centre (Schiavina, Freire, Carioli and MacManus 2023, doi:10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE) | CC BY 4.0 | the 30-arc-second tiles of the country, twelve epochs 1975-2030, cells added up in blocks; people per cell stored as (code / 40)² |
| `animals_turkey_vultures.npz` | Bildstein, Barber and Bechard (2014), Movebank Data Repository, doi:10.5441/001/1.46ft1k05 | CC0 1.0 | one position a day per animal (median of the day's fixes) |
| `animals_ospreys.npz` | Martell and Douglas (2019), Movebank Data Repository, doi:10.5441/001/1.sv6335t3 | CC0 1.0 | one position a day per animal |
| `animals_humpback_whales.npz` | Andrews-Goff et al. (2023), Movebank Data Repository, doi:10.5441/001/1.294 | CC0 1.0 | one position a day per animal (the published state-space positions) |
| `vortex_2017_10hPa.npz`, `vortex_2019_10hPa.npz`, `vortex_2020_10hPa.npz` | ERA5 reanalysis, Copernicus Climate Change Service / ECMWF (Hersbach et al. 2020), from the WeatherBench 2 copy on Google Cloud | Copernicus licence (CC BY 4.0); contains modified Copernicus Climate Change Service information | 10 hPa height, temperature and west-to-east wind, daily means, 1 November to 31 March, north of the Equator on a 1.4° × 2.8° grid; the 60° N zonal-mean wind |
| `quakes_m55_1960.npz` | ANSS Comprehensive Earthquake Catalog (ComCat), U.S. Geological Survey | U.S. public domain | time, place, depth and magnitude of every earthquake of magnitude 5.5 and above since 1960; place names for magnitude 7 and above |
"""


def main() -> int:
    from gismaps.themes import animals, core, population, quakes, vortex

    want = set(sys.argv[1:]) or {"population", "animals", "vortex", "quakes"}
    OUT.mkdir(parents=True, exist_ok=True)
    if "population" in want:
        for name, iso in (("Bangladesh", "BGD"), ("Nigeria", "NGA")):
            place = core.resolve_place(name)
            f = core.work() / "population" / f"{place['key']}.npz"
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                population.save_grid(population.build_grid(place), f)
            shutil.copyfile(f, OUT / f"population_{iso}.npz")
    if "animals" in want:
        for key in animals.STUDIES:
            f = core.work() / "animals" / f"animals_{key}.npz"
            if not f.exists():
                import numpy as np

                d = animals.reduce_study(key)
                f.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(f, **d, source=f"{animals.STUDIES[key]['cite']}; {animals.STUDIES[key]['licence']}; one position a day (median of the day's fixes)")
            shutil.copyfile(f, OUT / f"animals_{key}.npz")
    if "vortex" in want:
        for year in vortex.SHIPPED:
            f = core.work() / "vortex" / f"vortex_{year}_10hPa.npz"
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                vortex.save_winter(vortex.read_winter(year, 10), f)
            shutil.copyfile(f, OUT / f"vortex_{year}_10hPa.npz")
    if "quakes" in want:
        d = quakes.catalogue(quakes.SHIP["first"], dt.date.today().year, quakes.SHIP["min_mag"])
        quakes.save(d, OUT / quakes.SHIP["name"])
        print(f"earthquakes: {len(d['mag']):,} to {d['time'].max()}")
    (OUT / "SOURCES.md").write_text(SOURCES, encoding="utf-8", newline="\n")
    total = 0
    for p in sorted(OUT.glob("*.npz")):
        total += p.stat().st_size
        print(f"{p.name:<34} {p.stat().st_size / 1e6:6.2f} MB")
    print(f"data/themes: {total / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
