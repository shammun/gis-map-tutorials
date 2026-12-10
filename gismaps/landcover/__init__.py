"""gismaps.landcover: land cover and land use of any place, for one year or through the years.

``explore.make(...)``   the map of one year (``kind="map"``) or the change through the years (``kind="change"``):
                        a slider film, a slider poster, the years side by side with the change map and a Sankey of
                        what became what, small multiples, and a small interactive web page
``sources``             the five products (Esri | Impact Observatory, ESA WorldCover, Dynamic World, MODIS MCD12Q1,
                        ESA CCI) and how a year is read onto the map grid (no key, or Google Earth Engine)
``classes``             the eight common classes every product is translated into

    python -m gismaps.landcover list
    python -m gismaps.landcover years --source esri --country Bangladesh
    python -m gismaps.landcover map --preset bangladesh --outputs poster,page
    python -m gismaps.landcover change --preset dhaka --outputs slider,slider_poster,pair,multiples,page

Maps created by Shammunul Islam. The data credits of each product are printed on every picture.
"""
import importlib

_LAZY = ("explore", "sources", "classes")


def make(*args, **kw):
    """See :func:`gismaps.landcover.explore.make`."""
    from .explore import make as _make

    return _make(*args, **kw)


def __getattr__(name):
    if name in _LAZY:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(name)
