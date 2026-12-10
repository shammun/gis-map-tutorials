"""gismaps.sar: maps from radar satellites (synthetic aperture radar, SAR).

A radar satellite carries its own light: it sends microwave pulses and records what comes back, by day and by
night and through cloud. That makes it the instrument for floods (it sees the water under the storm), for the slow
sinking of the ground (it measures distance to a fraction of its 5.5 cm wavelength) and for ships on a dark sea.

``floods``     flood maps of an event from Sentinel-1: ``floods.make(...)`` (poster, GIF, film, web page)
``summary``    how often each place was flooded over several events and years: ``summary.make(...)``
``events``     flood events of a country, an area or the world from open databases: ``events(country=, years=, bbox=)``
``insar``      ground motion (subsidence) from radar interferometry: ``insar.make(...)``
``ships``      ships at sea found as bright dots on a dark sea: ``ships.make(...)``
``radar``      the processing steps as small functions (decibels, speckle filters, Otsu, CFAR ...)
``s1``, ``gee`` the two routes to the pictures: no key (Planetary Computer) and Google Earth Engine

    python -m gismaps.sar events --country Bangladesh --years 2022-2024
    python -m gismaps.sar floods --preset sylhet_2022 --outputs poster,gif,video,page
    python -m gismaps.sar motion --preset mexico_city --outputs poster,gif,video
    python -m gismaps.sar ships --preset singapore --outputs poster,gif,video
    python -m gismaps.sar list

Maps created by Shammunul Islam. Contains modified Copernicus Sentinel data.
"""
import importlib

_LAZY = ("floods", "summary", "insar", "ships", "radar", "s1", "gee", "catalogue", "flooding", "sheet", "web", "form", "places")


def events(*args, **kw) -> list:
    """Flood events from the open databases: see :func:`gismaps.sar.catalogue.events`."""
    from .catalogue import events as _events

    return _events(*args, **kw)


def __getattr__(name):
    if name in _LAZY:
        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(name)
