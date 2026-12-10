"""gismaps.avalanche: a mountain, a storm and the slopes where avalanches start, as a 3-D film made in Python.

For any mountain and any span of days since May 2021 it makes, from free data and without a key:

* a film: the globe, the region with the storm's rain and snow adding up, the mountain in 3-D with its peaks, the
  estimated snowfall hour by hour with a chart, the 30-45 degree slope band, a Sentinel-2 before/after swipe, and a
  closing card;
* a poster, a GIF and a page of 3-D pictures with layer buttons.

    python -m gismaps.avalanche list
    python -m gismaps.avalanche make --preset himlung_2026 --outputs poster,video,gif,page --size FULL --workers 4
    python -m gismaps.avalanche make --place "Mont Blanc" --date 2024-12-22 --point 45.9237,6.8694 --point-label Chamonix

``sources``   the readers of the open data (Copernicus DEM GLO-30, Sentinel-2, NOAA GFS, OpenStreetMap), with licences
``terrain``   slope, aspect, shading, the steep band, steepest-descent lines, the snow/rain split
``render3d``  the 3-D terrain renderer (numpy only)
``project``   one place and its layers; ``film`` the scenes; ``make`` the one call ``make_avalanche``
``presets``   gallery events with their facts and sources

A slope map shows where an avalanche can start. It never shows where one did. Lines drawn from the elevation model
are marked as illustrations on every picture.
"""
from .make import LAYERS, OUTPUTS, make_avalanche  # noqa: F401
from .presets import PRESETS  # noqa: F401
