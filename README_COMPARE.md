# Before and after: the shared comparison kit (`gismaps.compare`)

Every "change" map in this collection (land cover through the years, a flood before and after, a city that grew)
is shown in two ways:

1. **A slider film**: one map, a line that sweeps across it and shows *before* on its left and *after* on its right.
   The line starts at the right edge, moves slowly to the left, back to the right and stops in the middle, with the
   date on each side. With a series of years the line steps through them one year at a time, then compares the
   first and the last year. A **slider poster** is the same page with the line standing in the middle.
2. **A static poster without a slider**: before and after side by side (with the change map as a third panel), or
   small multiples for a series, with a change-statistics panel (area per class from → to, as a Sankey diagram or
   as bars).

Maps created by Shammunul Islam. The kit only draws: the explorer that calls it brings the pictures and the credits.

## One page, many maps

```python
from gismaps import compare as C

where = C.locate(country="Bangladesh", region="Dhaka")             # or lat=, lon=, radius_km= ; or box=(w, s, e, n)
g = C.grid(where["box"], max_cells=1.4e6)                          # a lat-lon grid of cells that are square on the ground
st = C.Stage(where, g, theme="nordic_light", title="Dhaka grows", subtitle="...", credits=["Land cover: ..."])

layers = [C.Layer(picture=rgb_2017, label="2017"), C.Layer(picture=rgb_2024, label="2024")]   # float RGB 0..1, one value per grid cell

C.slider_film(st, layers, "out/dhaka_slider.mp4", panel=draw_panel)        # the swipe film (2 layers: right → left → right → middle)
C.slider_poster(st, layers[0], layers[-1], "out/dhaka_slider.png")         # the page with the line in the middle
C.side_by_side(st, [layers[0], layers[-1], change_layer], "out/dhaka_pair.png", panel=draw_stats)
C.small_multiples(st, layers, "out/dhaka_years.png", panel=draw_chart)
```

| Function | What it makes |
|---|---|
| `locate(country=, region=, lat=, lon=, radius_km=, box=)` | where the map is: box, outline, country codes, label |
| `grid(box, max_cells=, cell_m=)` | the latitude-longitude grid of the map (cells square on the ground) |
| `Stage(where, g, theme=, orientation=, scale=, title=, subtitle=, kicker=, credits=, author=, boundaries=, names=, locator=, cities=)` | the themed page: borders and district lines, names placed without overlap, scale bar, north arrow, locator map, title block, credit band with "Map created by ..." |
| `Layer(picture, label, date=None, note=None)` | one picture of the grid (float RGB 0..1 or uint8) and the words on its side of the line |
| `slider_film(st, layers, path, panel=None, divider="vertical", fps=30, hold=1.0, sweep=None, step_seconds=1.4, max_seconds=30)` | the swipe film; with more than two layers it steps through them, then compares the first and the last |
| `slider_poster(st, left, right, path, pos=0.5, panel=None, divider="vertical")` | the poster of the slider: the line at `pos` (0 = left edge, 1 = right edge) |
| `side_by_side(st, layers, path, panel=None, captions=None)` | two or three maps of the same place side by side, a stats panel under them |
| `small_multiples(st, layers, path, cols=None, panel=None)` | a grid of small maps (one per year) and a chart beside them |
| `swipe_path(u)` | where the line stands at time `u` (0..1): right → left → right → middle, eased |
| `transitions(a, b, n, g, inside=None)` | from → to matrix in km² of two class grids (codes 0..n-1, -1 = no data) |
| `areas(a, n, g, inside=None)` | km² of each class |
| `sankey(fr, rect, matrix, labels, colours, t=1.0, left=, right=, min_share=0.004)` | a two-column Sankey diagram of a from → to matrix drawn on the page |
| `from_to_bars(fr, rect, before, after, labels, colours, left=, right=, t=1.0)` | area per class before and after as paired bars with the change in km² and % |
| `bars(fr, rect, rows, ...)` | horizontal bars (e.g. flooded km² per district) |
| `key(fr, rect, entries, cols=1)` | a colour key: rows of (colour, label) |
| `paint(rgb, mask, colour, alpha)` | colour the True cells of a mask on a picture |

`panel` is a function `panel(fr, info)` that draws the right-hand column (landscape) or the lower block (portrait)
of a page: `fr` is a `gismaps.look.mapkit.Frame`, `info` a dict with `left`, `right` (the layer indices on each side
of the line), `kind` (`"film"`, `"slider"`, `"pair"`, `"multiples"`) and `rects` (the free rectangles: `big`, `chart`,
`key`, `thumbs` in design pixels). In a film the panel is drawn once per pair of layers, not once per frame, so a
film of 30 s renders in a minute or two.

Look: every page takes the look kit's `theme=` (13 themes, light and dark), `background=` and `palette=`
(`gismaps.look.themes`). `scale=0.5` makes a quick 960 × 540 page; `scale=2` a 3840 × 2160 poster.
`author="Shammunul Islam"` by default; `author=None` leaves the line out; the data credits always stay.

The swipe motion is the one used across this collection: slow, eased, right → left → right → middle.
`divider="diagonal"` tilts the line by 12 degrees.

## Who uses it

* `gismaps.landcover`: land cover and land use of any place and year, change through the years (slider film through
  the years, small multiples, from → to Sankey).
* `gismaps.floodchange`: a flood before and after from Sentinel-1 radar (change detection, as in `gismaps.sar`) and
  Sentinel-2 true and false colour with the water index.
* Other explorers copy `gismaps/compare/` unchanged.

## Check

```
python -m pytest -q tests/test_compare.py
python -m gismaps.compare demo --out out/compare_demo      # a synthetic demo of every kind of page (no download)
```
