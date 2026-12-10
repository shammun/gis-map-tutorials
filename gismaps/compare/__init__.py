"""gismaps.compare: before and after, and change through the years, for every change map of the collection.

Two ways to show a change (see README_COMPARE.md):

1. a **slider**: one map, a line sweeping across it, before on its left and after on its right (``slider_film``,
   ``slider_poster``); with a series of years the line steps through them;
2. **without a slider**: before and after side by side with the change map (``side_by_side``), or one small map per
   year (``small_multiples``), with change statistics (``transitions``, ``sankey``, ``from_to_bars``, ``bars``).

    from gismaps import compare as C
    where = C.locate(country="Bangladesh", region="Dhaka")
    g = C.grid(where["box"])
    st = C.Stage(where, g, theme="nordic_light", title="...", credits=["..."])
    C.slider_film(st, [C.Layer(pic_a, "2017"), C.Layer(pic_b, "2024")], "out/slider.mp4")

    python -m gismaps.compare demo --out out/compare_demo

Maps created by Shammunul Islam (``author=`` on the Stage; None leaves the line out).
"""
from .places import by_district, cell_km2, circle, districts, find_region, fit_box, grid, locate, outline_mask, plain, regions_of
from .posters import side_by_side, single, small_multiples
from .stage import LAYOUT, Stage, chip, colours_on, ground_picture, hatch, key, nice_km, paint
from .stats import areas, bars, fmt_km2, from_to_bars, sankey, series_chart, transitions
from .timelapse import timelapse_film
from .swipe import Layer, ease, slider_film, slider_poster, swipe_path, timeline

__all__ = ["Layer", "Stage", "LAYOUT", "areas", "bars", "by_district", "cell_km2", "chip", "circle", "colours_on", "districts", "ease", "find_region", "fit_box",
           "fmt_km2", "from_to_bars", "grid", "ground_picture", "hatch", "key", "locate", "nice_km", "outline_mask", "paint", "plain", "regions_of", "sankey", "series_chart",
           "side_by_side", "single", "slider_film", "slider_poster", "small_multiples", "swipe_path", "timelapse_film", "timeline", "transitions"]
