"""gismaps.compare.nbtools: small helpers the land-cover and flood notebooks share.

``settings_from_env(globals())``  lets the automated combination test set the notebook's form values (environment
                                  variables ``GISMAPS_SET_<NAME>`` holding JSON); does nothing in normal use
``start_earth_engine(project)``   sign in to Google (Colab) and start Earth Engine with your project; returns False
                                  (with a message saying why and what to do) instead of stopping the notebook
``show(made)``                    show the posters, the GIF and the film a ``make`` call wrote
``banner(kind, title, line)``     a coloured box: "run", "change", "wait", "stop"
"""
from __future__ import annotations

import json
import os
from pathlib import Path

PLACEHOLDER = "your-gcp-project"
COLOURS = {"run": ("#E8F5E9", "#2E7D32"), "change": ("#FFF3E0", "#E65100"), "wait": ("#E3F2FD", "#1565C0"), "stop": ("#FFEBEE", "#C62828")}


def settings_from_env(ns: dict) -> None:
    """Overwrite form values from ``GISMAPS_SET_<NAME>`` environment variables (JSON). Only the tests set them."""
    for k, v in os.environ.items():
        if k.startswith("GISMAPS_SET_"):
            name = k[len("GISMAPS_SET_"):]
            if name in ns:
                ns[name] = json.loads(v)


def banner(kind: str, title: str, line: str = "") -> None:
    from .. import nb

    bg, fg = COLOURS.get(kind, COLOURS["run"])
    if not nb.in_notebook():
        print(f"[{kind.upper()}] {title}" + (f" — {line}" if line else ""))
        return
    from IPython.display import HTML, display

    display(HTML(f'<div style="background:{bg};border:3px solid {fg};border-left:14px solid {fg};border-radius:6px;padding:10px 14px;margin:6px 0;color:#1b1b1b">'
                 f'<div style="color:{fg};font-weight:bold;font-size:17px">{title}</div>' + (f'<div style="font-size:14px;margin-top:4px">{line}</div>' if line else "") + "</div>"))


def start_earth_engine(project_id: str | None, log=print) -> bool:
    """Sign in to Google (on Colab), authenticate Earth Engine and start it with your project.

    Returns True when Earth Engine is ready, False when it is not (the message says why and what to do). The project
    id goes into the environment variable ``GOOGLE_CLOUD_PROJECT`` for this session only; nothing is written to a file."""
    pid = (project_id or "").strip()
    if not pid or pid.lower() in ("your-gcp-project", "your-project-id", "my-project"):
        pid = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if not pid or pid.lower() in ("your-gcp-project", "your-project-id", "my-project"):
        banner("change", "No Earth Engine project set: the notebook uses the no-key route",
               f'To use Earth Engine, replace "{PLACEHOLDER}" in the settings cell by the ID of your Google Cloud project (see the guide in this notebook) and run again.')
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
        pass
    except Exception as e:  # noqa: BLE001
        log(f"Google sign-in did not finish ({str(e)[:120]})")
    try:
        try:
            ee.Initialize(project=pid)
        except Exception:  # noqa: BLE001  (no stored sign-in yet: ask once, then try again)
            ee.Authenticate()
            ee.Initialize(project=pid)
        ee.Number(1).getInfo()
    except Exception as e:  # noqa: BLE001
        banner("stop", "Earth Engine did not start: the notebook uses the no-key route",
               f"{str(e)[:220]} — check the project ID, that the project is registered for Earth Engine "
               "(console.cloud.google.com/earth-engine) and that the Earth Engine API is enabled.")
        return False
    banner("run", "Earth Engine is ready", f"project {pid[:3]}… (the ID stays in this session only)")
    return True


def show(made: dict, width: int = 960) -> None:
    """Show the pictures a ``make`` call wrote (a plain script prints their names)."""
    from .. import nb

    for k in ("poster", "slider_poster", "pair", "multiples"):
        if made.get(k):
            if nb.in_notebook():
                nb.show(made[k], width)
            else:
                print(f"{k}: {made[k]}")
    if made.get("gif"):
        if nb.in_notebook():
            import base64

            from IPython.display import HTML, display

            b = base64.b64encode(Path(made["gif"]).read_bytes()).decode("ascii")
            display(HTML(f'<img src="data:image/gif;base64,{b}" width="{min(width, 640)}">'))
        else:
            print("gif:", made["gif"])
    for k in ("video", "timelapse"):
        if made.get(k):
            nb.video(made[k], min(width, 720), max_mb=12.0) if nb.in_notebook() else print(f"{k}:", made[k])
    if made.get("page"):
        print("interactive page:", made["page"], "(open it in a browser; on Colab: download it from the Files panel)")


def looks() -> list[str]:
    """The names of all looks (themes) of the look kit, the default first."""
    from ..look import themes as T

    return T.names()


def looks_sheet(path, cols: int = 5):
    """A small picture of every look: its ground, land, sea, data colours and accent, with its name and mood."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    from ..look import themes as T

    names = T.names()
    rows = -(-len(names) // cols)
    fig = plt.figure(figsize=(cols * 2.6, rows * 1.55), dpi=110)
    for i, n in enumerate(names):
        th = T.get(n)
        ax = fig.add_axes([(i % cols) / cols + 0.006, 1 - (i // cols + 1) / rows + 0.01, 1 / cols - 0.012, 1 / rows - 0.02])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 6)
        ax.axis("off")
        ax.add_patch(Rectangle((0, 0), 10, 6, fc=th.bg, ec=th.muted, lw=0.8))
        ax.add_patch(Rectangle((0.5, 2.2), 4.2, 2.6, fc=th.sea or th.bg2, ec="none"))
        ax.add_patch(Rectangle((2.4, 2.2), 2.3, 2.6, fc=th.land, ec=th.coast, lw=1))
        for k, c in enumerate(th.stops("seq")):
            ax.add_patch(Rectangle((5.2 + k * 4.3 / len(th.stops("seq")), 3.2), 4.3 / len(th.stops("seq")), 1.6, fc=c, ec="none"))
        ax.add_patch(Rectangle((5.2, 2.2), 4.3, 0.7, fc=th.accent, ec="none"))
        ax.text(0.5, 1.1, n, color=th.ink, fontsize=9.5, fontweight="bold", va="center")
        ax.text(9.5, 1.1, th.mood, color=th.muted, fontsize=8, va="center", ha="right")
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def make_styles(make, styles, **choice) -> list:
    """Make the same map in up to three looks. ``styles``: a list of look names (``looks()``) or "default" (the
    explorer's own look); more than three, or an unknown name, stops with a plain message. Returns the ``make`` results."""
    from ..look import themes as T

    styles = [styles] if isinstance(styles, str) else list(styles)
    if not 1 <= len(styles) <= 3:
        raise ValueError(f"STOP - styles takes one to three looks (got {len(styles)})")
    bad = [s for s in styles if s != "default" and s not in T.names()]
    if bad:
        raise ValueError(f"STOP - unknown look {bad}; the looks are: default, {', '.join(T.names())}")
    out = []
    for s in styles:
        kw = dict(choice, theme=None if s == "default" else s)
        out.append(make(**kw))
    return out
