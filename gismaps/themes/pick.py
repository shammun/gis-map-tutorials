"""gismaps.themes.pick: choose a point by tapping a map in a notebook, and read a form from outside (tests).

    from gismaps.themes import pick
    pick.pick_on_map(start=(23.7, 90.4), zoom=5)      # a Leaflet map (OpenStreetMap tiles); tap or click a place
    point = pick.point(POINT)                         # the tapped point if there is one, else the "lat, lon" text, else ""

On Google Colab the tap is sent to Python (``google.colab.output.register_callback``), kept in ``pick.SELECTED`` and
confirmed under the map with the place in words; then run the cells below the map again (Runtime > Run after).
Anywhere else the map shows "lat, lon" to copy into the form. The map is Leaflet 1.9.4, loaded by this code from
unpkg.com: nobody writes JavaScript, and nothing but choosing the point depends on it (the form's text box does the
same job). Every control is a tap target of at least 44 px and the map is as wide as the screen.
"""
from __future__ import annotations

SELECTED: tuple[float, float] | None = None     # the last tapped point (lat, lon)
_CALLBACK = "gismaps.themes.pick"
_count = [0]

_MAP_HTML = """
<style>
#__ID__ .leaflet-bar a{width:44px;height:44px;line-height:44px;font-size:24px}
#__ID___msg{font:16px/1.5 system-ui,sans-serif;padding:10px 4px;min-height:24px;white-space:pre-line}
</style>
<div id="__ID__" style="width:100%;height:56vh;min-height:320px;max-height:560px;border-radius:8px"></div>
<div id="__ID___msg">__PROMPT__ Pinch or use + and - to zoom.</div>
<script>
(function () {
  var id = "__ID__", start = [__LAT__, __LON__], zoom = __ZOOM__, callback = "__CALLBACK__";
  function init() {
    var map = L.map(id, {zoomControl: true, touchZoom: true, tap: true, worldCopyJump: true}).setView(start, zoom);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {maxZoom: 10,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map);
    var marker = null, msg = document.getElementById(id + "_msg");
    map.on("click", function (e) {
      var lon = ((e.latlng.lng + 540) % 360) - 180;
      var lat = e.latlng.lat.toFixed(3), text = lat + ", " + lon.toFixed(3);
      if (marker) { map.removeLayer(marker); }
      marker = L.marker(e.latlng).addTo(map).bindPopup(text).openPopup();
      var colab = callback && window.google && google.colab && google.colab.kernel;
      if (!colab) { msg.textContent = "Copy this into the POINT box of the form, then run the cells again: " + text; return; }
      msg.textContent = "Sending " + text + " ...";
      google.colab.kernel.invokeFunction(callback, [parseFloat(lat), lon], {}).then(function (r) {
        var j = r && r.data && r.data["application/json"];
        msg.textContent = (j && j.text) || ("Selected: " + text);
      }).catch(function (err) {
        msg.textContent = "Copy this into the POINT box of the form: " + text + " (" + err + ")";
      });
    });
    setTimeout(function () { map.invalidateSize(); }, 300);
  }
  var css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
  document.head.appendChild(css);
  if (window.L && window.L.map) { init(); return; }
  var js = document.createElement("script");
  js.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
  js.onload = init;
  document.head.appendChild(js);
})();
</script>
"""


def map_html(start=(15.0, 88.0), zoom: int = 3, prompt: str = "Tap the map to choose the place.", callback: str = "") -> str:
    """The Leaflet 1.9.4 map as one piece of HTML (full width, 56 % of the window height, pinch zoom)."""
    _count[0] += 1
    return (_MAP_HTML.replace("__ID__", f"thememap{_count[0]}").replace("__LAT__", f"{float(start[0]):.4f}")
            .replace("__LON__", f"{float(start[1]):.4f}").replace("__ZOOM__", str(int(zoom))).replace("__PROMPT__", prompt)
            .replace("__CALLBACK__", callback))


def describe(lat: float, lon: float) -> str:
    """The point in words (country, nearest large town), for the line under the map."""
    from . import placenames

    try:
        return placenames.now_over(lat, lon)["text"]
    except Exception as err:  # noqa: BLE001  (the point is kept; only the words are lost)
        return f"({type(err).__name__}: {err})"


def pick_on_map(start=(15.0, 88.0), zoom: int = 3, prompt: str = "Tap the map to choose the place.", on_pick=describe) -> None:
    """Show the map. A tap keeps the point in ``pick.SELECTED``; ``on_pick(lat, lon)`` gives the text shown under
    the map. In a plain script this only says how to pass a point."""
    from .. import nb

    if not nb.in_notebook() and not nb.in_colab():
        print('(the map needs a notebook; in a script give the point as POINT = "lat, lon")')
        return
    from IPython.display import HTML, JSON, display

    if nb.in_colab():
        from google.colab import output

        def on_tap(lat, lon):
            global SELECTED
            SELECTED = (float(lat), float(lon))
            extra = ""
            if on_pick is not None:
                try:
                    extra = "\n" + str(on_pick(float(lat), float(lon)))
                except Exception as err:  # noqa: BLE001
                    extra = f"\n({type(err).__name__}: {err})"
            return JSON({"text": f"Selected: {lat:.3f}, {lon:.3f}. Now run the cells below the map again (Runtime > Run after)." + extra})

        output.register_callback(_CALLBACK, on_tap)
        display(HTML(map_html(start, zoom, prompt, _CALLBACK)))
        return
    display(HTML(map_html(start, zoom, prompt)))


