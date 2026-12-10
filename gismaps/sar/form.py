"""gismaps.sar.form: small helpers of the radar notebooks: start Earth Engine with clear messages, show what was
made, show a table of events to choose from, set the form from outside for tests."""
from __future__ import annotations

import json
import os

PAGES = "https://shammun.github.io/gis-map-tutorials"
PLACEHOLDER = "your-gcp-project"
#: the look variants in which every ready-made map is shown on the site, besides its own default look
VARIANTS = {
    "sar_floods": {"sylhet_2022": ("paper_atlas", "nordic_light", "night_satellite"), "sindh_2022": ("sand_terracotta", "classic_dark", "pastel_morning"),
                   "punjab_2025": ("nordic_light", "paper_atlas", "blueprint"), "feni_2024": ("classic_dark", "sand_terracotta", "ocean_deep"),
                   "haor_2020_2024": ("paper_atlas", "classic_dark", "nordic_light")},
    "sar_motion": {"mexico_city": ("paper_atlas", "nordic_light", "sand_terracotta"), "tehran_plains": ("classic_dark", "sand_terracotta", "pastel_morning"),
                   "central_valley": ("nordic_light", "ocean_deep", "paper_atlas")},
    "sar_ships": {"singapore": ("paper_atlas", "ocean_deep", "nordic_light"), "chattogram": ("classic_dark", "pastel_morning", "blueprint"),
                  "suez": ("night_satellite", "sand_terracotta", "nordic_light")},
}
DEFAULT_PRESET = {"sar_floods": "sylhet_2022", "sar_motion": "mexico_city", "sar_ships": "singapore"}
COLOURS = {"run": ("#E8F5E9", "#2E7D32", "UNCHANGED — RUN"), "change": ("#FFF3E0", "#E65100", "CHANGE THIS — then RUN"),
           "wait": ("#E3F2FD", "#1565C0", "WAIT FOR EXPORT — then RUN"), "stop": ("#FFEBEE", "#C62828", "STOP"), "info": ("#ECEFF1", "#546E7A", "READ")}


def settings_from_env(g: dict, var: str = "GIS_FORM") -> None:
    """Replace form values by those of the environment variable ``GIS_FORM`` (a JSON object), when it is set.
    This is how the tests run the notebook with other choices; in normal use it does nothing."""
    text = os.environ.get(var, "").strip()
    if not text:
        return
    for k, v in json.loads(text).items():
        if k in g:
            g[k] = v


def banner(kind: str, title: str, line: str = "") -> None:
    """Show a coloured box in the notebook: "run" (green), "change" (orange), "wait" (blue), "stop" (red)."""
    from .. import nb

    bg, fg, head = COLOURS[kind]
    if not nb.in_notebook():
        print(f"[{head}] {title}" + (f": {line}" if line else ""))
        return
    from IPython.display import HTML, display

    display(HTML(f'<div style="background:{bg};border:3px solid {fg};border-left:14px solid {fg};border-radius:6px;padding:12px 16px;margin:8px 0;color:#1b1b1b">'
                 f'<div style="color:{fg};font-size:19px;font-weight:bold">{head}</div><div style="font-size:16px;font-weight:bold;margin-top:4px">{title}</div>'
                 + (f'<div style="font-size:14px;margin-top:4px">{line}</div>' if line else "") + "</div>"))


