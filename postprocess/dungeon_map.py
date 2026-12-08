"""A floor plan of the dungeon as a Minecraft map item.

A normal map draws the highest block, so it shows the ground above an underground dungeon. This
module draws the plan from the map grid instead and writes it as a locked map file
(`<world>/data/map_<id>.dat`). The starting kit then holds `filled_map[map_id=<id>]`.

North is up, as in the build. One map is 128x128 pixels.

Two kinds:
- `render`: a plan only. Each cell gets the same whole number of pixels (grid cropped first).
  No player arrow: the build position is not known when the file is written.
- `render_world`: for builds at a fixed spot (export placement "fixed"). Pixels sit on the real
  blocks, as a vanilla map draws them, so the game shows the player arrow (trackingPosition).
  Scale 0 (1 block per pixel) when the dungeon fits in 128 blocks, else 1, 2...
"""
from __future__ import annotations

import gzip
import io
import struct
import zlib

SIZE = 128
DATA_VERSION = 3953   # 1.21: the game upgrades older map files on load
FIRST_ID = 100_000    # far above the ids players get from empty maps

# map colour = base * 4 + shade; shade 2 is the plain colour, 1 a bit darker
BASE = {"none": 0, "grass": 1, "fire": 4, "plant": 7, "snow": 8, "stone": 11, "water": 12, "wood": 13,
        "yellow": 18, "gray": 21, "blue": 25, "green": 27, "red": 28, "gold": 30, "emerald": 33}
GLYPH_COLOR = {
    "#": ("gray", 1), " ": ("none", 0),
    ".": ("snow", 2), ",": ("grass", 2), "^": ("snow", 2),
    "C": ("snow", 2), "M": ("snow", 2), "B": ("snow", 2), "A": ("snow", 2), "F": ("snow", 2),
    "+": ("wood", 2), "~": ("water", 2), "w": ("water", 1), "l": ("fire", 2), "t": ("plant", 2),
    "<": ("emerald", 2), ">": ("gold", 2),
}
LOCK_COLORS = {"red", "blue", "yellow", "green"}


def _color(name: str, shade: int) -> int:
    c = BASE[name] * 4 + shade
    return c - 256 if c > 127 else c        # stored as signed bytes


def render(rows: list[str], markers: list[dict] | None = None) -> bytes:
    """128*128 colour bytes, row by row (index = x + z * 128)."""
    cells = [(x, y) for y, r in enumerate(rows) for x, g in enumerate(r) if g != " "]
    pixels = bytearray(SIZE * SIZE)
    if not cells:
        return bytes(pixels)
    x0, x1 = min(c[0] for c in cells), max(c[0] for c in cells)
    y0, y1 = min(c[1] for c in cells), max(c[1] for c in cells)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    px = max(1, min(SIZE // w, SIZE // h))
    ox, oy = (SIZE - w * px) // 2, (SIZE - h * px) // 2
    locks = {(m["x"], m["y"]): m["color"] for m in markers or []
             if m.get("kind") == "lock" and m.get("color") in LOCK_COLORS}
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            g = rows[y][x] if x < len(rows[y]) else " "
            name, shade = (locks[x, y], 2) if (x, y) in locks else GLYPH_COLOR.get(g, ("snow", 2))
            col = _color(name, shade) & 0xFF
            for dy in range(px):
                py = oy + (y - y0) * px + dy
                if not 0 <= py < SIZE:
                    continue
                for dx in range(px):
                    pxx = ox + (x - x0) * px + dx
                    if 0 <= pxx < SIZE:
                        pixels[pxx + py * SIZE] = col
    return bytes(pixels)


def _cell_color(rows: list[str], locks: dict, x: int, y: int) -> int:
    g = rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else " "
    name, shade = (locks[x, y], 2) if (x, y) in locks else GLYPH_COLOR.get(g, ("snow", 2))
    return _color(name, shade) & 0xFF


def render_world(rows: list[str], markers: list[dict] | None, cell_blocks: int,
                 anchor: tuple[int, int], origin: tuple[int, int]) -> tuple[bytes, int, int, int]:
    """Plan on world blocks. `anchor`: the '<' cell; `origin`: world (x, z) of that cell's
    north-west block; `cell_blocks`: export scale. Returns (colours, map scale, xCenter, zCenter)."""
    cells = [(x, y) for y, r in enumerate(rows) for x, g in enumerate(r) if g != " "]
    if not cells:
        return bytes(SIZE * SIZE), 0, origin[0], origin[1]
    s, (ax, ay), (ox, oz) = cell_blocks, anchor, origin
    wx0 = ox + (min(c[0] for c in cells) - ax) * s
    wx1 = ox + (max(c[0] for c in cells) - ax) * s + s - 1
    wz0 = oz + (min(c[1] for c in cells) - ay) * s
    wz1 = oz + (max(c[1] for c in cells) - ay) * s + s - 1
    scale = 0
    while max(wx1 - wx0 + 1, wz1 - wz0 + 1) > SIZE << scale and scale < 4:
        scale += 1
    step = 1 << scale
    cx = round((wx0 + wx1 + 1) / 2 / step) * step     # a multiple of the pixel size, as the game uses
    cz = round((wz0 + wz1 + 1) / 2 / step) * step
    locks = {(m["x"], m["y"]): m["color"] for m in markers or []
             if m.get("kind") == "lock" and m.get("color") in LOCK_COLORS}
    pixels = bytearray(SIZE * SIZE)
    for pz in range(SIZE):
        wz = (cz // step + pz - SIZE // 2) * step
        for px in range(SIZE):
            wx = (cx // step + px - SIZE // 2) * step
            gx, gy = ax + (wx - ox) // s, ay + (wz - oz) // s
            pixels[px + pz * SIZE] = _cell_color(rows, locks, gx, gy)
    return bytes(pixels), scale, cx, cz


def map_id(ident: str, colors: bytes, center: tuple[int, int] = (0, 0)) -> int:
    """Stable for the same plan, new when the plan changes (the game caches map files)."""
    return FIRST_ID + zlib.crc32(ident.encode() + colors + repr(center).encode()) % 900_000


# minimal NBT writer: just the tags a map file needs
def _str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _tag(tag: int, name: str, payload: bytes) -> bytes:
    return bytes([tag]) + _str(name) + payload


def map_nbt(colors: bytes, scale: int = 0, center: tuple[int, int] = (0, 0), tracking: bool = False) -> bytes:
    data = b"".join([
        _tag(1, "scale", bytes([scale])),
        _tag(8, "dimension", _str("minecraft:overworld")),
        _tag(1, "trackingPosition", b"\x01" if tracking else b"\x00"),
        _tag(1, "unlimitedTracking", b"\x00"),
        _tag(1, "locked", b"\x01"),
        _tag(3, "xCenter", struct.pack(">i", center[0])),
        _tag(3, "zCenter", struct.pack(">i", center[1])),
        _tag(7, "colors", struct.pack(">i", len(colors)) + colors),
        _tag(9, "banners", b"\x0a" + struct.pack(">i", 0)),
        _tag(9, "frames", b"\x0a" + struct.pack(">i", 0)),
    ]) + b"\x00"
    root = _tag(10, "data", data) + _tag(3, "DataVersion", struct.pack(">i", DATA_VERSION)) + b"\x00"
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as f:
        f.write(_tag(10, "", root))
    return buf.getvalue()

