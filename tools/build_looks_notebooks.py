"""Turn the two looks tutorials (percent format) into notebooks, with the same machinery as build_notebooks.py.

    python tools/build_looks_notebooks.py              # both, executed
    python tools/build_looks_notebooks.py 09           # the ones whose name contains this text
    python tools/build_looks_notebooks.py --no-exec    # write without executing

For each ``tutorials/explorers/NN_name.py`` this writes ``NN_name.ipynb`` (executed in place, outputs kept) and
``NN_name_colab.ipynb`` (no outputs; first a cell with the "Open in Colab" badge, then a setup cell that installs this
repository's package; no keys, no local paths). Edit the ``.py`` files, never the notebooks.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import nbformat as nbf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_notebooks as B  # noqa: E402
import catalog  # noqa: E402
import catalog_looks as L  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
catalog.TUTORIALS.update(L.TUTORIALS)             # (colab_setup reads the "pip" entry there)


def first_cell(stem: str, colab: bool):
    t = L.TUTORIALS[stem]
    name = Path(stem).name
    if colab:
        how = ("**Tap ▸ Runtime ▸ Run all.** No key and no account are needed. The first code cell installs the packages "
               "(about a minute); the pictures and videos appear in the notebook, are written to `/content/out`, and the "
               "last cell offers them as one download. To keep your changes: File ▸ Save a copy in Drive.")
    else:
        how = (f"This is the executed notebook (outputs kept). The same recipe as a script: `{name}.py`; "
               f"for Google Colab: `{name}_colab.ipynb` (the badge opens it).")
    return nbf.v4.new_markdown_cell(
        f"{L.badge(stem)}\n\n**{t['title']}.** {t['one']}\n\n{how}\n\n"
        f"[Gallery]({L.PAGES}/) · [the page of this notebook]({L.PAGES}/{t['page']}) · [repository]({L.GITHUB}) · {L.AUTHOR}")


def build(script: Path, execute: bool = True) -> float | None:
    stem = f"{script.parent.name}/{script.stem}"
    meta = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}
    out = script.with_suffix(".ipynb")
    nbf.write(nbf.v4.new_notebook(cells=[first_cell(stem, False), *B.cells_of(script, True)], metadata=meta), out)
    twin = nbf.v4.new_notebook(cells=[first_cell(stem, True), *B.colab_setup(stem), *B.cells_of(script, True)],
                               metadata={**meta, "colab": {"provenance": [], "toc_visible": True}})
    nbf.write(twin, script.with_name(script.stem + "_colab.ipynb"))
    took = None
    if execute:
        env = dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.environ.get("PYTHONPATH", ""))
        t0 = time.time()
        subprocess.run([sys.executable, "-m", "nbconvert", "--to", "notebook", "--execute", "--inplace", "--ExecutePreprocessor.timeout=3600",
                        f"--ExecutePreprocessor.kernel_name={B.KERNEL}", str(out)], check=True, cwd=script.parent, env=env)
        took = time.time() - t0
        done = nbf.read(out, as_version=4)
        done.metadata["kernelspec"] = meta["kernelspec"]
        B.static_widgets(done)
        nbf.write(done, out)
    print(f"built {out.relative_to(ROOT)} and its Colab twin" + (f" | executed in {took:.0f} s" if took else ""))
    return took


if __name__ == "__main__":
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")]
    for stem in L.TUTORIALS:
        s = ROOT / "tutorials" / f"{stem}.py"
        if not wanted or any(w in s.as_posix() for w in wanted):
            build(s, execute="--no-exec" not in sys.argv)
