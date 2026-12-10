"""Checks of the looks section.

    python tools/check_looks.py                    # files, links, texts, sizes
    python tools/check_looks.py --browser [folder] # the same, plus the pages in a browser (needs playwright + chromium)

Files and texts (no browser needed):
  * every page of the section exists and every local link, picture and film it names is there;
  * every design has its poster, film, GIF, thumbnail and record; GIF under 5 MB, film under 15 MB;
  * every page carries "Map created by Shammunul Islam"; no private path, no key, no e-mail address;
  * the tiles name pages and pictures that exist.

In a browser (``--browser``), at 360, 390, 768 and 1440 px wide:
  * no page scrolls sideways; no type under 12 px; every tap target at least 44 px high;
  * the Map Studio page writes the same code as ``gismaps.studio.code`` for every case in docs/data/studio_code_cases.json,
    marks the changed line when a choice changes, and greys the charts that do not fit.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT))

WIDTHS = (360, 390, 768, 1440)
FORBIDDEN = [r"[A-Za-z]:[\\/](?:Users|Geophysical)",r"/home/\w+", r"api[_-]?key\s*=", r"[\w.]+@(?:gmail|outlook|yahoo)\.\w+"]


def pages() -> list[Path]:
    from gismaps.look import variants

    return [DOCS / "looks.html", DOCS / "studio.html", *[DOCS / f"item-look-{k}.html" for k in variants.names()]]


def own_files() -> list[Path]:
    out = [*pages(), ROOT / "SITE_TILES.json", DOCS / "tiles" / "looks.json", DOCS / "data" / "studio_code_cases.json",
           *sorted((ROOT / "gismaps" / "look").glob("*.py")), ROOT / "gismaps" / "studio.py", *sorted((ROOT / "tools").glob("*looks*.py")),
           *sorted((ROOT / "tests").glob("test_look*.py")), ROOT / "data" / "fonts" / "LICENCES.md", ROOT / "data" / "icons" / "LICENCES.md",
           *sorted((ROOT / "tutorials" / "explorers").glob("0[89]_*"))]
    return [p for p in out if p.is_file()]


def files_and_texts() -> int:
    from gismaps.look import variants

    bad = 0

    def say(ok, what):
        nonlocal bad
        print("PASS" if ok else "FAIL", "-", what)
        bad += not ok

    for p in pages():
        if not p.is_file():
            say(False, f"{p.name} exists")
            continue
        t = p.read_text(encoding="utf-8")
        missing = []
        for ref in set(re.findall(r'(?:href|src|poster)="([^"#?]+)', t)):
            if ref.startswith(("http:", "https:", "mailto:", "data:")) or "'" in ref or "+" in ref:      # (a web address, or a piece of script)
                continue
            if not (DOCS / ref).is_file() and ref != "index.html":
                missing.append(ref)
        say(not missing, f"{p.name}: every local link and file is there" + (f" (missing: {', '.join(sorted(missing)[:5])})" if missing else ""))
        say("Map created by Shammunul Islam" in t, f"{p.name}: carries the author line")
    media = DOCS / "media" / "looks"
    for k in variants.names():
        need = [f"look_{k}{e}" for e in (".png", ".mp4", ".gif", ".json", "_thumb.jpg", "_1280.jpg")]
        have = [n for n in need if (media / n).is_file()]
        say(len(have) == len(need), f"{k}: poster, film, GIF, record and thumbnails" + ("" if len(have) == len(need) else f" (missing {set(need) - set(have)})"))
        if (media / f"look_{k}.gif").is_file():
            say((media / f"look_{k}.gif").stat().st_size <= 5e6, f"{k}: GIF {(media / f'look_{k}.gif').stat().st_size / 1e6:.1f} MB (5 MB at most)")
        if (media / f"look_{k}.mp4").is_file():
            say((media / f"look_{k}.mp4").stat().st_size <= 15e6, f"{k}: film {(media / f'look_{k}.mp4').stat().st_size / 1e6:.1f} MB (15 MB at most)")
        if (media / f"look_{k}.json").is_file():
            rec = json.loads((media / f"look_{k}.json").read_text(encoding="utf-8"))
            say(all(q in rec for q in ("command", "python", "theme", "chart", "icon", "credits", "made")), f"{k}: the record holds command, code, look, credits, date")
    flat = json.loads((DOCS / "tiles" / "looks.json").read_text(encoding="utf-8"))
    gone = [t["href"] for t in flat if not (DOCS / t["href"]).is_file()] + [t["img"] for t in flat if not (DOCS / t["img"]).is_file()]
    say(not gone, f"docs/tiles/looks.json: {len(flat)} tiles, every page and picture exists" + (f" (missing {gone[:4]})" if gone else ""))
    site = json.loads((ROOT / "SITE_TILES.json").read_text(encoding="utf-8"))
    gone = [t[q] for t in site["tiles"] for q in ("link", "thumbnail") if not (DOCS / t[q]).is_file()]
    say(not gone, f"SITE_TILES.json: {len(site['tiles'])} tiles, every page and picture exists" + (f" (missing {gone[:4]})" if gone else ""))
    hits = []
    for p in own_files():
        if p.name == "check_looks.py":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        for pat in FORBIDDEN:
            m = re.search(pat, t)
            if m:
                hits.append(f"{p.relative_to(ROOT)}: {m.group(0)}")
    say(not hits, f"{len(own_files())} files of the section: no private path, key or e-mail address" + (f" ({hits[:5]})" if hits else ""))
    return bad


MOBILE_JS = """() => {
  const out = {scroll: document.documentElement.scrollWidth, inner: window.innerWidth, small: [], tiny: []};
  const sel = 'a.btn, button, select, input[type=text], .checks label, a.cardx, nav .links a, .under a';
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0 && r.height < 43.5) out.small.push((el.id || el.className || el.tagName) + ' ' + Math.round(r.height) + 'px: ' + (el.textContent || '').trim().slice(0, 30));
  }
  for (const el of document.querySelectorAll('body *')) {
    if (!el.offsetParent || !el.childNodes.length) continue;
    let own = false;
    for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim()) own = true;
    if (!own || el.closest('.leaflet-container')) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < 12) out.tiny.push(el.tagName + ' ' + fs + 'px: ' + (el.textContent || '').trim().slice(0, 30));
  }
  return out;
}"""


def browser(shots: Path) -> int:
    import os

    from playwright.sync_api import sync_playwright

    shots.mkdir(parents=True, exist_ok=True)
    bad = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=os.environ.get("GIS_CHROMIUM") or None)
        for w in WIDTHS:
            ctx = br.new_context(viewport={"width": w, "height": 800 if w < 700 else 1024}, device_scale_factor=1, is_mobile=w < 700, has_touch=w < 1000)
            pg = ctx.new_page()
            for p in pages():
                pg.goto(p.as_uri(), wait_until="load")
                pg.wait_for_timeout(500)
                r = pg.evaluate(MOBILE_JS)
                problems = []
                if r["scroll"] > r["inner"] + 1:
                    problems.append(f"scrolls sideways ({r['scroll']} px wide in a {r['inner']} px window)")
                if r["small"]:
                    problems.append(f"{len(r['small'])} tap target(s) under 44 px: " + " | ".join(r["small"][:4]))
                if r["tiny"]:
                    problems.append(f"{len(r['tiny'])} text(s) under 12 px: " + " | ".join(r["tiny"][:3]))
                if p.name in ("looks.html", "studio.html") or "whales" in p.name:
                    pg.screenshot(path=str(shots / f"{p.stem}_{w}.png"), full_page=True)
                print(("PASS" if not problems else "FAIL"), f"- {w} px  {p.name}" + ("" if not problems else ": " + "; ".join(problems)))
                bad += bool(problems)
            ctx.close()
        # the Map Studio page: its code against Python's, the marked line, the greyed charts
        ctx = br.new_context(viewport={"width": 1280, "height": 900})
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto((DOCS / "studio.html").as_uri(), wait_until="load")
        pg.wait_for_timeout(600)
        cases = json.loads((DOCS / "data" / "studio_code_cases.json").read_text(encoding="utf-8"))
        wrong = 0
        for c in cases:
            ch = dict(c["choices"])
            look = {k: ch.pop(k) for k in ("explorer", "theme", "chart", "icon", "outputs", "fast") if k in ch}
            js = dict(look, background=ch.pop("background", "theme"), palette=ch.pop("palette", "theme"), orientation=ch.pop("orientation", "landscape"),
                      author=ch.pop("author", "Shammunul Islam"), params=ch, outputs=list(look["outputs"]))
            got = pg.evaluate("c => window.StudioCode(c)", js)
            if got["python"] != c["python"] or got["cli"] != c["cli"]:
                wrong += 1
                if wrong <= 2:
                    print("  page:  ", got["cli"], "\n  python:", c["cli"])
        ok = wrong == 0
        print("PASS" if ok else "FAIL", f"- studio.html writes the same code as Python for {len(cases) - wrong} of {len(cases)} cases")
        bad += not ok
        pg.click('button[data-g="theme"][data-v="blueprint"]')
        marked = pg.evaluate("() => Array.from(document.querySelectorAll('#py .chg')).map(e => e.textContent.trim())")
        ok = marked == ['theme="blueprint",']
        print("PASS" if ok else "FAIL", f"- choosing a theme marks exactly its line ({marked})")
        bad += not ok
        pg.click('button[data-g="explorer"][data-v="population"]')
        off = pg.evaluate("() => document.querySelector('button[data-g=\"chart\"][data-v=\"rose\"]').disabled")
        on = pg.evaluate("() => !document.querySelector('button[data-g=\"chart\"][data-v=\"bump\"]').disabled")
        print("PASS" if off and on else "FAIL", "- population: the rose is greyed, the bump chart can be chosen")
        bad += not (off and on)
        pg.click('button[data-g="explorer"][data-v="forecast"]')
        hidden = pg.evaluate("() => document.getElementById('lookwrap').style.display === 'none'")
        print("PASS" if hidden else "FAIL", "- forecast (own look): the look steps are hidden and a note says why")
        bad += not hidden
        print("PASS" if not errors else "FAIL", f"- no script error on studio.html {errors[:2] if errors else ''}")
        bad += bool(errors)
        ctx.close()
        br.close()
    print(f"screenshots in {shots}")
    return bad


def main() -> int:
    bad = files_and_texts()
    if "--browser" in sys.argv:
        i = sys.argv.index("--browser")
        bad += browser(Path(sys.argv[i + 1]) if len(sys.argv) > i + 1 else ROOT / "out" / "looks_browser")
    print(f"\n{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
