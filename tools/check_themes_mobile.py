"""Mobile check of the "World in motion" pages (needs playwright: pip install playwright; playwright install chromium).

    python tools/check_themes_mobile.py [folder for the screenshots]

Opens every page of the section from disk at 360, 390 and 768 px wide and checks that
  * the page does not scroll sideways (the document is not wider than the window);
  * every tap target (buttons, links drawn as buttons or tiles, form fields, tick boxes with their labels, summary lines)
    is at least 44 px high;
  * no type is smaller than 12 px.
Saves a full-page screenshot of every page at every width.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_themes import DOCS, ROOT, pages  # noqa: E402

WIDTHS = (360, 390, 768)
JS = """() => {
  const out = {scroll: document.documentElement.scrollWidth, inner: window.innerWidth, small: [], tiny: []};
  const sel = 'a.btn, button, select, input[type=text], .ticks label, a.tile, details summary, .crumbs a, nav .links a, .media .under a';
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0 && r.height < 43.5) out.small.push((el.id || el.className || el.tagName) + ' ' + Math.round(r.height) + 'px: ' + (el.textContent || '').trim().slice(0, 30));
  }
  for (const el of document.querySelectorAll('main p, main li, main a, main label, main td, main th, main h4, footer p')) {
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (el.offsetParent && fs < 12) out.tiny.push(el.tagName + ' ' + fs + 'px: ' + (el.textContent || '').trim().slice(0, 30));
  }
  return out;
}"""


def main() -> int:
    from playwright.sync_api import sync_playwright

    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out" / "themes_mobile"
    shots.mkdir(parents=True, exist_ok=True)
    bad = 0
    with sync_playwright() as pw:
        import os

        browser = pw.chromium.launch(executable_path=os.environ.get("GIS_CHROMIUM") or None)      # ($GIS_CHROMIUM: a Chromium you already have)
        for w in WIDTHS:
            ctx = browser.new_context(viewport={"width": w, "height": 800 if w < 700 else 1024}, device_scale_factor=2, is_mobile=w < 700, has_touch=True)
            page = ctx.new_page()
            for p in pages():
                if p.parent.name == "tutorials":                    # (the notebook pages come from nbconvert: only the sideways scroll is checked)
                    page.goto(p.as_uri(), wait_until="domcontentloaded")
                    r = page.evaluate("() => ({scroll: document.documentElement.scrollWidth, inner: window.innerWidth})")
                    ok = r["scroll"] <= r["inner"] + 1
                    print(("PASS" if ok else "FAIL"), f"- {w} px  {p.name}: width {r['scroll']} of {r['inner']}")
                    bad += not ok
                    continue
                page.goto(p.as_uri(), wait_until="load")
                page.wait_for_timeout(400)
                r = page.evaluate(JS)
                problems = []
                if r["scroll"] > r["inner"] + 1:
                    problems.append(f"scrolls sideways ({r['scroll']} px wide in a {r['inner']} px window)")
                if r["small"]:
                    problems.append(f"{len(r['small'])} tap target(s) under 44 px: " + " | ".join(r["small"][:4]))
                if r["tiny"]:
                    problems.append(f"{len(r['tiny'])} text(s) under 12 px: " + " | ".join(r["tiny"][:3]))
                page.screenshot(path=str(shots / f"{p.stem}_{w}.png"), full_page=True)
                print(("PASS" if not problems else "FAIL"), f"- {w} px  {p.name}" + ("" if not problems else ": " + "; ".join(problems)))
                bad += bool(problems)
            ctx.close()
        browser.close()
    print(f"\nscreenshots in {shots}; {bad} problem page(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
