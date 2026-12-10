"""gismaps.avalanche.bundle: write the reduced inputs of a preset into one file (``data/avalanche/<preset>.npz``).

The file holds what a FAST run reads (60-m heights, regional relief, the hourly weather of the storm days, the two
Sentinel-2 pictures at 40 m, the names and the borders). ``sources.get`` falls back to it when a live read fails.

    python -m gismaps.avalanche make --preset himlung_2026 --outputs poster --source live     # fills the work folder
    python -m gismaps.avalanche bundle --preset himlung_2026 --out data/avalanche
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from . import sources as S

PIECES = ("dem", "region", "admin", "osm", "gfs", "s2")


def write_bundle(preset: str, out_dir: Path) -> Path:
    work = S.work(f"{preset}__fast")
    arrays = {}
    for piece in PIECES:
        f = work / f"{piece}.npz"
        if not f.exists():
            raise FileNotFoundError(f"{f} is missing: run the preset once with --size FAST --source live")
        with np.load(f, allow_pickle=False) as d:
            for k in d.files:
                a = d[k]
                if piece == "gfs" and k in ("precip", "t2m"):
                    a = a.astype(np.float16)                     # 0.01 mm and 0.01 degC are kept
                if piece in ("region", "dem") and k == "z":
                    a = np.round(a).astype(np.int16)             # whole metres
                arrays[f"{piece}_{k}"] = a
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{preset}.npz"
    np.savez_compressed(path, **arrays)
    return path