def start_earth_engine(project_id: str | None, log=print) -> bool:
    """Sign in to Google (on Colab), authenticate Earth Engine and start it with your project.

    Returns True when Earth Engine is ready and False when it is not (with a message that says why and what to do);
    it never stops the notebook, so the no-key route can still run. The project id is put into the environment
    variable ``GOOGLE_CLOUD_PROJECT`` for this session only; nothing is written to a file."""
    from . import gee

    pid = gee.project_id(project_id)
    if not pid:
        banner("change", "No Earth Engine project set: the notebook continues on the no-key route",
               f'To use Earth Engine, replace "{PLACEHOLDER}" in the settings cell by the ID of your Google Cloud project (see the step-by-step guide above) and run the cell again.')
        return False
    os.environ["GOOGLE_CLOUD_PROJECT"] = pid
    try:
        import ee
    except ImportError:
        banner("stop", "The package earthengine-api is not installed", "Run:  pip install earthengine-api")
        return False
    try:
        from google.colab import auth  # type: ignore

        auth.authenticate_user()                              # (Colab: a pop-up asks which Google account to use)
    except ImportError:
        pass                                                  # (not on Colab: Earth Engine's own sign-in below is enough)
    except Exception as e:  # noqa: BLE001
        log(f"Google sign-in did not finish ({str(e)[:120]})")
    try:
        try:
            ee.Initialize(project=pid)
        except Exception:  # noqa: BLE001  (no stored sign-in yet: ask for it once, then try again)
            ee.Authenticate()
            ee.Initialize(project=pid)
        n = ee.ImageCollection("COPERNICUS/S1_GRD").limit(1).size().getInfo()
        gee._STATE["project"] = pid
        banner("run", "Earth Engine is ready", f"Signed in, project accepted, the Sentinel-1 archive answers ({n} test picture found).")
        return True
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        hint = "Check the project ID, and that the project is registered for Earth Engine (https://console.cloud.google.com/earth-engine)."
        low = msg.lower()
        if "not registered" in low or "not signed up" in low:
            hint = "The project is not registered for Earth Engine yet: open https://console.cloud.google.com/earth-engine, choose the project, register it for noncommercial use."
        elif "permission" in low or "403" in low:
            hint = "Your account may not use this project. Use a project you own, and enable the Earth Engine API for it (https://console.cloud.google.com/apis/library/earthengine.googleapis.com)."
        elif "not found" in low or "404" in low:
            hint = "No project has this ID. Copy the Project ID (not the name, not the number) from https://console.cloud.google.com/ ."
        banner("stop", "Earth Engine did not start: the notebook continues on the no-key route", hint + " The message was: " + msg[:240].replace(pid, "<your project>"))
        return False


def show_outputs(made: dict, width: int = 960) -> None:
    """Show the poster, the GIF and the video of a ``make`` call in the notebook (a plain script names the files)."""
    from .. import nb

    if made.get("poster"):
        nb.show(made["poster"], width)
    if made.get("gif"):
        show_gif(made["gif"], min(width, 640))
    if made.get("video"):
        nb.video(made["video"], min(width, 720), max_mb=12.0)
    if made.get("page"):
        print("interactive page:", made["page"], "(open it in a browser; on Colab: download it from the Files panel)")


def show_gif(path, width: int = 640) -> None:
    from .. import nb

    if not nb.in_notebook():
        print("gif:", path)
        return
    import base64
    from pathlib import Path

    from IPython.display import HTML, display

    b = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    display(HTML(f'<img src="data:image/gif;base64,{b}" style="max-width:100%;width:{width}px;height:auto" alt="animation">'))


def events_table(rows: list, most: int = 40) -> None:
    """The events of the catalogue as a numbered table: the numbers are what ``EVENTS = "0, 3"`` in the form refers to."""
    from .. import nb
    from . import catalogue

    if not nb.in_notebook():
        print(catalogue.table(rows, most))
        return
    import html

    from IPython.display import HTML, display

    head = ("#", "id", "start", "end", "country", "level", "dead", "displaced", "name")
    body = []
    for i, r in enumerate(rows[:most]):
        lev = " / ".join(v for v in dict.fromkeys((r.get("severity") or "", r.get("alert") or "")) if v)
        vals = (i, r["id"], r["start"], r["end"], r["country"], lev, "" if r.get("deaths") is None else f"{r['deaths']:,}", "" if r.get("displaced") is None else f"{r['displaced']:,}", r["name"])
        body.append("<tr>" + "".join(f"<td style='padding:3px 9px;border-bottom:1px solid #ccc'>{html.escape(str(v))}</td>" for v in vals) + "</tr>")
    more = f"<p>... and {len(rows) - most} more</p>" if len(rows) > most else ""
    display(HTML("<table style='border-collapse:collapse;font-size:13px'><tr>" + "".join(f"<th style='padding:3px 9px;text-align:left;border-bottom:2px solid #888'>{h}</th>" for h in head)
                 + "</tr>" + "".join(body) + "</table>" + more))


