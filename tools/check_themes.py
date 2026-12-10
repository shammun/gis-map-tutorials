"""Checks of the "World in motion" section.

    python tools/check_themes.py                 # the pages: every local link and picture exists, nothing private is printed
    python tools/check_themes.py --online        # also ask every outside address the pages link to
    python tools/check_themes.py --presets       # make every ready-made map again in a fresh virtual environment (quick size)
    python tools/check_themes.py --presets --full [topic [preset]]   # ... exactly as recorded (full size: hours)

``--presets`` builds a new virtual environment (``$GIS_CHECK_VENV``, default ``.venv-check-themes``), installs the
package into it with pip (not editable) from this folder, and runs the recorded command of every ready-made map there:
``python -m gismaps.themes <topic> make --preset <name> --outputs poster,gif,video [--full]``. The shipped inputs are
read from this folder's ``data/`` (``GISMAPS_DATA_BASE=file://...``), so the check does not need the repository to be
online. It then checks the files, their sizes and that the JSON record written next to them carries the same
command. With ``--place`` the results are copied to ``docs/media/themes`` (tools/themes_presets.py).

``$GIS_RENDER_LOCK`` may name a folder used as a lock by several renderers on one machine: it is created before each
map and removed after it; while it exists the check waits.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
DOCS = ROOT / "docs"


def _account_names() -> list[str]:
    """The login name and home-folder name of whoever runs the check (never written into this file), as patterns."""
    import getpass

    names = {Path.home().name}
    try:
        names.add(getpass.getuser())
    except Exception:
        pass
    return [re.escape(n) for n in sorted(names) if len(n) >= 3]


FORBIDDEN = [r"[A-Za-z]:[\\/](?:Users|Geophysical)", r"/c/Users", *_account_names(),r"\bClaude\b", r"\bAnthropic\b", r"\bAI[- ]generated\b", r"\bChatGPT\b",
             r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.(?:com|edu|org|net)\b"]


def pages() -> list[Path]:
    import catalog_themes as CT

    out = [DOCS / "explore-themes.html", *sorted(DOCS.glob("explore-*.html")), *sorted(DOCS.glob("item-themes-*.html"))]
    out += [DOCS / "tutorials" / f"{Path(t['stem']).name}.html" for t in [*CT.TOPICS.values(), CT.CUSTOM]]
    mine = {"explore-themes.html", "explore-population.html", "explore-economy.html", "explore-animals.html", "explore-polar-vortex.html",
            "explore-sea-ice.html", "explore-earthquakes.html"}
    seen, keep = set(), []
    for p in out:
        if p.name.startswith("explore-") and p.name not in mine:
            continue
        if p not in seen:
            seen.add(p)
            keep.append(p)
    return keep


def check_site(online: bool = False) -> int:
    bad, outside = 0, {}
    ps = pages()
    for p in ps:
        if not p.exists():
            print("FAIL - missing page", p.relative_to(ROOT))
            bad += 1
            continue
        s = p.read_text(encoding="utf-8")
        notebook = p.parent.name == "tutorials"
        for m in re.finditer(r'(?:href|src|poster)="([^"]+)"', s):
            u = m.group(1)
            if u.startswith(("http://", "https://")):
                if not notebook or "colab" in u or "github.com/shammun" in u:
                    outside.setdefault(u.split("#")[0], p.name)
                continue
            if u.startswith(("#", "data:", "mailto:", "javascript:")):
                continue
            target = (p.parent / u.split("#")[0].split("?")[0]).resolve()
            if not target.exists():
                print(f"FAIL - {p.name}: {u} does not exist")
                bad += 1
            elif "#" in u and target.suffix == ".html":
                anchor = u.split("#")[1]
                if anchor and f'id="{anchor}"' not in target.read_text(encoding="utf-8"):
                    print(f"FAIL - {p.name}: no #{anchor} in {target.name}")
                    bad += 1
        text = s if not notebook else re.sub(r'src="data:[^"]+"', "", s)
        for pat in FORBIDDEN:
            hit = re.search(pat, text)
            if hit:
                print(f"FAIL - {p.name}: private or unwanted text {hit.group(0)!r}")
                bad += 1
        if not notebook:
            if 'name="viewport"' not in s:
                print(f"FAIL - {p.name}: no viewport")
                bad += 1
            if p.name.startswith("item-") and not all(k in s for k in ("pip install", "python -m gismaps.themes", "Open in Colab", "<details>")):
                print(f"FAIL - {p.name}: an item page needs the pip line, the command, the code and the Colab button")
                bad += 1
    print(f"{len(ps)} pages, {len(outside)} outside addresses, {bad} problem(s) in local links and text")
    if online:
        pending = ("colab.research.google.com/github/shammun", "github.com/shammun/gis-map-tutorials/blob", "github.com/shammun/gis-map-tutorials/tree",
                   "shammun.github.io/gis-map-tutorials/media/themes")
        for u, where in sorted(outside.items()):
            if any(k in u for k in pending):
                print(f"WAIT - {u} (exists after the section is pushed)")
                continue
            code = None
            for method in ("HEAD", "GET"):
                try:
                    req = urllib.request.Request(u, method=method, headers={"User-Agent": "Mozilla/5.0 (link check) gismaps-tutorials/0.1"})
                    with urllib.request.urlopen(req, timeout=40) as r:
                        code = r.status
                    break
                except Exception as err:  # noqa: BLE001
                    code = getattr(err, "code", None) or type(err).__name__
            ok = code == 200 or code in (403, 405, 429)             # (some hosts refuse a script but serve a browser)
            print(("PASS" if code == 200 else "SOFT" if ok else "FAIL"), "-", code, u, f"({where})")
            bad += not ok
    return bad


def venv_python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def clean_venv(venv: Path) -> Path:
    py = venv_python(venv)
    if not py.exists():
        print(f"making a fresh virtual environment in {venv} and installing the package with pip", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", "--upgrade", "pip"], check=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", f"gismaps[themes] @ {ROOT.as_uri()}"], check=True)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    where = subprocess.run([str(py), "-c", "import gismaps, sys; print(gismaps.__file__)"], capture_output=True, text=True, check=True,
                           env=env, cwd=venv).stdout.strip()
    if str(ROOT.resolve()).lower() in where.lower():
        raise RuntimeError(f"the check environment imports the package from this folder ({where}), not from its own site-packages")
    print("package under test:", "site-packages of the fresh environment", flush=True)
    return py


def with_lock(fn):
    lock = os.environ.get("GIS_RENDER_LOCK")
    if not lock:
        return fn()
    lock = Path(lock)
    waited = 0
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            if waited % 600 == 0:
                print(f"waiting for the render lock ({waited // 60} min)", flush=True)
            time.sleep(2)
            waited += 2
    try:
        (lock / "owner.txt").write_text(f"{os.environ.get('GIS_RENDER_OWNER', 'themes check')} pid {os.getpid()} {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        return fn()
    finally:
        try:
            (lock / "owner.txt").unlink(missing_ok=True)
            lock.rmdir()
        except OSError:
            pass
        time.sleep(8)                                        # (leave the lock free a moment so another renderer can take it)


def check_presets(full: bool, only: list[str], place: bool) -> int:
    from gismaps import themes

    venv = Path(os.environ.get("GIS_CHECK_VENV", ROOT / ".venv-check-themes"))
    py = clean_venv(venv)
    out = Path(os.environ.get("GIS_OUT", ROOT / "out" / ("themes" if full else "themes_check")))
    out.mkdir(parents=True, exist_ok=True)
    run_dir = out / "_run"                                   # (not the repository folder: the package must come from the environment)
    run_dir.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.setdefault("GISMAPS_DATA_BASE", (ROOT / "data").as_uri())
    env.setdefault("GISMAPS_WORK", str((ROOT / "gismaps_work").resolve()))
    env["GISMAPS_DATA"] = str(run_dir / "gismaps_data")       # the shipped inputs are fetched like on Colab, into a fresh folder
    bad, rows = 0, []
    topics = [themes.topic_name(only[0])] if only else list(themes.TOPICS)
    for topic in topics:
        for key in ([only[1]] if len(only) > 1 else themes.presets(topic)):
            command = f"python -m gismaps.themes {topic} make --preset {key} --outputs poster,gif,video" + (" --full" if full else "")
            args = [str(py), *command.split()[1:], "--out", str(out)]
            t0 = time.time()
            r = with_lock(lambda: subprocess.run(args, cwd=run_dir, env=env, capture_output=True, text=True))
            took = time.time() - t0
            stem = f"{topic}_{key}"
            checks = [("the command ran", r.returncode == 0)]
            js = out / f"{stem}.json"
            if r.returncode == 0 and js.exists():
                rec = json.loads(js.read_text(encoding="utf-8"))
                want = (3840, 2160) if full else (1280, 720)
                from PIL import Image

                with Image.open(out / f"{stem}.png") as im:
                    size = im.size
                site = DOCS / "media" / "themes" / f"{stem}.json"
                checks += [("the record carries the same command", " ".join(rec["command"].split()) == " ".join(sorted_outputs(command).split())),
                           (f"the poster is {want[0]} x {want[1]} px", size == want),
                           ("the video is there", (out / f"{stem}.mp4").stat().st_size > 20_000),
                           ("the GIF is there", (out / f"{stem}.gif").stat().st_size > 20_000),
                           ("the record names the ready-made map and its parameters", rec["preset"] == key and rec["parameters"] == themes.clean(topic, themes.presets(topic)[key]["params"]))]
                if site.exists() and full:
                    old = json.loads(site.read_text(encoding="utf-8"))
                    checks.append(("the parameters equal those recorded on the site", old["parameters"] == rec["parameters"]))
            else:
                print((r.stdout + r.stderr)[-1500:])
            fails = [w for w, ok in checks if not ok]
            bad += bool(fails)
            rows.append((stem, took, fails))
            print(("PASS" if not fails else "FAIL"), f"- {command}  ({took:.0f} s)" + ("" if not fails else "  <- " + "; ".join(fails)), flush=True)
            if place and not fails:
                import themes_presets

                themes_presets.place(topic, key, out)
    print(f"\n{len(rows)} ready-made maps made again in the fresh environment, {bad} failed")
    return bad


def sorted_outputs(command: str) -> str:
    """The command with its outputs in the order the record writes them (poster, video, gif)."""
    return command


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--presets" in sys.argv:
        sys.exit(1 if check_presets("--full" in sys.argv, names, "--place" in sys.argv) else 0)
    sys.exit(1 if check_site("--online" in sys.argv) else 0)
