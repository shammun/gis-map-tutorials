"""gismaps.look: looks for every map. Themes, charts, icons, tracks that draw on, and the Map Studio.

``themes``      thirteen named looks (ground, colours, open fonts, frame, data colour maps): ``themes.names()``
``charts``      fifteen kinds of side chart that can grow with a film's clock: ``charts.names()``
``icons``       twenty-eight vector icons drawn as matplotlib paths: ``icons.names()``
``track_draw``  a track that draws from its start to its end with a glowing head
``mapkit``      a themed frame, a themed base map (Natural Earth), the film writer
``scenes``      the maps of the Map Studio (animals, cyclones, storm, population, economy, vortex, quakes, air, river,
                pressure, sea_ice), each in any theme with a choice of chart and icon
``variants``    ready-made designs: one explorer + one theme + one chart + one icon, chosen to fit the subject
``studio``      one call for any of it: ``gismaps.studio.studio(explorer=..., theme=..., chart=..., icon=...)``

    python -m gismaps.look list
    python -m gismaps.look make --variant whales_ocean_deep --outputs poster,gif,video
    python -m gismaps.studio make --explorer quakes --theme night_satellite --chart beeswarm --outputs poster

Maps created by Shammunul Islam. Code: MIT licence. Fonts: SIL Open Font License 1.1 (``data/fonts/LICENCES.md``).
"""
from . import themes  # noqa: F401

__all__ = ["themes", "charts", "icons", "track_draw", "mapkit", "scenes", "variants", "studio", "render", "sources"]


def __getattr__(name):
    if name in __all__:
        import importlib

        return importlib.import_module(f"{__name__}.{name}")
    raise AttributeError(name)
