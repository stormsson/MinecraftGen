"""Greedy merge of same-block voxels into boxes (one /fill each)."""
from __future__ import annotations

from typing import Iterator

Pos = tuple[int, int, int]
Box = tuple[Pos, Pos, str]


def boxes(voxels: dict[Pos, str], limit: int = 32768) -> Iterator[Box]:
    """Yield (min, max, block) boxes covering `voxels` exactly, each with volume <= limit.

    Grows along X, then Z, then Y. Output is ordered bottom-up (by min Y).
    """
    if limit < 1:
        raise ValueError("limit must be >= 1")
    left = dict(voxels)
    for pos in sorted(voxels, key=lambda p: (p[1], p[2], p[0])):
        block = left.get(pos)
        if block is None:
            continue
        x0, y0, z0 = pos
        x1, y1, z1 = x0, y0, z0

        def vol(xa: int, ya: int, za: int) -> int:
            return (xa - x0 + 1) * (ya - y0 + 1) * (za - z0 + 1)

        while vol(x1 + 1, y1, z1) <= limit and left.get((x1 + 1, y0, z0)) == block:
            x1 += 1
        while vol(x1, y1, z1 + 1) <= limit and all(
            left.get((x, y0, z1 + 1)) == block for x in range(x0, x1 + 1)
        ):
            z1 += 1
        while vol(x1, y1 + 1, z1) <= limit and all(
            left.get((x, y1 + 1, z)) == block for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)
        ):
            y1 += 1
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    del left[x, y, z]
        yield (x0, y0, z0), (x1, y1, z1), block
