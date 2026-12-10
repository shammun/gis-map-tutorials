"""Tests of the comparison kit and the land-cover class tables (no download)."""
import numpy as np
import pytest

from gismaps import compare as C
from gismaps.landcover import classes as K


def test_swipe_path_motion():
    assert C.swipe_path(0.0) == pytest.approx(1.0)          # starts at the right edge
    assert C.swipe_path(0.38) == pytest.approx(0.0)         # reaches the left edge
    assert C.swipe_path(0.76) == pytest.approx(1.0)         # back at the right
    assert C.swipe_path(1.0) == pytest.approx(0.5)          # ends in the middle


def test_timeline_series_under_budget():
    plan = C.timeline(9, 30)
    assert len(plan) / 30 <= 30.5
    assert plan[-1][2] == pytest.approx(0.5)


def test_transitions_and_areas():
    g = C.grid((90.0, 23.0, 90.2, 23.2), cell_m=1000)
    a = np.zeros(g["shape"], int)
    b = a.copy()
    b[:, : g["shape"][1] // 2] = 5
    M = C.transitions(a, b, K.N, g)
    A0, A1 = C.areas(a, K.N, g), C.areas(b, K.N, g)
    assert M.sum() == pytest.approx(A0.sum())
    assert M[0, 5] == pytest.approx(A1[5])
    assert A0.sum() == pytest.approx((0.2 * 111.32 * np.cos(np.radians(23.1))) * (0.2 * 110.574), rel=0.03)


def test_class_tables_cover_every_native_code():
    for src, names in K.NATIVE.items():
        for code in names:
            assert code in K.MAPS[src], (src, code)
    c = K.to_common(np.array([[1, 7], [np.nan, 11]]), "esri")
    assert c.tolist() == [[0, 5], [-1, 2]]


def test_pages_from_synthetic(tmp_path):
    where = C.locate(box=(90.30, 23.65, 90.55, 23.90))
    g = C.grid(where["box"], max_cells=4e4)
    pa = np.full(g["shape"] + (3,), 0.6, "float32")
    pb = pa * 0.5
    st = C.Stage(where, g, theme="nordic_light", scale=0.25, title="t", credits=["x"], boundaries="none", cities=False)
    L = [C.Layer(pa, "2017"), C.Layer(pb, "2024")]
    assert C.slider_poster(st, L[0], L[1], tmp_path / "s.png").exists()
    assert C.side_by_side(st, L, tmp_path / "p.png").exists()
    assert C.small_multiples(st, L * 2, tmp_path / "m.png").exists()
    r = C.slider_film(st, L, tmp_path / "f.mp4", sweep=1.0, hold=0.2, end_hold=0.2, fps=8)
    assert r["video"].exists() and r["frames"] > 5


@pytest.mark.parametrize("n,seconds", [(2, 2.5), (2, 12.0), (5, 2.5), (9, 20.0)])
def test_clip_of_any_length_finishes_the_sweep(n, seconds):
    fps = 15
    plan = C.timeline(n, fps, total=seconds)
    us = [p[2] for p in plan if p[0] != "fade"]
    assert min(us) <= 0.03 and max(us[len(us) // 3:]) >= 0.97        # reaches both edges
    tail = 0
    for u in reversed(us):
        if abs(u - 0.5) > 1e-9:
            break
        tail += 1
    assert tail >= 0.5 * fps                                          # ends in the middle, held >= 0.5 s
    assert len(plan) / fps <= seconds + 0.6