def point(text: str = "") -> str:
    """The point to use as "lat, lon": the one tapped on the map, else the text of the form, else ""."""
    if SELECTED is not None:
        return f"{SELECTED[0]:.3f}, {SELECTED[1]:.3f}"
    return str(text or "").strip()


def settings_from_env(names: dict, var: str = "GIS_THEME_SETTINGS") -> None:
    """Set a form from outside: ``GIS_THEME_SETTINGS="NAME=value;NAME=value"`` and the command-line options
    ``--preset NAME``, ``--full``, ``--outputs poster,gif,video``, ``--data latest|recorded`` overwrite the given globals (booleans, numbers and
    text are told apart by the value the form already has). This is how a tutorial script makes one ready-made map
    again: ``python tutorials/themes/01_population.py --preset nigeria --outputs poster,gif,video --full``."""
    import os
    import sys

    items = [i for i in os.environ.get(var, "").split(";") if i.strip()]
    argv = sys.argv[1:] if not ("ipykernel" in sys.modules) else []
    for k, a in enumerate(argv):
        if a == "--preset" and k + 1 < len(argv):
            items.append(f"PRESET={argv[k + 1]}")
        elif a == "--full":
            items.append("FULL_SIZE=True")
        elif a == "--data" and k + 1 < len(argv) and "DATA" in names:
            items.append(f"DATA={argv[k + 1]}")
        elif a == "--outputs" and k + 1 < len(argv):
            want = {"mp4": "video", "movie": "video"}
            got = {want.get(o.strip(), o.strip()) for o in argv[k + 1].split(",")}
            items += [f"MAKE_POSTER={'poster' in got}", f"MAKE_GIF={'gif' in got}", f"MAKE_VIDEO={'video' in got}"]
    for item in items:
        key, _, value = item.partition("=")
        key, value = key.strip(), value.strip()
        if key not in names:
            raise KeyError(f"no setting named {key}")
        old = names[key]
        names[key] = (value == "True") if isinstance(old, bool) else type(old)(float(value)) if isinstance(old, (int, float)) else value


def show_gif(path, width: int = 640, max_mb: float = 6.0) -> None:
    """Show a GIF inline in a notebook (embedded, so it plays in a saved notebook too); large files are only named."""
    from pathlib import Path

    from .. import nb

    if path is None:
        return
    path = Path(path)
    mb = path.stat().st_size / 1e6
    if not nb.in_notebook() or mb > max_mb:
        print(f"GIF: {path} ({mb:.1f} MB)")
        return
    import base64

    from IPython.display import HTML, display

    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    display(HTML(f'<img src="data:image/gif;base64,{b64}" style="width:100%;max-width:{width}px;height:auto" alt="animation">'))


def look_gallery(width: int = 960) -> None:
    """Show the style gallery: one ready-made map in its own look and in every theme of ``gismaps.look`` (the picture
    ships with the site; from a clone it is read from ``docs/media/themes/looks``, else from the published site)."""
    from pathlib import Path

    from .. import nb
    from ..look import themes as LT

    print('THEME = ""  keeps the own look of the topic; the themes:', ", ".join(LT.names()))
    rel = Path("docs") / "media" / "themes" / "looks" / "gallery.jpg"
    for f in (Path(__file__).resolve().parents[2] / rel, Path.cwd() / rel, Path.cwd().parent.parent / rel):
        if f.exists():
            nb.picture(f, width)
            return
    if nb.in_notebook():
        from IPython.display import HTML, display

        display(HTML('<img src="https://shammun.github.io/gis-map-tutorials/media/themes/looks/gallery.jpg" '
                     f'style="width:100%;max-width:{width}px;height:auto" alt="The same map in every theme">'))


def map_looks(topic: str, width: int = 960) -> None:
    """Show the ready-made maps of one topic in the looks made for them (rows: the maps; first column: the own look).
    The picture ships with the site; from a clone it is read from ``docs/media/themes/variants``."""
    from pathlib import Path

    from .. import nb
    from . import topic_name

    name = topic_name(topic)
    rel = Path("docs") / "media" / "themes" / "variants" / f"sheet_{name}.jpg"
    for f in (Path(__file__).resolve().parents[2] / rel, Path.cwd() / rel, Path.cwd().parent.parent / rel):
        if f.exists():
            nb.picture(f, width)
            return
    if nb.in_notebook():
        from IPython.display import HTML, display

        display(HTML(f'<img src="https://shammun.github.io/gis-map-tutorials/media/themes/variants/sheet_{name}.jpg" '
                     f'style="width:100%;max-width:{width}px;height:auto" alt="The ready-made maps of {name} in their looks">'))
