"""gismaps.avalanche.render3d: a small 3-D terrain renderer written with numpy alone.

No graphics card, no window, no extra package: it runs the same on a laptop, on a server and on Google Colab.

How it works (a "point splat" renderer):

1. The height grid is a set of points in space: x east, y north (metres from the centre of the box), z up.
2. A camera turns every point into a place on the picture and a distance from the eye (``Camera.project``).
3. The points are painted from the farthest to the nearest, each as a small block of pixels, so the nearest point wins
   at every pixel. What is kept per pixel is *where on the height grid* it looks (row and column, with fractions).
4. Any picture laid on the grid (shaded relief, slope classes, snowfall, a satellite image) is then read at those
   places: ``View.drape(texture)``. The same view can be draped again and again, which makes films with a still
   camera cheap.

``Terrain``  the height grid and its metres
``Camera``   where the eye is and where it looks
``View``     the result of ``render``: per pixel the grid position and the distance; ``drape`` paints a texture on it
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage as ndi

R_EARTH = 6_371_008.8                                         # mean radius of the Earth, metres


class Terrain:
    """A height grid with its place on the Earth.

    Parameters
    ----------
    z : (ny, nx) array
        Heights in metres, first row = north.
    lat, lon : 1-D arrays
        Latitude of every row (north to south) and longitude of every column (west to east), in degrees.
    vertical : float
        Vertical exaggeration: 1 = true scale. It is printed on every picture ("vertical ×N").
    """

    def __init__(self, z, lat, lon, vertical: float = 1.0):
        self.z = np.asarray(z, dtype=np.float32)
        self.lat = np.asarray(lat, dtype=np.float64)
        self.lon = np.asarray(lon, dtype=np.float64)
        self.vertical = float(vertical)
        self.lat0 = float(self.lat.mean())
        self.lon0 = float(self.lon.mean())
        self.kx = R_EARTH * np.cos(np.radians(self.lat0)) * np.pi / 180.0     # metres per degree of longitude
        self.ky = R_EARTH * np.pi / 180.0                                      # metres per degree of latitude
        self.x = (self.lon - self.lon0) * self.kx                              # metres east of the centre, per column
        self.y = (self.lat - self.lat0) * self.ky                              # metres north of the centre, per row
        self.dx = float(abs(self.x[1] - self.x[0]))
        self.dy = float(abs(self.y[1] - self.y[0]))

    @property
    def shape(self):
        return self.z.shape

    def rowcol(self, lat, lon):
        """Grid position (row, column; fractions allowed) of a latitude and longitude."""
        r = (self.lat[0] - np.asarray(lat, dtype=np.float64)) / (self.lat[0] - self.lat[-1]) * (self.lat.size - 1)
        c = (np.asarray(lon, dtype=np.float64) - self.lon[0]) / (self.lon[-1] - self.lon[0]) * (self.lon.size - 1)
        return r, c

    def height(self, lat, lon):
        """Height in metres (true, not exaggerated) at a latitude and longitude, read between the grid points."""
        r, c = self.rowcol(lat, lon)
        return ndi.map_coordinates(self.z, [np.atleast_1d(r), np.atleast_1d(c)], order=1, mode="nearest")

    def xyz(self, lat, lon, lift: float = 0.0):
        """Place in space (metres) of a point standing on the terrain, ``lift`` metres above it."""
        lat, lon = np.atleast_1d(lat).astype(np.float64), np.atleast_1d(lon).astype(np.float64)
        h = self.height(lat, lon) + lift
        return np.stack([(lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky, h * self.vertical], axis=-1)


@dataclass
class Camera:
    """The eye. It looks at ``target`` (x, y, z in metres) from ``distance`` metres away.

    azimuth    compass direction the camera looks TOWARDS, degrees (0 = north, 90 = east)
    tilt       degrees below the horizon (90 = straight down, 20 = a low, oblique view)
    fov        vertical field of view in degrees
    """

    target: tuple = (0.0, 0.0, 0.0)
    distance: float = 30_000.0
    azimuth: float = 0.0
    tilt: float = 35.0
    fov: float = 30.0
    shift: tuple = (0.0, 0.0)                                  # move the picture: fractions of its width and height

    def basis(self):
        az, ti = np.radians(self.azimuth), np.radians(self.tilt)
        fwd = np.array([np.sin(az) * np.cos(ti), np.cos(az) * np.cos(ti), -np.sin(ti)])     # the viewing direction
        right = np.array([np.cos(az), -np.sin(az), 0.0])
        up = np.cross(right, fwd)
        eye = np.asarray(self.target, dtype=np.float64) - fwd * self.distance
        return eye, right, up, fwd

    def project(self, pts, size):
        """Points (n, 3) in metres -> picture x, picture y (pixels, y down) and distance along the view (metres)."""
        w, h = size
        eye, right, up, fwd = self.basis()
        d = np.asarray(pts, dtype=np.float32) - eye.astype(np.float32)
        depth = d @ fwd.astype(np.float32)
        f = 0.5 * h / np.tan(np.radians(self.fov) / 2.0)        # focal length in pixels
        safe = np.where(depth > 1.0, depth, 1.0)
        px = w * (0.5 + self.shift[0]) + f * (d @ right.astype(np.float32)) / safe
        py = h * (0.5 + self.shift[1]) - f * (d @ up.astype(np.float32)) / safe
        return px, py, depth


def mix_camera(a: Camera, b: Camera, t: float) -> Camera:
    """The camera a fraction ``t`` of the way from ``a`` to ``b`` (the distance changes by ratio, so a zoom feels even)."""
    t = float(np.clip(t, 0.0, 1.0))
    daz = (b.azimuth - a.azimuth + 180.0) % 360.0 - 180.0
    return Camera(target=tuple(np.asarray(a.target) * (1 - t) + np.asarray(b.target) * t),
                  distance=float(np.exp(np.log(a.distance) * (1 - t) + np.log(b.distance) * t)),
                  azimuth=a.azimuth + daz * t, tilt=a.tilt + (b.tilt - a.tilt) * t, fov=a.fov + (b.fov - a.fov) * t,
                  shift=(a.shift[0] + (b.shift[0] - a.shift[0]) * t, a.shift[1] + (b.shift[1] - a.shift[1]) * t))


def ease(t: float) -> float:
    """Smooth start and smooth stop for a number going from 0 to 1."""
    t = float(np.clip(t, 0.0, 1.0))
    return t * t * t * (t * (t * 6 - 15) + 10)


class View:
    """What ``render`` returns: for every pixel of the picture the grid position it shows and its distance.

    row, col : (h, w) arrays of grid positions with fractions (NaN where the picture shows no terrain)
    depth    : (h, w) distance from the eye in metres (inf where there is no terrain)
    """

    def __init__(self, terrain, camera, size, row, col, depth, ss):
        self.terrain, self.camera, self.size, self.ss = terrain, camera, size, ss
        self.row, self.col, self.depth = row, col, depth
        self.hit = np.isfinite(depth)

    def drape(self, texture, background=(255, 255, 255), haze: float = 0.0, haze_colour=None, wall=(196, 203, 210)) -> np.ndarray:
        """Paint a texture on the terrain and return the picture (h, w, 3), 8-bit.

        texture     (ty, tx, 3) array covering the same box as the height grid; any size (a finer satellite image
                    works as well as a picture with one value per height)
        background  colour where there is no terrain, or an (h, w, 3) picture
        haze        0 ... 1: how much far terrain fades into ``haze_colour`` (air between the eye and the mountain)
        wall        colour of the cut faces of the block (they get a little darker towards the base)
        """
        w, h = self.size
        ss = self.ss
        tex = np.asarray(texture)
        g = self._grid(tex.shape[:2])
        flat = tex.reshape(-1, tex.shape[-1])[:, :3]
        out = np.zeros((self.hit.sum(), 3), dtype=np.float32)
        for idx, wgt in g:
            out += flat[idx] * wgt[:, None]
        side = self.row[self.hit] < 0                            # pixels that show a cut face of the block
        if side.any():
            out[side] = np.asarray(wall, dtype=np.float32) * (1.0 - 0.22 * self.col[self.hit][side])[:, None]
        full = np.zeros((h * ss, w * ss, 3), dtype=np.float32)
        full[self.hit] = out
        out = full
        if haze > 0:
            d = self.depth[self.hit]
            lo, hi = np.percentile(d, 2), np.percentile(d, 99.5)
            f = np.zeros(self.depth.shape, dtype=np.float32)
            f[self.hit] = np.clip((d - lo) / max(hi - lo, 1.0), 0, 1) ** 1.5 * haze
            hc = np.asarray(haze_colour if haze_colour is not None else (235, 240, 244), dtype=np.float32)
            out = out * (1 - f[..., None]) + hc * f[..., None]
        hit = self.hit.astype(np.float32)[..., None]
        if ss > 1:                                               # average ss x ss blocks: smooth edges
            out = (out * hit).reshape(h, ss, w, ss, 3).mean(axis=(1, 3))
            cover = hit.reshape(h, ss, w, ss, 1).mean(axis=(1, 3))
        else:
            out, cover = out * hit, hit
        bg = np.asarray(background, dtype=np.float32)
        if bg.ndim == 1:
            bg = np.broadcast_to(bg, (h, w, 3))
        return np.clip(out + bg[..., :3] * (1 - cover), 0, 255).astype(np.uint8)

    def _grid(self, shape):
        """For a texture of ``shape``: the four texture cells around every terrain pixel and their weights (kept)."""
        if getattr(self, "_g", None) is None or self._g[0] != shape:
            ny, nx = self.terrain.shape
            ty, tx = shape
            rr = np.maximum(self.row[self.hit], 0.0) * ((ty - 1) / (ny - 1))
            cc = self.col[self.hit] * ((tx - 1) / (nx - 1))
            i0 = np.clip(rr.astype(np.int32), 0, ty - 2)
            j0 = np.clip(cc.astype(np.int32), 0, tx - 2)
            wr, wc = (rr - i0).astype(np.float32), (cc - j0).astype(np.float32)
            self._g = (shape, [(i0 * tx + j0, (1 - wr) * (1 - wc)), (i0 * tx + j0 + 1, (1 - wr) * wc),
                               ((i0 + 1) * tx + j0, wr * (1 - wc)), ((i0 + 1) * tx + j0 + 1, wr * wc)])
        return self._g[1]

    def cover(self) -> np.ndarray:
        """(h, w) share of each pixel that shows terrain (0 = none, 1 = all)."""
        w, h = self.size
        return self.hit.astype(np.float32).reshape(h, self.ss, w, self.ss).mean(axis=(1, 3))

    def place(self, lat, lon, lift: float = 0.0):
        """Where points on the terrain fall on the picture: x, y (pixels) and whether each is in sight
        (inside the picture and not hidden behind a nearer mountain)."""
        w, h = self.size
        pts = self.terrain.xyz(lat, lon, lift)
        px, py, depth = self.camera.project(pts, (w, h))
        ix = np.clip(np.round(px * self.ss).astype(int), 0, w * self.ss - 1)
        iy = np.clip(np.round(py * self.ss).astype(int), 0, h * self.ss - 1)
        inside = (px >= 0) & (px < w) & (py >= 0) & (py < h) & (depth > 1.0)
        seen = inside & (depth <= self.depth[iy, ix] * 1.02 + 60.0)
        return px, py, seen


def render(terrain: Terrain, camera: Camera, size=(1920, 1080), ss: int = 2, tile: int = 32, spacing: float = 2.0, walls: bool = True) -> View:
    """Look at the terrain through the camera.

    size   (width, height) of the picture in pixels
    ss     the picture is worked out ``ss`` times larger in both directions and averaged down (smooth edges);
           1 = fastest, 2 = film quality
    tile   the grid is handled in squares of ``tile`` cells; each square gets as many points as its place on the
           picture needs (many when near the eye, few when far)
    spacing  pixels (of the enlarged picture) between neighbouring points: smaller = finer and slower
    walls  draw the four cut faces of the block (a slab of ground, as in a block diagram)
    """
    w, h = int(size[0]), int(size[1])
    W, H = w * ss, h * ss
    ny, nx = terrain.shape
    z = terrain.z * np.float32(terrain.vertical)
    eye, right, up, fwd = (v.astype(np.float32) for v in camera.basis())
    foc = np.float32(0.5 * H / np.tan(np.radians(camera.fov) / 2.0))
    cx, cy = np.float32(W * (0.5 + camera.shift[0])), np.float32(H * (0.5 + camera.shift[1]))

    def project(xs, ys, zz):
        """Columns xs (n,), rows ys (m,), heights zz (m, n) -> picture x, picture y, distance, each (m, n)."""
        dx_, dy_, dz_ = (xs - eye[0])[None, :], (ys - eye[1])[:, None], zz - eye[2]
        depth = dx_ * fwd[0] + dy_ * fwd[1] + dz_ * fwd[2]
        safe = np.maximum(depth, 1.0)
        return (cx + foc * (dx_ * right[0] + dy_ * right[1] + dz_ * right[2]) / safe,
                cy - foc * (dx_ * up[0] + dy_ * up[1] + dz_ * up[2]) / safe, depth)

    xs0, ys0 = terrain.x.astype(np.float32), terrain.y.astype(np.float32)
    px, py, dp = project(xs0, ys0, z)
    vis = (px > -16) & (px < W + 16) & (py > -16) & (py < H + 16) & (dp > 1.0)
    row = np.full((H, W), np.nan, dtype=np.float32)
    col = np.full((H, W), np.nan, dtype=np.float32)
    dep = np.full((H, W), np.inf, dtype=np.float32)
    if not vis.any():
        return View(terrain, camera, (w, h), row, col, dep, ss)
    P, D, RF, CF = [], [], [], []
    bw = int(np.ceil(spacing)) + 1                               # each point paints a small block of pixels,
    bh = bw + 1                                                  # one taller than wide: no gaps on cliffs
    for r0 in range(0, ny - 1, tile):
        r1 = min(r0 + tile, ny - 1)
        for c0 in range(0, nx - 1, tile):
            c1 = min(c0 + tile, nx - 1)
            sub = (slice(r0, r1 + 1), slice(c0, c1 + 1))
            if not vis[sub].any():
                continue
            sx_, sy_ = px[sub], py[sub]
            gap = max(float(np.hypot(np.diff(sx_, axis=1), np.diff(sy_, axis=1)).max()),
                      float(np.hypot(np.diff(sx_, axis=0), np.diff(sy_, axis=0)).max()))
            if dp[sub].min() <= 1.0:
                gap = 12.0
            f = int(np.clip(np.ceil(gap / spacing), 1, 14))          # points per grid step here, so that no pixel is skipped
            fr = (r0 + np.arange((r1 - r0) * f + 1, dtype=np.float32) / f)
            fc = (c0 + np.arange((c1 - c0) * f + 1, dtype=np.float32) / f)
            if f == 1:
                zz, xx, yy = z[sub], xs0[c0:c1 + 1], ys0[r0:r1 + 1]
            else:
                i0 = np.minimum(fr.astype(np.int32), r1 - 1)
                j0 = np.minimum(fc.astype(np.int32), c1 - 1)
                wr, wc = (fr - i0)[:, None], (fc - j0)[None, :]
                zc = z[r0:r1 + 1][:, j0] * (1 - wc) + z[r0:r1 + 1][:, j0 + 1] * wc
                zz = zc[i0 - r0] * (1 - wr) + zc[i0 - r0 + 1] * wr
                xx = xs0[j0] * (1 - wc[0]) + xs0[j0 + 1] * wc[0]
                yy = ys0[i0] * (1 - wr[:, 0]) + ys0[i0 + 1] * wr[:, 0]
            qx, qy, qd = project(xx, yy, zz)
            ok = (qx >= 0) & (qx < W - bw) & (qy >= 0) & (qy < H) & (qd > 1.0)
            if not ok.any():
                continue
            P.append((qy[ok].astype(np.int32) * W + qx[ok].astype(np.int32)))
            D.append(qd[ok])
            RF.append(np.broadcast_to(fr[:, None], ok.shape)[ok])
            CF.append(np.broadcast_to(fc[None, :], ok.shape)[ok])
    if not P:
        return View(terrain, camera, (w, h), row, col, dep, ss)
    if walls:                                                    # the cut faces of the block, from the surface down to a flat base
        span = max(float(xs0[-1] - xs0[0]), float(ys0[0] - ys0[-1]))
        base = float(z.min()) - 0.035 * span
        for rr_, cc_ in ((np.zeros(nx), np.arange(nx)), (np.full(nx, ny - 1), np.arange(nx)),
                         (np.arange(ny), np.zeros(ny)), (np.arange(ny), np.full(ny, nx - 1))):
            n = (rr_.size - 1) * 4 + 1
            er = np.interp(np.linspace(0, rr_.size - 1, n), np.arange(rr_.size), rr_).astype(np.float32)
            ec = np.interp(np.linspace(0, cc_.size - 1, n), np.arange(cc_.size), cc_).astype(np.float32)
            i0, j0 = np.minimum(er.astype(np.int32), ny - 2), np.minimum(ec.astype(np.int32), nx - 2)
            wr, wc = er - i0, ec - j0
            top = (z[i0, j0] * (1 - wr) * (1 - wc) + z[i0, j0 + 1] * (1 - wr) * wc + z[i0 + 1, j0] * wr * (1 - wc) + z[i0 + 1, j0 + 1] * wr * wc)
            ex = xs0[j0] * (1 - wc) + xs0[j0 + 1] * wc
            ey = ys0[i0] * (1 - wr) + ys0[i0 + 1] * wr
            for t in np.linspace(0.0, 1.0, 160, dtype=np.float32)[1:]:
                zz = top * (1 - t) + base * t
                d0, d1, d2 = ex - eye[0], ey - eye[1], zz - eye[2]
                qd_ = d0 * fwd[0] + d1 * fwd[1] + d2 * fwd[2]
                safe = np.maximum(qd_, 1.0)
                qx = cx + foc * (d0 * right[0] + d1 * right[1] + d2 * right[2]) / safe
                qy = cy - foc * (d0 * up[0] + d1 * up[1] + d2 * up[2]) / safe
                ok = (qx >= 0) & (qx < W - bw) & (qy >= 0) & (qy < H) & (qd_ > 1.0)
                if ok.any():
                    P.append(qy[ok].astype(np.int32) * W + qx[ok].astype(np.int32))
                    D.append(qd_[ok].astype(np.float32))
                    RF.append(np.full(int(ok.sum()), -1.0, dtype=np.float32))          # row -1 marks a wall
                    CF.append(np.full(int(ok.sum()), t, dtype=np.float32))             # how far down the wall
    pix, qd, rf, cf = np.concatenate(P), np.concatenate(D), np.concatenate(RF), np.concatenate(CF)
    del P, D, RF, CF
    lo, hi = float(qd.min()), float(qd.max())
    key = (65535.0 - (qd - lo) / max(hi - lo, 1e-6) * 65535.0).astype(np.uint16)      # far first
    order = np.argsort(key, kind="stable")
    pix = pix[order]
    offs = np.array([dy * W + dx for dy in range(bh) for dx in range(bw)], dtype=np.int32)
    buf = np.full(H * W + bh * W + bw, -1, dtype=np.int32)       # a little room below the last row
    step = max(1, 24_000_000 // offs.size)
    for a in range(0, pix.size, step):                           # far to near: a nearer point paints over a farther one
        part = pix[a:a + step]
        buf[(part[:, None] + offs[None, :]).ravel()] = np.repeat(order[a:a + part.size].astype(np.int32), offs.size)
    hit = buf[: H * W] >= 0
    src = buf[: H * W][hit]
    row.reshape(-1)[hit] = rf[src]
    col.reshape(-1)[hit] = cf[src]
    dep.reshape(-1)[hit] = qd[src]
    return View(terrain, camera, (w, h), row, col, dep, ss)


def orbit(camera: Camera, degrees: float) -> Camera:
    """The same camera turned around its target by ``degrees`` (positive = the camera moves clockwise seen from above)."""
    return Camera(camera.target, camera.distance, camera.azimuth + degrees, camera.tilt, camera.fov, camera.shift)
