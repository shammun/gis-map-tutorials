"""gismaps.landcover.classes: one common legend for five land-cover products.

Every product has its own list of classes. To compare years and products, each is translated into eight common
classes (the nine classes of Dynamic World and the Esri / Impact Observatory maps, with shrub and grass joined):

==  ======================  =========================================================================
 0  Water                   rivers, lakes, ponds, the sea inside the map
 1  Trees                   forest and tree cover, mangroves, orchards and plantations with closed canopy
 2  Shrub and grass         grassland, pasture and rangeland, shrubs, savanna, moss and lichen
 3  Flooded vegetation      herbaceous wetland, marsh, seasonally flooded grass (and rice paddies under water)
 4  Crops                   cropland: annual crops, fields under rotation
 5  Built-up                buildings, roads, paved and built surfaces
 6  Bare ground             rock, sand, desert, bare soil, sparse vegetation
 7  Snow and ice            glaciers and permanent snow
==  ======================  =========================================================================

``-1`` means no data (outside the product, or clouds in an Esri year). The tables below say which product class
goes where. Joining classes loses detail (WorldCover's mangroves become "Trees"), so each map also says which
product it came from; the native classes are kept in ``NATIVE`` for the notebooks.
"""
from __future__ import annotations

import numpy as np

NAMES = ["Water", "Trees", "Shrub and grass", "Flooded vegetation", "Crops", "Built-up", "Bare ground", "Snow and ice"]
SHORT = ["Water", "Trees", "Shrub/grass", "Flooded veg.", "Crops", "Built-up", "Bare", "Snow/ice"]
#: colours close to the products' own (water blue, trees green, crops orange ...), with built-up in magenta rather
#: than red so that it stays apart from the greens for readers with red-green colour blindness
COLOURS = ["#419bdf", "#2f6b3a", "#9cc068", "#7a87c6", "#e49635", "#c51b7d", "#b5a99a", "#b8d8f0"]
N = len(NAMES)

# product code -> common class
MAPS = {
    "esri": {1: 0, 2: 1, 4: 3, 5: 4, 7: 5, 8: 6, 9: 7, 11: 2, 10: -1, 0: -1},
    "worldcover": {10: 1, 20: 2, 30: 2, 40: 4, 50: 5, 60: 6, 70: 7, 80: 0, 90: 3, 95: 1, 100: 2, 0: -1},
    "dynamicworld": {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 2, 6: 5, 7: 6, 8: 7},
    "modis": {1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 1, 9: 2, 10: 2, 11: 3, 12: 4, 13: 5, 14: 4, 15: 7, 16: 6, 17: 0},
    "cci": {10: 4, 11: 4, 12: 4, 20: 4, 30: 4, 40: 2, 50: 1, 60: 1, 61: 1, 62: 1, 70: 1, 71: 1, 72: 1, 80: 1, 81: 1, 82: 1, 90: 1, 100: 1,
            110: 2, 120: 2, 121: 2, 122: 2, 130: 2, 140: 2, 150: 6, 151: 6, 152: 6, 153: 6, 160: 1, 170: 1, 180: 3, 190: 5, 200: 6, 201: 6,
            202: 6, 210: 0, 220: 7, 0: -1},
}

NATIVE = {
    "esri": {1: "Water", 2: "Trees", 4: "Flooded vegetation", 5: "Crops", 7: "Built area", 8: "Bare ground", 9: "Snow/ice", 10: "Clouds",
             11: "Rangeland"},
    "worldcover": {10: "Tree cover", 20: "Shrubland", 30: "Grassland", 40: "Cropland", 50: "Built-up", 60: "Bare / sparse vegetation",
                   70: "Snow and ice", 80: "Permanent water bodies", 90: "Herbaceous wetland", 95: "Mangroves", 100: "Moss and lichen"},
    "dynamicworld": {0: "water", 1: "trees", 2: "grass", 3: "flooded_vegetation", 4: "crops", 5: "shrub_and_scrub", 6: "built", 7: "bare",
                     8: "snow_and_ice"},
    "modis": {1: "Evergreen needleleaf forests", 2: "Evergreen broadleaf forests", 3: "Deciduous needleleaf forests", 4: "Deciduous broadleaf forests",
              5: "Mixed forests", 6: "Closed shrublands", 7: "Open shrublands", 8: "Woody savannas", 9: "Savannas", 10: "Grasslands",
              11: "Permanent wetlands", 12: "Croplands", 13: "Urban and built-up lands", 14: "Cropland/natural vegetation mosaics",
              15: "Permanent snow and ice", 16: "Barren", 17: "Water bodies"},
    "cci": {10: "Cropland, rainfed", 20: "Cropland, irrigated", 30: "Mosaic cropland (>50%)", 40: "Mosaic natural vegetation (>50%)",
            50: "Tree cover, broadleaved, evergreen", 60: "Tree cover, broadleaved, deciduous", 70: "Tree cover, needleleaved, evergreen",
            80: "Tree cover, needleleaved, deciduous", 90: "Tree cover, mixed", 100: "Mosaic tree and shrub (>50%)", 110: "Mosaic herbaceous (>50%)",
            120: "Shrubland", 130: "Grassland", 140: "Lichens and mosses", 150: "Sparse vegetation", 160: "Tree cover, flooded, fresh water",
            170: "Tree cover, flooded, saline water", 180: "Shrub or herbaceous, flooded", 190: "Urban areas", 200: "Bare areas", 210: "Water bodies",
            220: "Permanent snow and ice"},
}


def lookup(source: str) -> np.ndarray:
    """A table ``t`` such that ``t[code]`` is the common class of a product code (-1 for codes not in the table)."""
    t = np.full(256, -1, "int16")
    for k, v in MAPS[source].items():
        t[int(k)] = v
    return t


def to_common(codes, source: str) -> np.ndarray:
    """Product codes (any shape; NaN = no data) -> common classes 0..7, -1 = no data."""
    a = np.asarray(codes, "float32")
    ok = np.isfinite(a) & (a >= 0) & (a < 256)
    out = np.full(a.shape, -1, "int16")
    out[ok] = lookup(source)[a[ok].astype("int16")]
    return out


def picture(c, colours=None, nodata="#d9d9d9") -> np.ndarray:
    """Common classes -> float RGB picture (0..1)."""
    from ..look import themes as T

    cols = colours or COLOURS
    pal = np.stack([T.rgb(h) for h in list(cols) + [nodata]]).astype("float32")
    idx = np.where(np.asarray(c) < 0, len(cols), np.asarray(c)).astype(int)
    return pal[idx]


def change_picture(a, b, focus=None, colours=None, quiet=0.78, ground="#f2f2f2") -> np.ndarray:
    """The change map: cells whose class changed take the colour of their new class at full strength; cells that kept
    their class are drawn pale (mixed ``quiet`` of the way towards ``ground``). ``focus`` (a class index or list)
    keeps only changes INTO those classes strong (the rest of the changes are drawn half-pale)."""
    from ..look import themes as T

    a, b = np.asarray(a), np.asarray(b)
    pic = picture(b, colours)
    g = T.rgb(ground)
    same = (a == b) | (a < 0) | (b < 0)
    pic[same] = pic[same] * (1 - quiet) + g * quiet
    if focus is not None:
        f = np.isin(b, np.atleast_1d(focus))
        weak = ~same & ~f
        pic[weak] = pic[weak] * 0.55 + g * 0.45
    return pic
