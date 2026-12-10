"""gismaps.look.render: a scene -> poster (PNG), film (MP4), GIF, and the JSON record that lets anyone make it again.

    from gismaps.look import scenes, render
    sc = scenes.scene("cyclones", area="bay_of_bengal", theme="paper_atlas", chart="ridgeline")
    made = render.make(sc, "out", "bay_of_bengal_paper_atlas", outputs=("poster", "gif", "video"), fast=True)

``fast=True``: a 1920 x 1080 poster and a 960 x 540 film at 15 frames a second (a minute or two on a free Colab
runtime). ``fast=False``: a 3840 x 2160 poster and a 1920 x 1080 film at 30 frames a second.
A film opens on the empty map, runs the scene's clock, and holds the finished picture at the end.
"""
from __future__ import annotations

import datetime as _dt
import json
import time
from pathlib import Path

from . import mapkit as MK

OUTPUTS = ("poster", "gif", "video")


def poster(scene, path, scale: float = 2.0) -> Path:
    """The finished picture of a scene (film position 1) as a PNG."""
    return scene.frame(1.0, scale).save(path)


def film(scene, path, fps: int = 30, scale: float = 1.0, seconds: float | None = None, lead: float = 0.5, hold: float = 2.6,
         crf: int = 20, log=print, part: tuple[int, int] | None = None) -> Path:
    """The film of a scene.

    Parameters
    ----------
    scene : gismaps.look.scenes.Scene
    path : path
        The MP4 to write.
    fps : int
        Frames a second.
    scale : float
        Output pixels per design pixel (1 = 1920 x 1080).
    seconds : float, optional
        Length of the moving part (default: the scene's own).
    lead, hold : float
        Seconds held on the first and on the finished picture.
    crf : int
        ffmpeg quality (lower = better and larger).
    part : (i, n), optional
        Render only share ``i`` of ``n`` equal shares of the frames (0 <= i < n), for several processes at once; the
        shares are put together with ``join``.
    """
    seconds = float(seconds or scene.seconds)
    base = scene.still_image(scale)
    out = MK.Film(path, (base.shape[1], base.shape[0]), fps, crf)
    n = max(2, int(round(seconds * fps)))
    t0 = time.time()
    first, last = (0, n) if part is None else (part[0] * n // part[1], (part[0] + 1) * n // part[1])
    for k in range(first, last):
        fr = scene.frame(k / (n - 1) * 0.9999, scale, base=base)
        img = fr.image()
        fr.close()
        out.add(img, repeat=1 + (int(lead * fps) if k == 0 else 0))
        if log and k and k % max(1, n // 5) == 0:
            log(f"  film: frame {k} of {n} ({time.time() - t0:.0f} s)")
    if last == n:
        fr = scene.frame(1.0, scale, base=base)
        out.add(fr.image(), repeat=max(1, int(hold * fps)))
        fr.close()
    return out.close()


def join(parts, out) -> Path:
    """Put the shares of a film (``film(..., part=(i, n))``, in order) together without encoding again."""
    import subprocess

    out = Path(out)
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(p).resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    subprocess.run([MK.ffmpeg_exe(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags",
                    "+faststart", str(out)], check=True)
    lst.unlink(missing_ok=True)
    return out


def film_workers(spec: dict, path, workers: int, fps: int, scale: float, log=print) -> Path:
    """The film of a scene rendered by several processes: each builds the scene again from ``spec`` (the checked
    choices of ``gismaps.studio.validate``) and renders one share of the frames; the shares are then joined."""
    import subprocess
    import sys

    path = Path(path)
    parts = [path.with_name(f"{path.stem}.part{i}.mp4") for i in range(workers)]
    procs = [subprocess.Popen([sys.executable, "-m", "gismaps.studio", "_part", json.dumps(spec), str(i), str(workers), str(p), str(fps),
                               str(scale)]) for i, p in enumerate(parts)]
    codes = [p.wait() for p in procs]
    if any(codes):
        raise RuntimeError(f"a film worker failed (exit codes {codes})")
    join(parts, path)
    for p in parts:
        p.unlink(missing_ok=True)
    return path


def make(scene, out_dir="out", stem: str | None = None, outputs=("poster",), fast: bool = True, log=print, record: dict | None = None,
         workers: int = 1, spec: dict | None = None) -> dict:
    """Make the poster, the film and the GIF of a scene, and write the JSON record next to them.

    Parameters
    ----------
    scene : gismaps.look.scenes.Scene
    out_dir : path
    stem : str, optional
        File name without ending (default: ``studio_<explorer>_<theme>``).
    outputs : sequence of str
        Any of "poster", "gif", "video".
    fast : bool
        Quick small versions (see the module text).
    record : dict, optional
        Extra entries for the JSON record (the command, the Python call).
    workers, spec : int, dict
        With ``workers`` > 1 and the scene's checked choices in ``spec``, the film is rendered by that many processes.

    Returns
    -------
    dict
        ``poster``, ``video``, ``gif``, ``json`` (paths, None where not asked for), ``facts`` and ``scene``.
    """
    if isinstance(outputs, str):
        outputs = [o.strip() for o in outputs.split(",") if o.strip()]
    outputs = ["video" if o in ("mp4", "movie", "film") else o for o in outputs]
    bad = [o for o in outputs if o not in OUTPUTS]
    if bad or not outputs:
        raise ValueError(f"outputs are any of {', '.join(OUTPUTS)} (got {outputs!r})")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = stem or f"studio_{scene.explorer}_{scene.theme.name}"
    made = dict(poster=None, video=None, gif=None, json=None, scene=scene)
    t0 = time.time()
    if "poster" in outputs:
        made["poster"] = poster(scene, out_dir / f"{stem}.png", 1.0 if fast else 2.0)
        log(f"poster: {made['poster']} ({time.time() - t0:.0f} s)")
    if "video" in outputs or "gif" in outputs:
        mp4 = out_dir / f"{stem}.mp4"
        if workers > 1 and spec:
            film_workers(spec, mp4, int(workers), 15 if fast else 30, 0.5 if fast else 1.0, log)
        else:
            film(scene, mp4, fps=15 if fast else 30, scale=0.5 if fast else 1.0, log=log)
        log(f"video: {mp4} ({time.time() - t0:.0f} s)")
        if "gif" in outputs:
            made["gif"] = MK.gif_from(mp4, out_dir / f"{stem}.gif", width=480 if fast else 640, fps=8 if fast else 10)
            log(f"gif: {made['gif']}")
        if "video" in outputs:
            made["video"] = mp4
        else:
            mp4.unlink(missing_ok=True)
    from .. import __version__

    facts = scene.facts()
    rec = dict(facts, outputs=list(outputs), size="FAST" if fast else "FULL", made=_dt.date.today().isoformat(), package=f"gismaps {__version__}",
               files={k: Path(made[k]).name for k in ("poster", "video", "gif") if made[k]}, **(record or {}))
    made["json"] = out_dir / f"{stem}.json"
    made["json"].write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    made["facts"] = facts
    return made
