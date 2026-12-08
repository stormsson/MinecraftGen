"""Noise functions as used by DCSS (dat/dlua/layout/procedural.lua).

simplex3: port of crawl-ref/source/perlin.cc (Stefan Gustavson's public-domain simplex noise).
worley: port of crawl-ref/source/worley.cc (Copyright 1994, 2002 Steven Worley, MIT-style licence).
The rest (procedural combinators) is a port of procedural.lua (GPL v2+)."""
from __future__ import annotations

import math
import random

_PERM = [151, 160, 137, 91, 90, 15, 131, 13, 201, 95, 96, 53, 194, 233, 7, 225, 140, 36, 103, 30, 69, 142, 8, 99, 37, 240, 21, 10, 23, 190, 6, 148, 247, 120, 234, 75, 0, 26, 197, 62, 94, 252, 219, 203, 117, 35, 11, 32, 57, 177, 33, 88, 237, 149, 56, 87, 174, 20, 125, 136, 171, 168, 68, 175, 74, 165, 71, 134, 139, 48, 27, 166, 77, 146, 158, 231, 83, 111, 229, 122, 60, 211, 133, 230, 220, 105, 92, 41, 55, 46, 245, 40, 244, 102, 143, 54, 65, 25, 63, 161, 1, 216, 80, 73, 209, 76, 132, 187, 208, 89, 18, 169, 200, 196, 135, 130, 116, 188, 159, 86, 164, 100, 109, 198, 173, 186, 3, 64, 52, 217, 226, 250, 124, 123, 5, 202, 38, 147, 118, 126, 255, 82, 85, 212, 207, 206, 59, 227, 47, 16, 58, 17, 182, 189, 28, 42, 223, 183, 170, 213, 119, 248, 152, 2, 44, 154, 163, 70, 221, 153, 101, 155, 167, 43, 172, 9, 129, 22, 39, 253, 19, 98, 108, 110, 79, 113, 224, 232, 178, 185, 112, 104, 218, 246, 97, 228, 251, 34, 242, 193, 238, 210, 144, 12, 191, 179, 162, 241, 81, 51, 145, 235, 249, 14, 239, 107, 49, 192, 214, 31, 181, 199, 106, 157, 184, 84, 204, 176, 115, 121, 50, 45, 127, 4, 150, 254, 138, 236, 205, 93, 222, 114, 67, 29, 24, 72, 243, 141, 128, 195, 78, 66, 215, 61, 156, 180]
PERM = _PERM + _PERM
PERM_MOD12 = [p % 12 for p in PERM]
GRAD3 = ((1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0), (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
         (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1))
F3, G3 = 1.0 / 3.0, 1.0 / 6.0


def simplex3(xin: float, yin: float, zin: float) -> float:
    """3D simplex noise in about [-1, 1]."""
    s = (xin + yin + zin) * F3
    i, j, k = math.floor(xin + s), math.floor(yin + s), math.floor(zin + s)
    t = (i + j + k) * G3
    x0, y0, z0 = xin - (i - t), yin - (j - t), zin - (k - t)
    if x0 >= y0:
        if y0 >= z0:
            i1, j1, k1, i2, j2, k2 = 1, 0, 0, 1, 1, 0
        elif x0 >= z0:
            i1, j1, k1, i2, j2, k2 = 1, 0, 0, 1, 0, 1
        else:
            i1, j1, k1, i2, j2, k2 = 0, 0, 1, 1, 0, 1
    else:
        if y0 < z0:
            i1, j1, k1, i2, j2, k2 = 0, 0, 1, 0, 1, 1
        elif x0 < z0:
            i1, j1, k1, i2, j2, k2 = 0, 1, 0, 0, 1, 1
        else:
            i1, j1, k1, i2, j2, k2 = 0, 1, 0, 1, 1, 0
    corners = (
        (x0, y0, z0, 0, 0, 0),
        (x0 - i1 + G3, y0 - j1 + G3, z0 - k1 + G3, i1, j1, k1),
        (x0 - i2 + 2 * G3, y0 - j2 + 2 * G3, z0 - k2 + 2 * G3, i2, j2, k2),
        (x0 - 1 + 3 * G3, y0 - 1 + 3 * G3, z0 - 1 + 3 * G3, 1, 1, 1),
    )
    ii, jj, kk = i & 255, j & 255, k & 255
    n = 0.0
    for x, y, z, a, b, c in corners:
        tt = 0.6 - x * x - y * y - z * z
        if tt > 0:
            g = GRAD3[PERM_MOD12[ii + a + PERM[jj + b + PERM[kk + c]]]]
            tt *= tt
            n += tt * tt * (g[0] * x + g[1] * y + g[2] * z)
    return 32.0 * n


POISSON = [4,3,1,1,1,2,4,2,2,2,5,1,0,2,1,2,2,0,4,3,2,1,2,1,3,2,2,4,2,2,5,1,2,3,2,2,2,2,2,3,
    2,4,2,5,3,2,2,2,5,3,3,5,2,1,3,3,4,4,2,3,0,4,2,2,2,1,3,2,2,2,3,3,3,1,2,0,2,1,1,2,
    2,2,2,5,3,2,3,2,3,2,2,1,0,2,1,1,2,1,2,2,1,3,4,2,2,2,5,4,2,4,2,2,5,4,3,2,2,5,4,3,
    3,3,5,2,2,2,2,2,3,1,1,4,2,1,3,3,4,3,2,4,3,3,3,4,5,1,4,2,4,3,1,2,3,5,3,2,1,3,1,3,
    3,3,2,3,1,5,5,4,2,2,4,1,3,4,1,5,3,3,5,3,4,3,2,2,1,1,1,1,1,2,4,5,4,5,4,2,1,5,1,1,
    2,3,3,3,2,5,2,3,3,2,0,2,1,1,4,2,1,3,2,1,2,2,3,2,5,5,3,4,5,5,2,4,4,5,3,2,2,2,1,4,
    2,3,3,4,2,5,4,2,4,2,2,2,4,5,3,2]
DENSITY = 0.398150
M32 = 0xFFFFFFFF


def worley(x: float, y: float, z: float) -> tuple[float, float, int]:
    """Returns (F1, F2, id of nearest feature point). Distances are Euclidean."""
    ax, ay, az = DENSITY * x, DENSITY * y, DENSITY * z
    ix, iy, iz = math.floor(ax), math.floor(ay), math.floor(az)
    best = [(math.inf, 0), (math.inf, 0)]
    for dxi in (-1, 0, 1):
        for dyi in (-1, 0, 1):
            for dzi in (-1, 0, 1):
                xi, yi, zi = ix + dxi, iy + dyi, iz + dzi
                seed = (702395077 * xi + 915488749 * yi + 2120969693 * zi) & M32
                count = POISSON[(seed >> 24) % 256]
                seed = (1402024253 * seed + 586950981) & M32
                for _ in range(count):
                    this_id = seed
                    seed = (1402024253 * seed + 586950981) & M32
                    fx = (seed + 0.5) / 4294967296.0
                    seed = (1402024253 * seed + 586950981) & M32
                    fy = (seed + 0.5) / 4294967296.0
                    seed = (1402024253 * seed + 586950981) & M32
                    fz = (seed + 0.5) / 4294967296.0
                    seed = (1402024253 * seed + 586950981) & M32
                    ddx, ddy, ddz = xi + fx - ax, yi + fy - ay, zi + fz - az
                    d2 = ddx * ddx + ddy * ddy + ddz * ddz
                    if d2 < best[1][0]:
                        if d2 < best[0][0]:
                            best = [(d2, this_id), best[0]]
                        else:
                            best[1] = (d2, this_id)
    return math.sqrt(best[0][0]) / DENSITY, math.sqrt(best[1][0]) / DENSITY, best[0][1]


# --- procedural.lua combinators: each returns f(x, y) ---

def simplex(rng: random.Random, scale: float, unit: bool = True):
    s = scale / 10
    ox, oy, oz = 100 + rng.random(), 100 + rng.random(), 100 + rng.random()

    def f(x, y):
        r = simplex3(x * s + ox, y * s + oy, oz)
        return r / 2 + 0.5 if unit else r
    return f


def worley_diff(rng: random.Random, scale: float):
    """f(x, y) -> (F2 - F1, id)."""
    s = scale * 0.8
    ox, oy, oz = rng.randrange(1000000), rng.randrange(1000000), rng.randrange(1000000)

    def f(x, y):
        d1, d2, i = worley(x * s + ox, y * s + oy, oz)
        return d2 - d1, i
    return f


def first(f):
    """Drop the id from a worley_diff function."""
    return lambda x, y: f(x, y)[0]


def minmax_map(v: float, lo: float, hi: float) -> float:
    return 0.0 if v < lo else 1.0 if v > hi else (v - lo) / (hi - lo)


def border(width: int, height: int, padding: int = 10):
    """1 at the map edge, fading to 0 over `padding` cells."""
    x2, y2 = width - 1, height - 1
    return lambda x, y: 1 - minmax_map(min(x, y, x2 - x, y2 - y), 0, padding + 1)


def distance(ox: float, oy: float, radius: float):
    return lambda x, y: math.hypot(x - ox, y - oy) / radius


def distort(source, offx, offy, scale: float):
    return lambda x, y: source(x + offx(x, y) * scale, y + offy(x, y) * scale)
