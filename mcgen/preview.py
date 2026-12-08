"""PNG preview with the standard library only."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

from .grid import Grid

COLORS = {
    "#": (90, 90, 90),
    ".": (225, 215, 190),
    "+": (150, 90, 30),
    "<": (40, 170, 60),
    ">": (200, 40, 40),
    " ": (20, 20, 20),
    ",": (150, 195, 120),
    "~": (110, 170, 230),
    "w": (30, 70, 170),
    "l": (230, 90, 20),
    "t": (30, 110, 40),
    "C": (240, 200, 0),
    "M": (200, 0, 200),
    "B": (255, 0, 80),
    "A": (255, 255, 255),
    "F": (0, 220, 220),
}
UNKNOWN = (255, 0, 255)


def write_png(path: str | Path, grid: Grid, scale: int = 6) -> None:
    rows = []
    for y in range(grid.height):
        line = bytearray()
        for x in range(grid.width):
            line += bytes(COLORS.get(grid[x, y], UNKNOWN)) * scale
        rows += [b"\x00" + bytes(line)] * scale
    raw = b"".join(rows)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    ihdr = struct.pack(">IIBBBBB", grid.width * scale, grid.height * scale, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
