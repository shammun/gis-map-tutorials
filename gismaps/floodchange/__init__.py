"""gismaps.floodchange: a flood before and after, from Sentinel-1 radar or Sentinel-2 pictures.

``explore.make(...)``  slider film (before left of the line, after right of it, the new water in orange), slider
                       poster, a side-by-side poster (before | after | flood extent, km² per district) and a web page
``s2``                 the optical route: clearest date, cloud mask, MNDWI / NDWI, new water

The radar route is ``gismaps.sar`` (change detection with Otsu threshold and terrain and permanent-water masks),
used unchanged. The pages are drawn by ``gismaps.compare``.

    python -m gismaps.floodchange --list
    python -m gismaps.floodchange --preset sylhet_2022
    python -m gismaps.floodchange --preset derna_2023 --view false

Maps created by Shammunul Islam. Contains modified Copernicus Sentinel data.
"""
import importlib

_LAZY = ("explore", "s2")


def make(*args, **kw):
    """See :func:`gismaps.floodchange.explore.make`."""
    from .explore import make as _make

    return _make(*args, **kw)


def __getattr__(name):
    if name in _LAZY:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(name)
