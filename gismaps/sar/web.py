"""gismaps.sar.web: an interactive page of a radar map, written by Python and drawn in the browser by Leaflet.

Python does all the work: it turns each layer (the radar picture before, the one after, the new water, the
permanent water ...) into a small see-through PNG in the Web Mercator shape the browser map needs, and writes one
self-contained HTML file with the pictures inside. The browser only stacks them on a street map
(© OpenStreetMap contributors) and offers switches, an opacity slider and a before/after swipe.

Leaflet 1.9.4 is pinned and fetched by the page from unpkg.com. Without a network (or without JavaScript) the
page shows the poster instead. What Python sets and where it lands in the page:

    layers=[...]      -> ``DATA.layers``     the pictures and which are on at the start
    box               -> ``DATA.box``        the corners every picture is pinned to
    lines             -> ``DATA.lines``      district lines
    rows              -> the table under the map
"""
from __future__ import annotations

import base64
import html
import io
import json
import math
from pathlib import Path

import numpy as np

LEAFLET = "1.9.4"
OSM_CREDIT = "© OpenStreetMap contributors (ODbL)"


def mercator_rows(a: np.ndarray, south: float, north: float) -> np.ndarray:
    """Re-space the rows of a plain latitude-longitude picture (north first) to Web Mercator, so that it sits
    exactly on a browser map."""
    ny = a.shape[0]
    y = lambda lat: math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))  # noqa: E731
    yn, ys = y(north), y(south)
    ym = yn + (np.arange(ny) + 0.5) / ny * (ys - yn)
    lat = np.degrees(2 * np.arctan(np.exp(ym)) - math.pi / 2)
    rows = np.clip(((north - lat) / (north - south) * ny).astype(int), 0, ny - 1)
    return a[rows]


