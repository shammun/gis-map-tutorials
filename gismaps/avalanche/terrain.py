"""gismaps.avalanche.terrain: what a height grid says about avalanches.

``slope_aspect``   how steep every cell is (degrees) and which way it faces
``hillshade``      soft light from the north-west, for the shaded relief
``steep_band``     the 30-45 degree band where most slab avalanches start
``descent``        the line a ball would follow downhill from a point (steepest descent)
``line_to_point``  a steepest-descent line that starts on a steep slope and passes a chosen point (illustration only)

Why 30-45 degrees. Below about 30 degrees a snow slab rarely slides; above about 45 degrees new snow sloughs off in
small amounts before a thick slab can build. Most slab avalanches therefore release between the two (the textbook
figure is a peak near 38 degrees: McClung and Schaerer, *The Avalanche Handbook*). A slope map shows where release is
possible; it does not show where an avalanche did release.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

BAND = (30.0, 45.0)


def slope_aspect(z, dx: float, dy: float):
    """Slope in degrees (0 = flat) and aspect in degrees (the compass direction the slope faces: 0 = north, 90 = east).

    z       (ny, nx) heights in metres, first row = north
    dx, dy  metres between columns and between rows
    """
    z = np.asarray(z, dtype=np.float32)
    dzdy, dzdx = np.gradient(z, dy, dx)              # rows run north -> south, so d/dy here is "towards the south"
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    aspect = (np.degrees(np.arctan2(-dzdx, dzdy)) + 360.0) % 360.0    # downhill direction as a compass bearing
    return slope.astype(np.float32), aspect.astype(np.float32)


def hillshade(z, dx: float, dy: float, vertical: float = 1.0, azimuth: float = 315.0, altitude: float = 42.0, soft: float = 0.35):
    """Brightness of every cell (0 ... 1) under a light from ``azimuth`` (compass degrees) at ``altitude`` degrees.

    ``soft`` mixes in light from three other directions, so that slopes facing away from the lamp keep their detail.
    """
    z = np.asarray(z, dtype=np.float32) * vertical
    dzdy, dzdx = np.gradient(z, dy, dx)
    norm = np.sqrt(dzdx ** 2 + dzdy ** 2 + 1.0)
    nx, ny, nz = -dzdx / norm, dzdy / norm, 1.0 / norm          # the surface normal: x east, y north, z up

    def lit(az):
        a, h = np.radians(az), np.radians(altitude)
        return np.clip(nx * np.sin(a) * np.cos(h) + ny * np.cos(a) * np.cos(h) + nz * np.sin(h), 0, 1)

    main = lit(azimuth)
    if soft > 0:
        other = (lit(azimuth - 90) + lit(azimuth + 90) + lit(azimuth + 180) * 0.5) / 2.5
        main = (1 - soft) * main + soft * other
    return main.astype(np.float32)


def steep_band(slope, lo: float = BAND[0], hi: float = BAND[1]):
    """True where the slope lies in the band where slab avalanches usually start."""
    return (slope >= lo) & (slope <= hi)


def descent(z, start, dx: float, dy: float, max_steps: int = 4000):
    """The steepest-descent line from ``start`` (row, column): at every step go to the lowest of the eight neighbours.

    Stops in a hollow or at the edge. Returns an (n, 2) array of rows and columns.
    """
    ny, nx = z.shape
    r, c = int(round(start[0])), int(round(start[1]))
    dist = np.array([[np.hypot(dx, dy), dy, np.hypot(dx, dy)], [dx, 1.0, dx], [np.hypot(dx, dy), dy, np.hypot(dx, dy)]])
    path = [(r, c)]
    for _ in range(max_steps):
        if r < 1 or c < 1 or r > ny - 2 or c > nx - 2:
            break
        drop = (z[r, c] - z[r - 1:r + 2, c - 1:c + 2]) / dist
        drop[1, 1] = 0.0
        k = int(np.argmax(drop))
        if drop.flat[k] <= 0:
            break
        r, c = r + k // 3 - 1, c + k % 3 - 1
        path.append((r, c))
    return np.asarray(path, dtype=np.float32)


def line_to_point(z, point, dx: float, dy: float, search_m: float = 4500.0, pass_m: float = 200.0, min_drop: float = 300.0,
                  min_angle: float = 20.0):
    """A steepest-descent line that starts in the 30-45 degree band above ``point`` (row, column) and passes it.

    This is an ILLUSTRATION of how snow released on a steep slope can reach a place below. It is worked out from the
    heights alone, it is not an observation, and it says nothing on where a real avalanche started.

    How: on a slightly smoothed surface every cell points to its lowest neighbour. Starting from the cells within
    ``pass_m`` metres of the point, the cells that drain to them are collected, step by step uphill. Among those that
    are 30-45 degrees steep, at least ``min_drop`` metres above the point and seen from the point at ``min_angle``
    degrees or more above the horizontal (a gentler way down is a valley, not a slide), the highest one is the start.

    Returns ``{"path": (n, 2) rows and columns, "drop": metres of fall, "length": metres along the ground,
    "miss": metres between the line's end and the point, "start_slope": degrees}`` or ``None`` if no line passes.
    """
    pr, pc = float(point[0]), float(point[1])
    half_r, half_c = int(search_m / dy), int(search_m / dx)
    r0, c0 = max(int(pr) - half_r, 0), max(int(pc) - half_c, 0)
    zs = ndi.gaussian_filter(np.asarray(z, dtype=np.float32), 60.0 / dx)[r0:int(pr) + half_r + 1, c0:int(pc) + half_c + 1]
    ny, nx = zs.shape
    qr, qc = pr - r0, pc - c0
    slope, _ = slope_aspect(zs, dx, dy)
    # every cell's lowest neighbour (its "receiver")
    pad = np.pad(zs, 1, mode="edge")
    best = np.zeros(zs.shape, dtype=np.float32)
    recv = np.arange(ny * nx, dtype=np.int64).reshape(ny, nx)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            drop = (zs - pad[1 + dr:1 + dr + ny, 1 + dc:1 + dc + nx]) / np.hypot(dr * dy, dc * dx)
            rr = np.clip(np.arange(ny)[:, None] + dr, 0, ny - 1)
            cc = np.clip(np.arange(nx)[None, :] + dc, 0, nx - 1)
            better = drop > best
            best = np.where(better, drop, best)
            recv = np.where(better, rr * nx + cc, recv)
    R, C = np.mgrid[0:ny, 0:nx]
    far = np.hypot((R - qr) * dy, (C - qc) * dx)
    drains = far <= pass_m
    for _ in range(4000):                                        # grow uphill: a cell joins when its receiver is in
        grown = drains | drains.reshape(-1)[recv]
        if grown.sum() == drains.sum():
            break
        drains = grown
    z0 = float(zs[int(round(qr)), int(round(qc))])
    angle = np.degrees(np.arctan2(zs - z0, np.maximum(far, 1.0)))
    ok = drains & steep_band(slope) & (zs > z0 + min_drop) & (angle >= min_angle)
    if not ok.any():
        return None
    k = int(np.argmax(np.where(ok, zs, -np.inf)))
    p = descent(zs, (k // nx, k % nx), dx, dy, max_steps=4000)
    d = np.hypot((p[:, 0] - qr) * dy, (p[:, 1] - qc) * dx)
    i = int(np.argmin(d))
    p = p[: i + 1]
    drop = float(zs[int(p[0, 0]), int(p[0, 1])] - zs[int(p[-1, 0]), int(p[-1, 1])])
    seg = np.hypot(np.diff(p[:, 0]) * dy, np.diff(p[:, 1]) * dx)
    sm = np.stack([ndi.gaussian_filter1d(p[:, 0], 2.0, mode="nearest") + r0, ndi.gaussian_filter1d(p[:, 1], 2.0, mode="nearest") + c0], axis=1)
    return {"path": sm, "drop": drop, "length": float(seg.sum()), "miss": float(d[i]),
            "start_slope": float(slope[int(p[0, 0]), int(p[0, 1])])}


def snowfall(precip_mm, t2m_c, zs_model, z_ground, lapse: float = 6.5, snow_below_c: float = 1.0):
    """Split precipitation into snow and rain at the height of the real ground.

    The weather model's ground is smooth and sits at ``zs_model`` metres; the real ground is at ``z_ground``. The air
    temperature at the real ground is estimated with a fixed lapse rate (``lapse`` degrees per kilometre):
    ``T = t2m + lapse * (zs_model - z_ground) / 1000``. Precipitation counts as snow where that temperature is at or
    below ``snow_below_c``. It is an estimate: one model cell is about 27 km wide.

    Returns (snow in mm of water, the estimated temperature in degC).
    """
    t = np.asarray(t2m_c, dtype=np.float32) + lapse * (np.asarray(zs_model, dtype=np.float32) - np.asarray(z_ground, dtype=np.float32)) / 1000.0
    return np.where(t <= snow_below_c, precip_mm, 0.0).astype(np.float32), t.astype(np.float32)
