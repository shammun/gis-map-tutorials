"""Small tests of gismaps.look: themes, charts, icons, the draw-on helper, the frame, the studio's checks and code.

    python -m pytest -q tests/test_look.py

The tests that need the reduced data files (``data/tracks``, ``data/themes``) are skipped where those are not on disk.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from gismaps import studio
from gismaps.look import charts, icons, mapkit, themes, track_draw, variants


# ------------------------------------------------------------------------------------------------------------- themes
def test_at_least_ten_themes_light_and_dark():
    names = themes.names()
    assert len(names) >= 10 and len(set(names)) == len(names)
    moods = {themes.get(n).mood for n in names}
    assert moods == {"light", "dark"}


@pytest.mark.parametrize("name", themes.names())
def test_theme_contrast_and_colour_maps(name):
    c = themes.check(name)
    assert c["ok"], c                                        # type, accent, track and data colours read on the ground
    assert c["monotonic"]                                    # one direction in lightness: no rainbow
    th = themes.get(name)
    lum = [themes.luminance(q) for q in th.stops("div")]
    assert (lum[2] > max(lum[0], lum[4])) or (lum[2] < min(lum[0], lum[4]))      # a diverging map has a neutral middle
    assert len(th.cat) >= 6


@pytest.mark.parametrize("name", themes.names())
def test_temperature_ramp_cold_blue_warm_orange(name):
    """Every look draws temperature cold = blue, warm = orange/yellow (never a warm hue for cold air or water)."""
    import colorsys

    th = themes.get(name)
    stops = th.stops("temp")
    hue = lambda c: colorsys.rgb_to_hsv(*themes.rgb(c)[:3])[0] * 360      # noqa: E731
    assert all(200 <= hue(c) <= 240 for c in stops[:3])                    # the cold half: blue
    assert all(20 <= hue(c) <= 50 for c in stops[-3:])                     # the warm half: orange to yellow
    if th.mood == "dark":                                                  # the coldest blue still stands out on the ground
        assert themes.contrast(stops[0], th.bg) >= 2.5, themes.contrast(stops[0], th.bg)
    assert th.cmap("temp")(0.0)[2] > th.cmap("temp")(0.0)[0]                  # the colour map starts blue, not red


@pytest.mark.parametrize("kind", themes.BACKGROUNDS)
def test_background_kinds(kind):
    img = themes.background(themes.get("paper_atlas", background=kind), 96, 54)
    assert img.shape == (54, 96, 3) and img.dtype == np.float32
    assert 0 <= img.min() and img.max() <= 1
    again = themes.background(themes.get("paper_atlas", background=kind), 96, 54)
    assert np.array_equal(img, again)                        # the same grain every time: frames of a film match


def test_get_replaces_parts_and_refuses_unknown():
    th = themes.get("ocean_deep", background="grid", palette="sea", accent="#ffffff")
    assert (th.bg_kind, th.palette, th.accent) == ("grid", "sea", "#ffffff")
    assert themes.get(None).name == themes.DEFAULT == "classic_dark"
    for bad in (dict(name="nope"), dict(name="ocean_deep", background="nope"), dict(name="ocean_deep", palette="jet")):
        with pytest.raises(ValueError):
            themes.get(**bad)


def test_contrast_numbers():
    assert themes.contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert themes.contrast("#777777", "#777777") == pytest.approx(1.0)
    assert themes.mix("#000000", "#ffffff", 0.5) in ("#808080", "#7f7f7f")


def test_fonts_are_found_or_fall_back():
    fp = themes.get("paper_atlas").font("title")
    assert fp.get_file() or fp.get_family()
    assert themes.font("No Such Font", "mono").get_family() == ["DejaVu Sans Mono"]


def test_describe_is_plain():
    import json

    d = themes.describe("risograph")
    assert json.dumps(d) and d["name"] == "risograph" and len(d["seq"]) >= 5


# ------------------------------------------------------------------------------------------------------------- charts
@pytest.mark.parametrize("kind", charts.names())
@pytest.mark.parametrize("t", [0.0, 0.4, 1.0])
def test_every_chart_draws_at_every_time(kind, t):
    fig, ax = plt.subplots(figsize=(3, 2.5), dpi=50)
    charts.demo(ax, kind, "paper_atlas", t)
    fig.canvas.draw()
    assert len(ax.get_children()) > 5
    plt.close(fig)


def test_chart_kinds_named_in_the_brief():
    want = {"ridgeline", "year_clock", "horizon", "stream", "bump", "waffle", "beeswarm", "sparklines", "rose", "slope", "calendar",
            "dumbbell", "gauge", "area_stack"}
    assert want <= set(charts.names()) and set(charts.SAYS) == set(charts.names())


def test_chart_grows_with_t():
    def lines(t):
        fig, ax = plt.subplots()
        charts.timeline(ax, np.arange(10), np.arange(10.0), "nordic_light", t=t)
        n = max(len(ln.get_xdata()) for ln in ax.lines)
        plt.close(fig)
        return n

    assert lines(0.3) < lines(0.7) <= lines(1.0)


def test_rose_counts_directions():
    fig, ax = plt.subplots()
    charts.rose(ax, [0, 0, 0, 90], bins=4, theme="blueprint")
    radii = sorted(round(p.r, 3) for p in ax.patches)
    assert len(radii) == 2 and radii[1] == pytest.approx(3 * radii[0], rel=0.01)       # north three times east
    plt.close(fig)


def test_unknown_chart_is_refused():
    fig, ax = plt.subplots()
    with pytest.raises(ValueError):
        charts.demo(ax, "pie3d")
    plt.close(fig)


# -------------------------------------------------------------------------------------------------------------- icons
def test_icons_named_in_the_brief():
    want = {"whale", "dolphin", "turtle", "bird", "stork", "butterfly", "elephant", "caribou", "shark", "fish", "cyclone_nh", "cyclone_sh",
            "raindrop", "snowflake", "sun", "wind", "wave", "ship", "plane", "building", "river", "mountain", "thermometer", "person", "coin",
            "factory", "tree", "earthquake"}
    assert want <= set(icons.names())


@pytest.mark.parametrize("name", icons.names())
def test_icon_path_fits_its_box(name):
    p = icons.path(name)
    v = p.vertices
    assert len(v) > 8 and np.isfinite(v).all()
    assert v.min() >= -0.52 and v.max() <= 0.52
    assert (v[:, 0].max() - v[:, 0].min()) > 0.4 or (v[:, 1].max() - v[:, 1].min()) > 0.4


def test_cyclone_symbol_turns_the_right_way():
    """Arms trail behind the turning: going OUT along an arm goes clockwise for the anticlockwise (northern) symbol."""
    assert icons.cyclone_for(21.5) == "cyclone_nh" and icons.cyclone_for(-18) == "cyclone_sh"
    assert icons.name_of("cyclone") == "cyclone_nh"

    def swirl(name):
        v = icons.path(name).vertices
        r = np.hypot(v[:, 0], v[:, 1])
        mid = v[(r > 0.27) & (r < 0.33) & (v[:, 1] > 0.05)]  # the middle of the arm that starts at the top of the disc
        return mid[:, 0].mean()                              # northern: it runs to the right (clockwise from the top)

    assert swirl("cyclone_nh") > 0.1 and swirl("cyclone_sh") < -0.1
    n, s = icons.path("cyclone_nh").vertices, icons.path("cyclone_sh").vertices
    assert abs(n[:, 0].max() + s[:, 0].min()) < 0.01 and abs(n[:, 1].max() - s[:, 1].max()) < 0.01     # one is the mirror of the other


def test_icon_draw_keeps_side_views_upright():
    fig, ax = plt.subplots()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    a = icons.draw(ax, "whale", 5, 5, 2, heading=170)       # travelling left: mirrored, not turned over
    m = a.get_transform().get_matrix()
    assert m[0, 0] < 0 and m[1, 1] > 0
    b = icons.draw(ax, "bird", 5, 5, 2, heading=170)        # a top view is simply turned
    assert b.get_transform().get_matrix()[0, 0] < 0
    with pytest.raises(ValueError):
        icons.draw(ax, "unicorn", 1, 1, 1)
    plt.close(fig)


# --------------------------------------------------------------------------------------------------------- track_draw
def test_partial_cuts_by_length():
    x, y = np.array([0.0, 1.0, 1.0]), np.array([0.0, 0.0, 3.0])       # 1 along, then 3 up: length 4
    xs, ys, head, heading = track_draw.partial(x, y, 0.5)
    assert head == pytest.approx((1.0, 1.0))
    assert 40 <= heading <= 95                               # upwards (the direction is taken over a few points)
    assert track_draw.partial(x, y, 0.0)[2] == pytest.approx((0.0, 0.0))
    assert track_draw.partial(x, y, 1.0)[2] == pytest.approx((1.0, 3.0))
    assert len(track_draw.partial(x, y, 0.125)[0]) == 2


def test_stagger_and_window():
    f = track_draw.stagger(4, 0.5, overlap=0.0)
    assert np.allclose(f, [1, 1, 0, 0])
    assert np.all(np.diff(track_draw.stagger(6, 0.5, overlap=0.7)) <= 0)             # earlier tracks are further along
    assert np.allclose(track_draw.stagger(5, 1.0), 1) and np.allclose(track_draw.stagger(5, 0.0), 0)
    assert track_draw.window(0.4, 0.2, 0.6) == pytest.approx(0.5)


def test_draw_track_has_a_head_only_while_it_grows():
    fig, ax = plt.subplots()
    x, y = np.linspace(0, 1, 20), np.linspace(0, 1, 20)
    assert track_draw.draw_track(ax, x, y, 0.0, "ocean_deep")["artists"] == []
    growing = track_draw.draw_track(ax, x, y, 0.5, "ocean_deep")
    done = track_draw.draw_track(ax, x, y, 1.0, "ocean_deep")
    assert len(growing["artists"]) > len(done["artists"]) and growing["head"] == pytest.approx((0.5, 0.5))
    heads = track_draw.draw_many(ax, [(x, y), (x, y), (x, y)], [1.0, 0.4, 0.0], "paper_atlas", icon="whale", icon_size=0.1)
    assert [h[0] for h in heads] == [1]
    plt.close(fig)


# -------------------------------------------------------------------------------------------------------------- frame
def test_frame_sizes_and_author_line():
    fr = mapkit.Frame("nordic_light", scale=0.25)
    fr.title("A title", "A subtitle")
    fr.credits(["Data: somewhere"], author="A. Name")
    assert fr.image().shape == (270, 480, 3)
    texts = [t.get_text() for t in fr.ax.texts]
    assert "Map created by A. Name" in texts and "Data: somewhere" in texts
    fr.close()
    fr = mapkit.Frame("nordic_light", "portrait", scale=0.25)
    fr.credits(["Data: somewhere"], author=None)
    assert fr.image().shape == (480, 270, 3)
    assert not any("Map created by" in t.get_text() for t in fr.ax.texts)
    fr.close()
    assert mapkit.author_line() == "Map created by Shammunul Islam" and mapkit.author_line("") == ""


def test_map_projection_round_trip():
    fr = mapkit.Frame("blueprint", scale=0.25)
    for box, proj in (((77, 101, 3, 28), "eq"), ((150, 230, -40, 0), "eq"), ((-180, 180, 30, 90), "polar")):
        mv = mapkit.MapView(fr, box, proj)
        lon, lat = (170.0, -20.0) if box[0] == 150 else ((90.0, 15.0) if proj == "eq" else (40.0, 70.0))
        x, y = mv.xy(lon, lat)
        lo, la = mv.lonlat(x, y)
        assert la == pytest.approx(lat, abs=1e-6) and ((lo - lon + 180) % 360 - 180) == pytest.approx(0, abs=1e-6)
        assert mv.x <= x <= mv.x + mv.w and mv.y <= y <= mv.y + mv.h
    fr.close()


# ------------------------------------------------------------------------------------------------------------- studio
def test_options_list_only_what_fits():
    assert set(studio.explorers()) >= {"animals", "cyclones", "storm", "population", "economy", "vortex", "quakes"}
    o = studio.options("population")
    assert "bump" in o["charts"] and "rose" not in o["charts"] and o["themes"] == themes.names()
    assert studio.options("forecast")["native"] and studio.options("forecast")["themes"] == []


def test_validate_refuses_what_does_not_fit():
    v = studio.validate("economy", dataset="internet", area="south_asia", theme="mono_newspaper")
    assert v["params"] == {"indicator": "internet", "region": "south_asia"} and v["chart"] == "dumbbell"
    for bad in (dict(explorer="population", chart="rose"), dict(explorer="cyclones", area="the_moon"), dict(explorer="cyclones", theme="neon"),
                dict(explorer="quakes", dataset="x"), dict(explorer="animals", icon="coin"), dict(explorer="forecast", theme="blueprint"),
                dict(explorer="cyclones", outputs=("hologram",)), dict(explorer="nothing")):
        with pytest.raises(ValueError):
            studio.validate(**bad)


def test_code_changes_one_line_per_choice():
    a = studio.code(explorer="cyclones", theme="paper_atlas")
    b = studio.code(explorer="cyclones", theme="blueprint")
    diff = [(x, y) for x, y in zip(a["python"].splitlines(), b["python"].splitlines()) if x != y]
    assert diff == [('    theme="paper_atlas",', '    theme="blueprint",')]
    assert "--theme blueprint" in b["cli"] and b["cli"].startswith("python -m gismaps.studio make --explorer cyclones")
    c = studio.code(explorer="storm", dataset="Mocha", years=2023, author="", fast=False, outputs="poster,video")
    assert 'name="Mocha",' in c["python"] and "year=2023," in c["python"] and "--no-author" in c["cli"] and "--full" in c["cli"]
    compile(c["python"], "<code>", "exec")                  # the printed code is valid Python


def test_every_design_is_a_valid_set_of_choices():
    assert len(variants.names()) >= 12
    used = set()
    for name in variants.names():
        v = studio.validate(**variants.choices(name))
        used.add(v["theme"])
        assert variants.VARIANTS[name]["why"] and variants.VARIANTS[name]["title"]
    assert len(used) >= 10                                  # the designs really differ in look


# ---------------------------------------------------------------------------------- scenes (need the reduced data files)
def _have(group, name):
    from gismaps import data

    return data.find(group, name) is not None


@pytest.mark.skipif(not _have("tracks", "ibtracs_since1980.npz"), reason="data/tracks/ibtracs_since1980.npz is not on disk")
def test_storm_scene_draws_its_track_on():
    sc = studio.scene("storm", dataset="Amphan", years=2020, theme="blueprint")
    assert sc.icon == "cyclone_nh" and "Amphan" in sc.title
    early, late = sc.frame(0.2, 0.25), sc.frame(0.9, 0.25)
    a, b = early.image(), late.image()
    early.close()
    late.close()
    assert a.shape == (270, 480, 3) and (a != b).mean() > 0.002          # the picture changes as the track grows
    assert studio.scene("storm", dataset="Freddy", years=2023).icon == "cyclone_sh"   # Southern Hemisphere: the other symbol
    with pytest.raises(ValueError):
        studio.scene("storm", dataset="Nosuchstorm")


@pytest.mark.skipif(not _have("themes", "quakes_m55_1960.npz"), reason="data/themes/quakes_m55_1960.npz is not on disk")
def test_make_writes_poster_and_record(tmp_path):
    import json

    made = studio.studio(explorer="quakes", area="pacific_rim", min_mag=7.5, theme="night_satellite", chart="waffle", out_dir=tmp_path,
                         author="A. Name")
    assert made["poster"].stat().st_size > 20000 and made["video"] is None
    rec = json.loads(made["json"].read_text(encoding="utf-8"))
    assert rec["theme"] == "night_satellite" and rec["chart"] == "waffle" and "A. Name" in rec["python"]
    assert any("U.S. Geological Survey" in c for c in rec["credits"])


# -------------------------------------------------------------------------------------------------------------- hooks
def test_hooks_translate_other_explorers_choices():
    from gismaps.look import hooks

    assert hooks.translate("themes", "population", country="Bangladesh", view="relief") == dict(explorer="population", country="BGD")
    assert hooks.translate("themes", "vortex", winter="2020-21") == dict(explorer="vortex", winter=2020)
    assert hooks.translate("themes", "quakes", region="world", min_magnitude=7.0)["min_mag"] == 7.0
    assert hooks.translate("tracks", "cyclones", region="bay_of_bengal", years=(1990, 2020)) == dict(explorer="cyclones", area="bay_of_bengal", years="1990-2020")
    for bad in (("themes", "population", dict(country="Atlantis")), ("themes", "seaice", dict(hemisphere="south")), ("tracks", "drifters", {})):
        with pytest.raises(ValueError):
            hooks.translate(bad[0], bad[1], **bad[2])
    for kind, own in (("population", dict(country="Nigeria")), ("economy", dict(indicator="gdp_per_person", region="africa")),
                      ("animals", dict(study="ospreys")), ("seaice", dict(month=3))):
        studio.validate(**hooks.translate("themes", kind, **own))            # every translation is a valid set of studio choices


def test_every_design_has_three_more_looks_of_the_same_map():
    for name in variants.names():
        all_looks = variants.looks(name)
        assert all_looks[0]["default"] and len(all_looks) >= 4
        assert len({q["key"] for q in all_looks}) == len(all_looks)              # no theme twice for one map
        base = {k: v for k, v in variants.choices(name).items() if k not in ("theme", "background", "palette", "chart", "icon")}
        for q in all_looks[1:]:
            v = studio.validate(**base, **variants.look(name, q["key"]))         # same map, a look that fits its data
            assert v["theme"] == q["key"] and v["params"] == studio.validate(**variants.choices(name))["params"]
    assert any(themes.get(q["theme"]).mood == "light" for q in variants.looks("whales_ocean_deep")[1:])
    with pytest.raises(ValueError):
        variants.look("whales_ocean_deep", "neon")