def pick(rows: list, choice) -> list:
    """The rows a form value means: "all", "0, 3" (numbers of the table), or ids ("DFO:5232, GDACS:1102847")."""
    if isinstance(choice, (list, tuple)):
        choice = ",".join(str(c) for c in choice)
    text = str(choice).strip()
    if text.lower() in ("all", "", "*"):
        return list(rows)
    if text.lower() == "latest":                             # the newest event at least 6 days old (a satellite pass since)
        import datetime as dt

        old = [r for r in rows if r["start"] <= (dt.date.today() - dt.timedelta(days=6)).isoformat()]
        return [max(old, key=lambda r: (r["start"], r["end"]))] if old else []
    out = []
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        if part.isdigit():
            if int(part) >= len(rows):
                raise ValueError(f"the table has rows 0 to {len(rows) - 1}; there is no row {part}")
            out.append(rows[int(part)])
        else:
            hit = [r for r in rows if r["id"].lower() == part.lower()]
            if not hit:
                raise ValueError(f"no event {part!r} in the table; give row numbers (0, 3) or ids as printed (DFO:5232)")
            out.append(hit[0])
    return out


def style_gallery(kind: str = "sar_floods", preset: str | None = None, chosen: str | None = None, width: int = 230) -> None:
    """Pictures to choose a look from, with the code that asks for each under it.

    First the ready-made map ``preset`` (default: the first of the explorer) in the looks it has on the site (its
    own and its variants, the real posters); then the same map as a small still in all thirteen themes. The
    pictures ship with the site (``docs/media/explore``): in a clone of the repository they are read from disk,
    anywhere else from the published site. In a plain script the names are printed instead."""
    import base64
    from pathlib import Path

    from .. import nb
    from ..look import themes as T

    preset = preset or DEFAULT_PRESET[kind]
    if not nb.in_notebook():
        print("looks of", preset, "on the site:", ", ".join(VARIANTS[kind].get(preset, ())))
        for t in T.names():
            print(f'theme="{t}"'.ljust(28), T.get(t).mood.ljust(6), T.get(t).says)
        return
    from IPython.display import HTML, display

    folder = Path(__file__).resolve().parents[2] / "docs" / "media" / "explore"

    def cell(file: str, t: str, w: int, note: str = "") -> str:
        f = folder / file
        src = ("data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode("ascii")) if f.exists() and f.stat().st_size < 400_000 else f"{PAGES}/media/explore/{file}"
        ring = "3px solid #e8833a" if t == chosen else "1px solid #999"
        return (f'<figure style="margin:0;width:{w}px;max-width:46%"><img src="{src}" alt="{T.get(t).title}" style="width:100%;height:auto;border:{ring};border-radius:6px">'
                f'<figcaption style="font:13px/1.3 monospace;margin-top:3px">theme="{t}"<br><span style="font-family:sans-serif;color:#777">{T.get(t).mood}: {T.get(t).says}{note}</span></figcaption></figure>')

    looks = "".join(cell(f"{kind}_{preset}_{t}_800.jpg", t, 300) for t in VARIANTS[kind].get(preset, ()))
    if looks:
        display(HTML(f'<p style="font:15px sans-serif;margin:6px 0"><b>The gallery map "{preset}" in its other looks</b> (the real posters; its page on the site shows them full size):</p>'
                     f'<div style="display:flex;flex-wrap:wrap;gap:12px">{looks}</div><p style="font:15px sans-serif;margin:14px 0 6px"><b>All thirteen themes</b> (small stills of the same map):</p>'))
    display(HTML('<div style="display:flex;flex-wrap:wrap;gap:12px">' + "".join(cell(f"style_{kind}_{t}.jpg", t, width) for t in T.names()) + "</div>"))


def make_with_data(make, data: str = "latest", **kw) -> dict:
    """Call an explorer's ``make`` with ``data="latest"`` (the newest data, looked up now) or ``"recorded"`` (the
    preset's own dates). When the newest data cannot be mapped (no satellite pass yet, no event listed), say so in a
    box and make the recorded version instead. Prints which data were used, first."""
    import datetime as dt

    print(f"data: {'the newest available, looked up on ' + dt.date.today().isoformat() if data == 'latest' else 'the recorded dates of the preset'}")
    try:
        made = make(data=data, **kw)
    except (ValueError, RuntimeError) as e:
        if data != "latest":
            raise
        banner("change", "The newest data could not be mapped: the recorded version is made instead", str(e)[:300])
        made = make(data="recorded", **kw)
    dv = made["record"].get("data_version") or {}
    print("data used:", "; ".join(f"{k} {v}" for k, v in dv.items() if v not in (None, "", [])))
    if "recorded" in str(dv.get("mode", "")) and data == "latest":
        banner("change", "Fell back to an older version", "The map shows the recorded dates of the preset, not the newest data (see the line above).")
    return made
