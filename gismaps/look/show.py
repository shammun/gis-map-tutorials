"""gismaps.look.show: small helpers for the looks notebooks (a GIF inline, code with the changed lines marked, a strip
of small frames of one map in several looks). A plain script only prints what a notebook would show."""
from __future__ import annotations

import base64
import html
from pathlib import Path

from .. import nb


def gif(path, width: int = 720) -> None:
    """Show a GIF inline in a notebook, as wide as the page up to ``width`` px."""
    if not nb.in_notebook():
        print("gif:", path)
        return
    from IPython.display import HTML, display

    b64 = base64.b64encode(Path(path).read_bytes()).decode("ascii")
    display(HTML(f'<img src="data:image/gif;base64,{b64}" style="width:100%;max-width:{width}px;height:auto" alt="animation">'))


def changed(before: str, after: str) -> list[int]:
    """The numbers (from 0) of the lines of ``after`` that are not in ``before`` (new or changed lines)."""
    import difflib

    out = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(a=before.splitlines(), b=after.splitlines(), autojunk=False).get_opcodes():
        if tag in ("replace", "insert"):
            out += list(range(j1, j2))
    return out


def code(text: str, before: str | None = None, title: str | None = None) -> None:
    """Show a piece of code; with ``before``, the lines that are new or changed against it are marked.

    In a notebook the marked lines have a yellow ground and a bar at the left; in a plain script they start with ">".
    """
    marks = set(changed(before, text)) if before is not None else set()
    lines = text.splitlines()
    if not nb.in_notebook():
        if title:
            print(title)
        for i, ln in enumerate(lines):
            print((">" if i in marks else " ") + " " + ln)
        return
    from IPython.display import HTML, display

    rows = []
    for i, ln in enumerate(lines):
        style = "background:#fff3b0;border-left:5px solid #e65100;" if i in marks else "border-left:5px solid transparent;"
        rows.append(f'<div style="{style}padding:1px 10px;white-space:pre-wrap;overflow-wrap:anywhere">{html.escape(ln) or "&nbsp;"}</div>')
    head = f'<div style="font:bold 14px sans-serif;color:#1b1b1b;margin:0 0 6px">{html.escape(title)}</div>' if title else ""
    top = f'<div style="padding:0 14px">{head}</div>' if head else ""
    display(HTML('<div style="background:#f7f7f4;color:#1b1b1b;border:1px solid #cfcfc8;border-radius:6px;padding:10px 0;margin:6px 0;'
                 'font:13.5px/1.5 Consolas,Menlo,monospace">' + top + "".join(rows) + "</div>"))


def looks_strip(explorer: str, looks, width: int = 1100, scale: float = 0.5, **choices):
    """One map in several looks, side by side: ``looks`` is a list of dicts of look choices (theme, chart, icon ...).

    Returns the list of the small frames as arrays (and shows them in a notebook)."""
    import numpy as np

    from . import studio

    frames = []
    for look in looks:
        sc = studio.scene(explorer, **{**choices, **look})
        fr = sc.frame(1.0, scale)
        frames.append(fr.image())
        fr.close()
    h = min(f.shape[0] for f in frames)
    gap = np.full((h, 12, 3), 255, np.uint8)
    row = []
    for f in frames:
        row += [f[:h], gap]
    nb.picture(np.concatenate(row[:-1], axis=1), width=width)
    return frames
