"""Look variants of the ready-made "World in motion" maps: each map again in a few themes that suit it.

    python tools/themes_variants.py --list             # the variants and which are made
    python tools/themes_variants.py --make [topic [preset]]   # make the missing ones (poster FULL, GIF and short film quick size)
    python tools/themes_variants.py --index            # write variants.json, the small pictures and the sheet per topic again

A variant is the same command with ``--theme <name>`` added. A themed map is drawn by the Map Studio (``gismaps.look``)
from the inputs that ship with the package. The maps the studio has no scene for (``NATIVE``) keep their own layout and
take the colours, ground and palette of a dark theme (``gismaps.themes.native_look``): their glow of light needs a
dark ground.

Environment: ``GIS_OUT`` (work folder), ``GIS_LIGHT_LOCK`` (a folder taken with mkdir around each job, optional).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs" / "media" / "themes" / "variants"

VARIANTS = {
    ("population", "bangladesh"): ("paper_atlas", "risograph", "sand_terracotta", "ocean_deep", "night_satellite"),
    ("population", "nigeria"): ("sand_terracotta", "pastel_morning", "blueprint", "ocean_deep", "night_satellite"),
    ("economy", "electricity_africa"): ("mono_newspaper", "paper_atlas", "sand_terracotta", "ocean_deep", "night_satellite"),
    ("animals", "turkey_vultures"): ("paper_atlas", "tropical", "nordic_light", "night_satellite", "ocean_deep"),
    ("animals", "humpback_whales"): ("ocean_deep", "nordic_light", "paper_atlas", "night_satellite", "risograph"),
    ("animals", "ospreys"): ("tropical", "pastel_morning", "paper_atlas", "ocean_deep", "night_satellite"),
    ("vortex", "ssw_2021"): ("ink_wash", "nordic_light", "chalkboard", "ocean_deep", "night_satellite"),
    ("vortex", "stable_2020"): ("nordic_light", "blueprint", "pastel_morning", "ocean_deep", "night_satellite"),
    ("vortex", "split_2018"): ("ink_wash", "paper_atlas", "chalkboard", "ocean_deep", "night_satellite"),
    ("seaice", "arctic_september"): ("nordic_light", "paper_atlas", "blueprint", "ocean_deep", "night_satellite"),
    ("seaice", "arctic_march"): ("nordic_light", "pastel_morning", "chalkboard", "ocean_deep", "night_satellite"),
    ("quakes", "world_m6"): ("night_satellite", "paper_atlas", "sand_terracotta", "ocean_deep", "risograph"),
    # the own layout in a dark theme's colours (gismaps.themes.native_look)
    ("population", "bangladesh_change"): ("chalkboard", "night_satellite", "ocean_deep", "blueprint", "risograph_dark"),
    ("economy", "gdp_world"): ("ocean_deep", "chalkboard", "blueprint", "night_satellite", "risograph_dark"),
    ("economy", "lights_bangladesh"): ("ocean_deep", "night_satellite", "chalkboard", "blueprint", "risograph_dark"),
    ("seaice", "antarctic_february"): ("ocean_deep", "night_satellite", "chalkboard", "blueprint", "risograph_dark"),
    ("quakes", "japan"): ("ocean_deep", "blueprint", "chalkboard", "night_satellite", "risograph_dark"),
    ("quakes", "sumatra"): ("ocean_deep", "night_satellite", "chalkboard", "blueprint", "risograph_dark"),
}
NATIVE = {("population", "bangladesh_change"), ("economy", "gdp_world"), ("economy", "lights_bangladesh"),
          ("seaice", "antarctic_february"), ("quakes", "japan"), ("quakes", "sumatra")}
NOT_THEMED: dict = {}
_WAS_NOT_THEMED = {
    ("population", "bangladesh_change"): "the studio draws the people of a year, not the change between two years",
    ("economy", "gdp_world"): "the studio draws one region at a time, not the whole world",
    ("economy", "lights_bangladesh"): "night lights are not among the studio's indicators",
    ("seaice", "antarctic_february"): "the studio ships the Arctic only",
    ("quakes", "japan"): "Japan is not among the studio's earthquake regions",
    ("quakes", "sumatra"): "a circle around a point is not among the studio's earthquake regions",
}


def stem_of(topic: str, key: str, theme: str) -> str:
    return f"{topic}_{key}__{theme}"


def command(topic: str, key: str, theme: str, full: bool = True) -> str:
    return f"python -m gismaps.themes {topic} make --preset {key} --theme {theme} --outputs poster,gif,video" + (" --full" if full else "")


def python_call(topic: str, key: str, theme: str, full: bool = True) -> str:
    return (f'from gismaps import themes\nmade = themes.make("{topic}", preset="{key}", theme="{theme}", '
            f'outputs=("poster", "gif", "video"), fast={not full})')


def free_ram_gb() -> float:
    try:
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("tot", "avail", "a", "b", "c", "d", "e")]

        m = M()
        m.n = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.avail / 2**30
    except Exception:
        return 99.0


def with_light_lock(who: str, fn):
    lock = os.environ.get("GIS_LIGHT_LOCK")
    if not lock:
        return fn()
    lock, waited = Path(lock), 0
    while True:
        if free_ram_gb() > 4.0:
            try:
                lock.mkdir()
                break
            except FileExistsError:
                pass
        if waited % 600 == 0:
            print(f"waiting for the light lock ({waited // 60} min)", flush=True)
        time.sleep(3)
        waited += 3
    mine = f"World in motion themes agent, {who}, pid {os.getpid()}, {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
    try:
        (lock / "owner.txt").write_text(mine)
        return fn()
    finally:
        try:
            if (lock / "owner.txt").read_text() == mine:
                (lock / "owner.txt").unlink()
                lock.rmdir()
        except OSError:
            pass
        time.sleep(6)


def run(args: list[str]) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIS_WORKERS": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}
    flags = 0x00004000 if os.name == "nt" else 0              # below normal priority
    return subprocess.run([sys.executable, "-m", "gismaps.themes", *args], cwd=ROOT, env=env, capture_output=True, text=True, creationflags=flags)


def place(topic: str, key: str, theme: str, out: Path) -> None:
    """Site copies: a 1920 px JPEG of the FULL poster, the GIF and the short film, and the record with the command."""
    import shutil

    from PIL import Image

    stem = stem_of(topic, key, theme)
    MEDIA.mkdir(parents=True, exist_ok=True)
    im = Image.open(out / f"{stem}.png").convert("RGB")
    full_size = im.size
    im.thumbnail((1920, 1920))
    im.save(MEDIA / f"{stem}.jpg", "JPEG", quality=86, optimize=True)
    has = {}
    for e in ("gif", "mp4"):                                   # (render budget: the quick film only for a few looks)
        for tag in ("_film", "_quick"):                      # the full-size film first, else the quick one
            if (out / f"{stem}{tag}.{e}").exists():
                shutil.copyfile(out / f"{stem}{tag}.{e}", MEDIA / f"{stem}.{e}")
                has[e] = tag
                break
    facts = json.loads((out / f"{stem}.json").read_text(encoding="utf-8"))
    rec = dict(topic=topic, preset=key, theme=theme, command=command(topic, key, theme), python=python_call(topic, key, theme),
               poster_px=list(full_size),
               film=("full size, 1920 x 1080" if has.get("mp4") == "_film" else
                     "quick size (1280 x 720); the command with --full makes it 1920 x 1080" if (topic, key) in NATIVE
                     else "quick size (960 x 540); the command with --full makes it 1920 x 1080"),
               drawn_by=("the topic's own layout in the colours of the theme (gismaps.themes.native_look)" if (topic, key) in NATIVE
                         else "the Map Studio (gismaps.look)"),
               files=dict(poster=f"{stem}.jpg", **({"gif": f"{stem}.gif"} if has.get("gif") else {}),
                          **({"video": f"{stem}.mp4"} if has.get("mp4") else {})),
               studio={k: v for k, v in facts.items() if k not in ("files", "outputs", "size")})
    (MEDIA / f"{stem}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


def index() -> dict:
    """variants.json: per ready-made map the variants that are on the site (read by the item pages and the notebook)."""
    from gismaps.look import themes as LT

    out = {}
    for (topic, key), names in VARIANTS.items():
        rows = []
        for t in names:
            s = stem_of(topic, key, t)
            if all((MEDIA / f"{s}.{e}").exists() for e in ("jpg", "json")):
                try:
                    th = LT.get(t)
                except ValueError:                           # (a dark version made by gismaps.themes.native_look)
                    th = None
                rows.append(dict(theme=t, title=getattr(th, "title", t.replace("_", " ").capitalize()), poster=f"media/themes/variants/{s}.jpg",
                                 gif=f"media/themes/variants/{s}.gif" if (MEDIA / f"{s}.gif").exists() else "",
                                 video=f"media/themes/variants/{s}.mp4" if (MEDIA / f"{s}.mp4").exists() else "",
                                 command=command(topic, key, t), python=python_call(topic, key, t),
                                 film=json.loads((MEDIA / f"{s}.json").read_text(encoding="utf-8")).get("film", "")))
        if rows:
            out[f"{topic}_{key}"] = rows
    MEDIA.mkdir(parents=True, exist_ok=True)
    doc = dict(variants=out, not_themed={f"{t}_{k}": why for (t, k), why in NOT_THEMED.items()})
    (MEDIA / "variants.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    return doc


def sheets() -> None:
    """Per topic one picture of its ready-made maps in their looks (rows: maps; columns: own look, then the variants),
    with the theme name above each, plus a 480 px picture of every variant for the item pages."""
    from PIL import Image, ImageDraw

    from gismaps import themes

    doc = json.loads((MEDIA / "variants.json").read_text(encoding="utf-8"))["variants"]
    w, h, bar = 480, 270, 30
    for topic in themes.TOPICS:
        rows = [(k, doc[f"{topic}_{k}"]) for k in themes.presets(topic) if f"{topic}_{k}" in doc]
        for k, vs in rows:
            for v in vs:
                small = MEDIA / (Path(v["poster"]).stem + "_480.jpg")
                if not small.exists():
                    im = Image.open(ROOT / "docs" / v["poster"]).convert("RGB")
                    im.thumbnail((w, w))
                    im.save(small, "JPEG", quality=82, optimize=True)
        if not rows:
            continue
        cols = 1 + max(len(vs) for _, vs in rows)
        sheet = Image.new("RGB", (cols * w, len(rows) * (h + bar)), (11, 16, 32))
        d = ImageDraw.Draw(sheet)
        for j, (k, vs) in enumerate(rows):
            cells = [(f'{k}: THEME = ""  (own look)', ROOT / "docs" / "media" / "themes" / f"{topic}_{k}_800.jpg")]
            cells += [(f'THEME = "{v["theme"]}"', ROOT / "docs" / v["poster"]) for v in vs]
            for i, (label, f) in enumerate(cells):
                im = Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS)
                sheet.paste(im, (i * w, j * (h + bar) + bar))
                d.text((i * w + 8, j * (h + bar) + 9), label, fill=(241, 237, 228))
        sheet.save(MEDIA / f"sheet_{topic}.jpg", "JPEG", quality=84, optimize=True)


def make(only: list[str]) -> int:
    out = Path(os.environ.get("GIS_OUT", ROOT / "out" / "themes")) / "variants"
    out.mkdir(parents=True, exist_ok=True)
    bad = 0
    for (topic, key), names in VARIANTS.items():
        if only and (topic != only[0] or (len(only) > 1 and key != only[1])):
            continue
        for t in names:
            stem = stem_of(topic, key, t)
            if (MEDIA / f"{stem}.json").exists():
                continue
            base = [topic, "make", "--preset", key, "--theme", t, "--out", str(out)]
            t0 = time.time()

            def job():
                r1 = run([*base, "--outputs", "poster", "--full", "--stem", stem])
                if r1.returncode:
                    return r1
                return run([*base, "--outputs", "gif,video", "--stem", stem + "_quick"])

            r = with_light_lock(f"variant {stem} (poster + quick film, single core)", job)
            if r.returncode:
                bad += 1
                print(f"FAIL {stem} ({time.time() - t0:.0f} s)\n{(r.stdout + r.stderr)[-900:]}", flush=True)
                continue
            place(topic, key, t, out)
            sizes = ", ".join(f"{e} {(MEDIA / f'{stem}.{e}').stat().st_size / 1e6:.2f} MB" for e in ("jpg", "gif", "mp4"))
            print(f"made {stem} ({time.time() - t0:.0f} s with waiting): {sizes}", flush=True)
            index()
    index()
    return bad


def main() -> int:
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--make" in sys.argv:
        return 1 if make(names) else 0
    doc = index()
    sheets()
    if "--list" in sys.argv:
        for (topic, key), ts in VARIANTS.items():
            have = [r["theme"] for r in doc["variants"].get(f"{topic}_{key}", [])]
            print(f"{topic} {key}: " + ", ".join(t + ("" if t in have else " (to make)") for t in ts))
        for (topic, key), why in NOT_THEMED.items():
            print(f"{topic} {key}: no theme ({why})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
