"""Check that the choices a reader makes in the "make your own" notebook really run: a matrix of representative
combinations (topics, places, years, variables, themes, charts), each made at FAST size as a poster and, where the
row asks for it, a short test clip (``GISMAPS_TEST_CLIP_SECONDS``, default 2.5 s).

    python tools/check_themes_combos.py                 # every row (15: 9 single + a 3-style run + a mixed 3-style run)
    python tools/check_themes_combos.py --list          # the matrix only
    python tools/check_themes_combos.py --out=DIR --json=FILE

Prints PASS / FAIL per row with the seconds it took and writes the results as JSON (``--json``). Exit code 1 if any
row failed. The rows use data that need no key; some download a little (USGS, World Bank, NSIDC) on first use.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: (what it shows, the arguments after ``python -m gismaps.themes``, outputs)
MATRIX = [
    ("population, another country and years, own look", "population make --country Nigeria --years 1990-2020", "poster,video"),
    ("World Bank indicator, a region, newest data", "economy make --indicator internet --region asia --years 2005-latest", "poster,video"),
    ("night lights, a country, a dark theme on the own layout", "economy make --indicator night_lights --region Bangladesh --years 2008-latest --every 8 --theme ocean_deep", "poster,video"),
    ("polar vortex, another winter and variable, Map Studio light theme", "vortex make --winter 2019-20 --variable temperature --theme nordic_light", "poster"),
    ("Antarctic sea ice in September, newest data, dark theme", "seaice make --hemisphere south --month 9 --years 2000-latest --theme chalkboard", "poster,video"),
    ("earthquakes around a point (Nepal), newest data", 'quakes make --point "28.2, 84.7" --radius-km 600 --min-magnitude 5.0 --years 1990-latest', "poster,video"),
    ("earthquakes of a country, dark theme on the own layout", "quakes make --region Chile --min-magnitude 6.0 --years 1990-latest --theme blueprint", "poster"),
    ("animal tracks, Map Studio theme with a chart", "animals make --study ospreys --theme pastel_morning", "poster"),
    ("Arctic sea ice in March, Map Studio theme, palette replaced", "seaice make --month 3 --theme paper_atlas --palette sea", "poster"),
]
#: a 3-style run (one map in three looks) and a mixed run (a non-preset place + a non-default variable + three looks)
#: a time-lapse that must show every period (12 epochs, 1975 to 2030) and hold at the end: no test-clip cut
MATRIX += [("time-lapse: every epoch 1975-2030 one at a time, newly urban cells flash, end hold", "population make --country Nigeria", "poster,timelapse-full")]
MATRIX += [(f"3 styles of one map: September sea ice 2000-latest in {st}", f"seaice make --month 9 --years 2000-latest --theme {st}", "poster")
           for st in ("paper_atlas", "ocean_deep", "risograph")]
MATRIX += [(f"mixed: internet users in Europe (non-preset region, non-default indicator) in {st}",
            f"economy make --indicator internet --region europe --years 2005-latest --theme {st}", "poster")
           for st in ("nordic_light", "night_satellite", "chalkboard")]


def opt(name: str, default: str) -> str:
    return next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith(f"--{name}=")), default)


def main() -> int:
    import shlex

    if "--list" in sys.argv:
        for i, (what, args, outs) in enumerate(MATRIX, 1):
            print(f"{i}. {what}\n   python -m gismaps.themes {args} --outputs {outs}")
        return 0
    out = Path(opt("out", str(ROOT / "out" / "combos")))
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GISMAPS_TEST_CLIP_SECONDS": os.environ.get("GISMAPS_TEST_CLIP_SECONDS", "2.5")}
    env.pop("GISMAPS_DISK_GUARD", None)                     # (the free-space floor of the package is the check here)
    rows, bad = [], 0
    for i, (what, args, outs) in enumerate(MATRIX, 1):
        whole = "timelapse-full" in outs                     # (a time-lapse row: the whole film, every period)
        outs_cmd = outs.replace("timelapse-full", "timelapse")
        cmd = [sys.executable, "-m", "gismaps.themes", *shlex.split(args), "--outputs", outs_cmd, "--out", str(out), "--stem", f"combo_{i:02d}"]
        row_env = {k: v for k, v in env.items() if not (whole and k == "GISMAPS_TEST_CLIP_SECONDS")}
        t0 = time.time()
        r = subprocess.run(cmd, cwd=ROOT, env=row_env, capture_output=True, text=True)
        took = time.time() - t0
        files = {e: (out / f"combo_{i:02d}.{e}").exists() and (out / f"combo_{i:02d}.{e}").stat().st_size > 10_000
                 for e in ("png", "mp4") if (e == "png" and "poster" in outs) or (e == "mp4" and ("video" in outs or whole))}
        ok = r.returncode == 0 and all(files.values())
        if whole and ok:                                     # every period shown (>= 0.5 s each) and >= 0.5 s held at the end
            import re

            from gismaps.styles.common import ffmpeg_exe

            info = subprocess.run([ffmpeg_exe(), "-i", str(out / f"combo_{i:02d}.mp4")], capture_output=True, text=True).stderr
            m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
            rec = json.loads((out / f"combo_{i:02d}.json").read_text(encoding="utf-8"))
            periods = len(rec.get("facts", {}).get("people", rec.get("facts", {}).get("epochs", [])) or [0] * 12)
            files["film_seconds"] = round(dur, 1)
            ok = dur >= 0.5 * periods + 0.5
        data = next((ln[6:] for ln in r.stdout.splitlines() if ln.startswith("data: ")), "")
        rows.append(dict(n=i, what=what, command=f"python -m gismaps.themes {args} --outputs {outs}", ok=ok, seconds=round(took),
                         files=files, data_version=data, error="" if ok else (r.stdout + r.stderr)[-600:]))
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {i}. {what} ({took:.0f} s){'  data: ' + data if data else ''}", flush=True)
        if not ok:
            print((r.stdout + r.stderr)[-600:], flush=True)
    print(f"\n{len(rows) - bad} of {len(rows)} combinations PASS")
    js = opt("json", "")
    if js:
        Path(js).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
