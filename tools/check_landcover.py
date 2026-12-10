"""Check the pages of the land-cover, land-cover change and flood before/after explorers.

* Links: every relative link, image, poster and video of the explorer and item pages exists (case included); every
  Colab / GitHub link points at a real file of this repository.
* Privacy: no local paths, e-mail addresses or Earth Engine project ids in the public files of this section.
* With ``--browser``: each page at 360, 390, 768 and 1440 px wide: no sideways scroll, no broken image, tap targets
  at least 44 px high, no text under 12 px; the code box of an explorer page follows the form.

    python tools/check_landcover.py [--browser] [--shots DIR]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as cat  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SIZES = ((360, 800), (390, 844), (768, 1024), (1440, 900))
PAGES = ["explore-landcover.html", "explore-landcover-change.html", "explore-flood-before-after.html"]


def pages() -> list[Path]:
    return [DOCS / p for p in PAGES if (DOCS / p).exists()] + sorted(DOCS.glob("item-explore-landcover-*.html")) + \
        sorted(DOCS.glob("item-explore-landchange-*.html")) + sorted(DOCS.glob("item-explore-floodchange-*.html"))


def exact(p: Path) -> bool:
    return p.is_file() and p.name in [q.name for q in p.parent.iterdir()]


def links() -> int:
    bad = 0
    for page in pages():
        s = page.read_text(encoding="utf-8")
        for r in sorted(set(re.findall(r'(?:href|src|poster)="([^"#][^"]*)"', s))):
            if r.startswith(("data:", "mailto:", "javascript:")):
                continue
            if r.startswith("http"):
                for base in (cat.COLAB + "/", cat.BLOB + "/"):
                    if r.startswith(base) and not exact(ROOT / r[len(base):]):
                        print(f"BAD repository link in {page.name}: {r}")
                        bad += 1
                continue
            if not exact(page.parent / r.split("#")[0].split("?")[0]):
                print(f"MISSING in {page.name}: {r}")
                bad += 1
    print(f"links: {len(pages())} pages checked, {bad} problem(s)")
    return bad


def privacy() -> int:
    bad = 0
    files = [*pages(), *sorted((DOCS / "media" / "explore").glob("landcover_*.json")), *sorted((DOCS / "media" / "explore").glob("floodchange_*.json")),
             *sorted((DOCS / "media" / "explore").glob("*_view.html")), *sorted((ROOT / "tutorials" / "explorers").glob("3[123]_*")),
             *sorted((ROOT / "gismaps" / "compare").glob("*.py")), *sorted((ROOT / "gismaps" / "landcover").glob("*.py")),
             *sorted((ROOT / "gismaps" / "floodchange").glob("*.py")), ROOT / "README_COMPARE.md"]
    words = "|".join(bytes.fromhex(h).decode() for h in ("616f66642d64617461", "616e7468726f706963", "636c61756465"))  # private folder + tool names
    pat = re.compile(r"[A-Za-z]:[\\/]+(Users|Geophysical)|" + words + r"|@[a-z0-9-]+\.(com|org|edu)", re.I)
    for f in files:
        if not f.is_file() or f.suffix not in (".html", ".json", ".py", ".ipynb", ".md"):
            continue
        for m in pat.finditer(f.read_text(encoding="utf-8", errors="ignore")):
            print(f"PRIVATE? {f.relative_to(ROOT)}: {m.group(0)}")
            bad += 1
    print(f"privacy: {len(files)} files checked, {bad} problem(s)")
    return bad


def browser(shots: Path | None) -> int:
    from playwright.sync_api import sync_playwright

    bad = 0
    with sync_playwright() as p:
        b = None
        for ch in ("msedge", "chrome", None):
            try:
                b = p.chromium.launch(channel=ch) if ch else p.chromium.launch()
                break
            except Exception:  # noqa: BLE001
                continue
        for page_file in pages():
            for w, h in SIZES:
                pg = b.new_page(viewport={"width": w, "height": h}, has_touch=w < 1000, is_mobile=w < 1000)
                pg.goto(page_file.resolve().as_uri())
                pg.wait_for_load_state("load")
                pg.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
                pg.wait_for_timeout(1200)
                over = pg.evaluate("Math.max(document.documentElement.scrollWidth, window.innerWidth)") - w
                broken = pg.evaluate("[...document.images].filter(i => !(i.complete && i.naturalWidth > 0) && !i.src.includes('openstreetmap')).map(i => i.src.split('/').pop())")
                small = pg.evaluate("""[...document.querySelectorAll('a.btn, button, nav a, select, input[type=text], .under a, .look')]
                    .filter(e => e.offsetParent !== null && e.getBoundingClientRect().height < 43.5).map(e => e.tagName + ' ' + (e.textContent || '').trim().slice(0, 20))""")
                tiny = pg.evaluate("""[...document.querySelectorAll('body *')].filter(e => e.offsetParent !== null && e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())
                    && parseFloat(getComputedStyle(e).fontSize) < 12 && !e.closest('.leaflet-container')).map(e => e.tagName + ' ' + getComputedStyle(e).fontSize).slice(0, 4)""")
                code_ok = True
                if page_file.name in PAGES:
                    before = pg.evaluate("document.getElementById('clicmd').textContent")
                    pg.select_option("#f_theme", "blueprint")
                    pg.dispatch_event("#f_theme", "input")
                    code_ok = "blueprint" in pg.evaluate("document.getElementById('clicmd').textContent") and before != ""
                if shots:
                    shots.mkdir(parents=True, exist_ok=True)
                    pg.screenshot(path=str(shots / f"{page_file.stem}_{w}.png"), full_page=w < 1000)
                n = (over > 0) + len(broken) + len(small) + len(tiny) + (not code_ok)
                if n:
                    print(f"{page_file.name} @ {w}: wider by {over} px | broken {broken} | small tap targets {small[:4]} | tiny text {tiny} | code follows form {code_ok}")
                bad += n
                pg.close()
        b.close()
    print(f"browser: {len(pages())} pages x {len(SIZES)} widths, {bad} problem(s)")
    return bad


if __name__ == "__main__":
    bad = links() + privacy()
    if "--browser" in sys.argv:
        bad += browser(Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None)
    print("OK" if not bad else f"{bad} problem(s)")
    sys.exit(1 if bad else 0)
