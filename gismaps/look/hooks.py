"""gismaps.look.hooks: the small door through which another explorer offers ``theme=``, ``chart=`` and ``icon=``.

An explorer keeps its own look by default. When its ``make`` is called with a theme, it hands the call to
``restyle``, which translates the explorer's own choices into the Map Studio's and draws the map there:

    def make(..., theme=None, chart=None, icon=None, background=None, palette=None, **params):
        if theme not in (None, "", "default"):                     # a look was asked for: the studio draws it
            from ..look import hooks
            return hooks.restyle("themes", topic, theme=theme, chart=chart, icon=icon, background=background, palette=palette,
                                 outputs=outputs, fast=fast, out_dir=out_dir, **params)
        ...                                                        # no theme: exactly the explorer's own look, as before

``theme=None`` (the default) never reaches this module, so every existing preset is drawn exactly as before.
A choice the studio has no data for (a country without a shipped population file, a region it does not list) stops
with a plain message that names what is available.
"""
from __future__ import annotations

from . import sources as S

LOOK_WORDS = ("theme", "chart", "icon", "background", "palette")
_COUNTRY = {"bangladesh": "BGD", "bgd": "BGD", "nigeria": "NGA", "nga": "NGA"}
_INDICATOR = {"gdp_per_person": "gdp_per_capita", "gdp": "gdp_per_capita", "electricity": "electricity", "internet": "internet",
              "life_expectancy": "life_expectancy", "urban": "urban", "urban_share": "urban"}


def _stop(what: str, got, have) -> ValueError:
    return ValueError(f"a theme can be used with {what} {', '.join(str(h) for h in have)} (got {got!r}); without theme= every choice works")


def translate(package: str, kind: str | None = None, **own) -> dict:
    """An explorer's own choices -> the studio's (``explorer`` plus its choices).

    Parameters
    ----------
    package : {"themes", "tracks"}
        The explorer package that asks.
    kind : str, optional
        Its topic (themes: population, economy, animals, vortex, seaice, quakes) or dataset (tracks: cyclones, air).
    **own
        Its choices by its own names; choices that only concern its own look (view, boundaries, glow ...) are left out.
    """
    g = {k: v for k, v in own.items() if v not in (None, "")}
    key = str(kind or "").lower()
    if package == "themes":
        if key == "population":
            c = _COUNTRY.get(str(g.get("country", "Bangladesh")).lower())
            if not c:
                raise _stop("the countries", g.get("country"), ("Bangladesh", "Nigeria"))
            return dict(explorer="population", country=c, **({"years": g["years"]} if "years" in g else {}))
        if key == "economy":
            ind = _INDICATOR.get(str(g.get("indicator", "electricity")).lower())
            if not ind:
                raise _stop("the indicators", g.get("indicator"), sorted(set(_INDICATOR)))
            reg = str(g.get("region", "africa")).lower()
            if reg not in S.REGIONS:
                raise _stop("the regions", reg, S.REGIONS)
            return dict(explorer="economy", indicator=ind, region=reg, **({"years": g["years"]} if "years" in g else {}))
        if key == "animals":
            d = str(g.get("study", g.get("dataset", "humpback_whales")))
            if d not in S.ANIMALS:
                raise _stop("the studies", d, S.ANIMALS)
            return dict(explorer="animals", dataset=d, **({"years": g["years"]} if "years" in g else {}))
        if key == "vortex":
            w = int(str(g.get("winter", "2020")).split("-")[0].split("/")[0])
            if w not in S.WINTERS:
                raise _stop("the winters that start in", g.get("winter"), S.WINTERS)
            return dict(explorer="vortex", winter=w)
        if key == "seaice":
            if str(g.get("hemisphere", "north")) != "north":
                raise _stop("the hemisphere", g.get("hemisphere"), ("north",))
            return dict(explorer="sea_ice", **{k: g[k] for k in ("month", "years") if k in g})
        if key == "quakes":
            reg = str(g.get("region", "world")).lower()
            if reg not in S.QUAKE_REGIONS:
                raise _stop("the regions", reg, S.QUAKE_REGIONS)
            out = dict(explorer="quakes", region=reg)
            if "years" in g:
                out["years"] = g["years"]
            if "min_magnitude" in g:
                out["min_mag"] = g["min_magnitude"]
            return out
        raise _stop("the topics", kind, ("population", "economy", "animals", "vortex", "seaice", "quakes"))
    if package == "tracks":
        if key == "cyclones":
            reg = str(g.get("region", "bay_of_bengal")).lower()
            if reg not in S.AREAS:
                raise _stop("the regions", reg, S.AREAS)
            out = dict(explorer="cyclones", area=reg)
            y = g.get("years")
            if isinstance(y, (tuple, list)):
                y = f"{y[0]}-{y[-1]}" if y and y[0] is not None and y[-1] is not None else None
            if y:
                out["years"] = str(y)
            if "min_wind" in g:
                out["min_wind"] = g["min_wind"]
            return out
        if key == "air":
            return dict(explorer="air")
        raise _stop("the datasets", kind, ("cyclones", "air"))
    raise ValueError(f"no themed version for the explorer package {package!r}")


def restyle(package: str, kind: str | None = None, theme=None, chart=None, icon=None, background=None, palette=None,
            outputs=("poster",), fast: bool = True, out_dir="out", author="Shammunul Islam", orientation="landscape", stem=None,
            log=print, **own) -> dict:
    """Draw another explorer's map in a theme: translate its choices (``translate``) and call the Map Studio.

    Returns what ``gismaps.studio.studio`` returns (``poster``, ``video``, ``gif``, ``json``, ``facts``, ``code``, ``scene``)."""
    from . import studio

    ch = translate(package, kind, **own)
    return studio.studio(theme=theme, chart=chart, icon=icon, background=background, palette=palette, outputs=outputs, fast=fast,
                         out_dir=out_dir, author=author, orientation=orientation, stem=stem, log=log, **ch)
