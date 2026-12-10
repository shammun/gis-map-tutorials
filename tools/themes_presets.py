"""Make the ready-made maps of the "World in motion" section and place them on the site.

    python tools/themes_presets.py                         # every ready-made map, full size (hours of rendering)
    python tools/themes_presets.py population              # the maps of one topic
    python tools/themes_presets.py vortex ssw_2021 --fast  # one map, the quick small version
    python tools/themes_presets.py --place-only            # only copy what is already in the output folder to the site

Each map is made by its recorded command (``python -m gismaps.themes <topic> make --preset <name> --outputs
poster,gif,video --full``) into ``$GIS_OUT`` (default ``out/themes``). Then the site copies are written to
``docs/media/themes/``: the poster as JPG (full size, 800 px, a 640 x 360 thumbnail), the video (re-encoded smaller),
a small GIF, and the JSON record of the parameters.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MEDIA = ROOT / "docs" / "media" / "themes"


def make(topic: str, key: str, out: Path, full: bool = True) -> None:
    cmd = [sys.executable, "-m", "gismaps.themes", topic, "make", "--preset", key, "--outputs", "poster,gif,video", "--out", str(out)]
    if full:
        cmd.append("--full")
    env = dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    print(" ".join(cmd[1:]), flush=True)
    subprocess.run(cmd, check=True, env=env, cwd=ROOT)


def place(topic: str, key: str, out: Path) -> bool:
    """Write the site copies of one map; False if its files are not in ``out``."""
    from PIL import Image

    from gismaps.styles.common import ffmpeg_exe

    stem = f"{topic}_{key}"
    png, mp4, js = out / f"{stem}.png", out / f"{stem}.mp4", out / f"{stem}.json"
    if not (png.exists() and mp4.exists() and js.exists()):
        return False
    MEDIA.mkdir(parents=True, exist_ok=True)
    im = Image.open(png).convert("RGB")
    im.save(MEDIA / f"{stem}.jpg", "JPEG", quality=88, optimize=True)
    small = im.copy()
    small.thumbnail((800, 800))
    small.save(MEDIA / f"{stem}_800.jpg", "JPEG", quality=84, optimize=True)
    w, h = im.size
    box = (0, 0, w, h) if abs(w / h - 16 / 9) < 0.01 else ((w - h * 16 // 9) // 2, 0, (w + h * 16 // 9) // 2, h)
    im.crop(box).resize((640, 360), Image.LANCZOS).save(MEDIA / f"{stem}_thumb.jpg", "JPEG", quality=82, optimize=True)
    ff = ffmpeg_exe()
    subprocess.run([ff, "-v", "error", "-y", "-i", str(mp4), "-vf", "scale=1280:-2:flags=lanczos", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-crf", "24", "-preset", "slow", "-movflags", "+faststart", str(MEDIA / f"{stem}.mp4")], check=True)
    vf = "fps=8,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run([ff, "-v", "error", "-y", "-i", str(mp4), "-filter_complex", vf, str(MEDIA / f"{stem}.gif")], check=True)
    shutil.copyfile(js, MEDIA / f"{stem}.json")
    sizes = ", ".join(f"{p.suffix[1:]} {p.stat().st_size / 1e6:.1f} MB" for p in (MEDIA / f"{stem}.jpg", MEDIA / f"{stem}.mp4", MEDIA / f"{stem}.gif"))
    print(f"placed {stem}: {sizes}", flush=True)
    return True


LOOK_TOPIC, LOOK_PRESET = "quakes", "world_m6"          # the map of the style gallery


def looks(out: Path) -> None:
    """The style gallery: the same ready-made map once in its own look and once in every theme of ``gismaps.look``
    (quick size), as small pictures in ``docs/media/themes/looks/`` plus one sheet of all of them and ``looks.json``."""
    import json

    from PIL import Image, ImageDraw

    from gismaps import themes
    from gismaps.look import themes as LT

    dst = MEDIA / "looks"
    dst.mkdir(parents=True, exist_ok=True)
    names, rows = ["default", *LT.names()], []
    for name in names:
        kw = {} if name == "default" else {"theme": name}
        made = themes.make(LOOK_TOPIC, preset=LOOK_PRESET, outputs=("poster",), out_dir=out / "looks", stem=f"look_{name}", log=lambda *a: None, **kw)
        im = Image.open(made["poster"]).convert("RGB")
        im.thumbnail((640, 640))
        im.save(dst / f"{name}.jpg", "JPEG", quality=84, optimize=True)
        title = "The topic's own look" if name == "default" else LT.get(name).title if hasattr(LT.get(name), "title") else name.replace("_", " ").capitalize()
        rows.append(dict(theme="" if name == "default" else name, title=title, picture=f"media/themes/looks/{name}.jpg"))
        print("look", name, flush=True)
    cols, w, h = 3, 480, 270
    sheet = Image.new("RGB", (cols * w, ((len(rows) + cols - 1) // cols) * (h + 28)), (11, 16, 32))
    d = ImageDraw.Draw(sheet)
    for i, r in enumerate(rows):
        im = Image.open(dst / f"{Path(r['picture']).name}").resize((w, h), Image.LANCZOS)
        x, y = (i % cols) * w, (i // cols) * (h + 28)
        sheet.paste(im, (x, y + 28))
        d.text((x + 8, y + 8), f'theme = "{r["theme"]}"' if r["theme"] else 'theme = ""  (the default)', fill=(241, 237, 228))
    sheet.save(dst / "gallery.jpg", "JPEG", quality=84, optimize=True)
    (dst / "looks.json").write_text(json.dumps(dict(topic=LOOK_TOPIC, preset=LOOK_PRESET, looks=rows), indent=1), encoding="utf-8")


def main() -> int:
    from gismaps import themes

    if "--looks" in sys.argv:
        looks(Path(os.environ.get("GIS_OUT", ROOT / "out" / "themes")))
        return 0

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(os.environ.get("GIS_OUT", ROOT / "out" / "themes"))
    topics = [themes.topic_name(args[0])] if args else list(themes.TOPICS)
    for topic in topics:
        keys = [args[1]] if len(args) > 1 else list(themes.presets(topic))
        for key in keys:
            if "--place-only" not in sys.argv:
                make(topic, key, out, full="--fast" not in sys.argv)
            if not place(topic, key, out):
                print(f"(nothing to place for {topic} {key} in {out})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
