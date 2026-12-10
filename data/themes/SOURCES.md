# data/themes: reduced inputs of the "World in motion" section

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