def png_uri(rgba: np.ndarray, most: int = 1400) -> str:
    """An RGBA array (uint8) as a ``data:`` address; thinned so that its longer side has at most ``most`` cells."""
    from PIL import Image

    im = Image.fromarray(rgba, "RGBA")
    if max(im.size) > most:
        k = most / max(im.size)
        im = im.resize((max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k))), Image.NEAREST)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def layer(name: str, rgb, alpha, box, on: bool = True, group: str = "") -> dict:
    """One picture layer: ``rgb`` float 0..1 (H, W, 3) or a colour for every cell; ``alpha`` 0..1 (H, W) or bool."""
    a = np.asarray(alpha, "float32")
    c = np.asarray(rgb, "float32")
    if c.ndim == 1:
        c = np.broadcast_to(c, a.shape + (3,))
    rgba = np.concatenate([np.clip(c, 0, 1) * 255, np.clip(a, 0, 1)[..., None] * 255], -1).astype("uint8")
    return dict(name=name, src=png_uri(mercator_rows(rgba, box[1], box[3])), on=bool(on), group=group)


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@__LEAFLET__/dist/leaflet.css" crossorigin="">
<style>
:root{--bg:__BG__;--ink:__INK__;--muted:__MUTED__;--accent:__ACCENT__;--panel:__PANEL__}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{padding:14px 16px 6px;max-width:1200px;margin:0 auto}h1{font-size:clamp(20px,3.4vw,30px);line-height:1.2;margin:0 0 6px}
p{margin:6px 0}.sub{color:var(--muted);font-size:15px}main{max-width:1200px;margin:0 auto;padding:0 16px 24px}
#map{height:min(68vh,720px);min-height:380px;border-radius:10px;border:1px solid var(--muted);background:#ddd}
.bar{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin:10px 0}
.bar label{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 12px;border:1px solid var(--muted);border-radius:22px;background:var(--panel);font-size:15px;cursor:pointer}
.bar input[type=checkbox]{width:20px;height:20px}.bar input[type=range]{width:160px;height:44px}
.sw{display:inline-block;width:16px;height:16px;border-radius:3px;border:1px solid var(--muted)}
table{border-collapse:collapse;width:100%;font-size:15px;margin-top:8px}th,td{padding:8px 10px;border-bottom:1px solid var(--muted);text-align:left}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}.cred{color:var(--muted);font-size:13px;margin-top:14px}
.big{font-size:clamp(28px,6vw,48px);font-weight:700;color:var(--accent);line-height:1.1}
img.fallback{max-width:100%;height:auto;border-radius:10px}.tablewrap{overflow-x:auto}
</style></head><body>
<header><h1>__TITLE__</h1><p class="sub">__SUB__</p></header>
<main>
<p class="big">__BIG__</p><p class="sub">__BIGSUB__</p>
<div id="map" role="application" aria-label="Interactive map"></div>
<noscript>__FALLBACK__</noscript>
<div class="bar" id="switches"></div>
<div class="bar"><label>Opacity <input id="op" type="range" min="0" max="100" value="85" aria-label="Opacity of the picture layers"></label>
<label id="swl" hidden>Before | after <input id="swipe" type="range" min="0" max="100" value="100" aria-label="Swipe between the first two layers"></label></div>
__STORY__
<div class="tablewrap">__TABLE__</div>
<p class="cred">__AUTHOR__ __CREDITS__ · Street map: __OSM__. Drawn with Leaflet __LEAFLET__.</p>
</main>
<script>const DATA = __DATA__;</script>
<script src="https://unpkg.com/leaflet@__LEAFLET__/dist/leaflet.js" crossorigin=""></script>
<script>
(function(){
  var el = document.getElementById('map');
  if (typeof L === 'undefined') { el.outerHTML = DATA.fallback ? '<img class="fallback" src="' + DATA.fallback + '" alt="The map as a picture">' : '<p>The interactive map needs a network connection.</p>'; return; }
  var b = DATA.box, bounds = [[b[1], b[0]], [b[3], b[2]]];
  var map = L.map('map', {zoomSnap: 0.25}).fitBounds(bounds);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 15, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
  var sw = document.getElementById('switches'), made = [];
  DATA.layers.forEach(function(l, i){
    var ov = L.imageOverlay(l.src, bounds, {opacity: 0.85, interactive: false});
    if (l.on) ov.addTo(map);
    made.push(ov);
    var lab = document.createElement('label');
    lab.innerHTML = '<input type="checkbox" ' + (l.on ? 'checked' : '') + '> ' + (l.colour ? '<span class="sw" style="background:' + l.colour + '"></span> ' : '') + l.name;
    lab.firstChild.addEventListener('change', function(e){ if (e.target.checked) ov.addTo(map); else map.removeLayer(ov); });
    sw.appendChild(lab);
  });
  (DATA.lines || []).forEach(function(ln){ L.polyline(ln, {color: DATA.line_colour, weight: 1, opacity: 0.7, interactive: false}).addTo(map); });
  (DATA.points || []).forEach(function(p){ L.circleMarker([p.lat, p.lon], {radius: 6, color: DATA.point_colour, weight: 2, fillOpacity: 0.25}).addTo(map).bindPopup(p.text); });
  document.getElementById('op').addEventListener('input', function(e){ made.forEach(function(o){ o.setOpacity(e.target.value / 100); }); });
  if (DATA.swipe && made.length > 1) {
    document.getElementById('swl').hidden = false;
    var top = made[DATA.swipe[1]];
    function clip(){ var v = document.getElementById('swipe').value / 100, im = top.getElement(); if (im) im.style.clipPath = 'inset(0 0 0 ' + (100 - v * 100) + '%)'; }
    document.getElementById('swipe').addEventListener('input', clip); map.on('zoomend moveend layeradd', clip);
  }
})();
</script></body></html>
"""


def write(path, title: str, sub: str, box, layers: list[dict], theme, big: str = "", big_sub: str = "", lines=(), rows=None, head=None, credits=(), author=None,
          story: str = "", fallback: str | None = None, swipe=None, points=None) -> Path:
    """Write the page. ``layers`` from ``layer(...)`` (each may carry ``colour`` for its switch); ``rows`` and
    ``head`` are the table; ``swipe=(i, j)`` offers a before/after slider that uncovers layer j over layer i."""
    from .. import credit as CR
    from ..look import themes as T

    th = T.get(theme)
    esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731
    table = ""
    if rows:
        table = "<table><thead><tr>" + "".join(f'<th class="{"n" if i else ""}">{esc(h)}</th>' for i, h in enumerate(head)) + "</tr></thead><tbody>" + "".join(
            "<tr>" + "".join(f'<td class="{"n" if i else ""}">{esc(v)}</td>' for i, v in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table>"
    thin = []
    for ln in list(lines)[:4000]:
        ln = np.asarray(ln)
        if len(ln) >= 2:
            thin.append([[round(float(y), 4), round(float(x), 4)] for x, y in ln[:: max(1, len(ln) // 400)]])
    data = dict(box=[round(float(v), 6) for v in box], layers=layers, lines=thin, line_colour=th.ink if th.mood == "light" else "#ffffff", fallback=fallback, swipe=list(swipe) if swipe else None,
                points=points or [], point_colour=th.accent)
    who = CR.author_line(author)
    out = (TEMPLATE.replace("__LEAFLET__", LEAFLET).replace("__TITLE__", esc(title)).replace("__SUB__", esc(sub)).replace("__BIG__", esc(big)).replace("__BIGSUB__", esc(big_sub))
           .replace("__BG__", th.bg).replace("__INK__", th.ink).replace("__MUTED__", th.muted).replace("__ACCENT__", th.accent).replace("__PANEL__", T.mix(th.bg, th.ink, 0.07))
           .replace("__STORY__", f"<p>{esc(story)}</p>" if story else "").replace("__TABLE__", table).replace("__AUTHOR__", f"<strong>{esc(who)}.</strong>" if who else "")
           .replace("__CREDITS__", esc(" · ".join(str(c).rstrip(". ") for c in credits))).replace("__OSM__", esc(OSM_CREDIT))
           .replace("__FALLBACK__", f'<img class="fallback" src="{esc(fallback)}" alt="The map as a picture">' if fallback else "")
           .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    path = Path(path)
    path.write_text(out, encoding="utf-8", newline="\n")
    return path


def flood_page(path, where, d, an, theme, title, sub, credits, author, lines, story="", fallback=None) -> Path:
    """The interactive page of one flood map: radar before, radar after (with a swipe), new water, water before,
    permanent water; the table of districts."""
    from ..look import themes as T
    from . import sheet as SH

    c = SH.colours(theme)
    g = d["grid"]
    r = an["runs"][an["top"]]
    grey = lambda db: np.repeat(np.clip((np.nan_to_num(db, nan=-25.0) + 25.0) / 22.0, 0, 1)[..., None], 3, -1)  # noqa: E731
    L = [layer("Radar before", grey(d["before_db"]), np.isfinite(d["before_db"]), g["box"], on=False),
         layer(f"Radar after ({r['date']})", grey(d["after"][an["top"]]["db"]), np.isfinite(d["after"][an["top"]]["db"]), g["box"], on=False),
         dict(layer("Permanent water (JRC)", T.rgb(c["permanent"]), d["permanent"], g["box"]), colour=c["permanent"]),
         dict(layer("Water before the event", T.rgb(c["prior"]), r["water_before"], g["box"]), colour=c["prior"]),
         dict(layer("New water (flood)", T.rgb(c["flood"]), r["flood"], g["box"]), colour=c["flood"])]
    n = an["numbers"]
    rows = [(q["name"], f"{q['km2']:,.0f}", f"{100 * q['share']:.0f} %") for q in an["rows"] if q["km2"] >= 0.5][:20]
    return write(path, title, sub, g["box"], L, theme, big=f"{n['flooded_km2']:,.0f} km²", big_sub=f"of new water on {r['date']} ({100 * n['share_of_seen']:.0f} % of what the radar saw inside the map). "
                 "Switch the radar pictures on and move the before | after slider.", lines=[ln for lev in ("admin2", "admin1", "country") for ln in lines.get(lev, [])],
                 rows=rows, head=("District", "New water, km²", "Share of the district seen"), credits=credits, author=author, story=story, fallback=fallback, swipe=(0, 1))
