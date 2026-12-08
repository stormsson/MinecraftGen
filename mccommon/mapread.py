"""Read a map .txt (ADR 0002) plus its optional sidecars.

Sidecars, next to `name.txt` (docs/dcss-generator/map-format.md):
  name.json         metadata; `height_file` names the height grid
  name.height.txt   same grid size, one digit 0-9 per cell = floor height offset
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from mccommon.grid import find, glyph


@dataclass
class MapData:
    rows: list[str]
    heights: list[list[int]] | None = None
    meta: dict = field(default_factory=dict)
    name: str = "map"

    @property
    def width(self) -> int:
        return len(self.rows[0]) if self.rows else 0

    @property
    def height(self) -> int:
        return len(self.rows)

    def glyph(self, x: int, z: int) -> str:
        return glyph(self.rows, x, z)

    def offset(self, x: int, z: int) -> int:
        return self.heights[z][x] if self.heights else 0

    def find(self, g: str) -> tuple[int, int] | None:
        return find(self.rows, g)


def _lines(text: str) -> list[str]:
    lines = [ln.rstrip("\r") for ln in text.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    if any("\t" in ln for ln in lines):
        raise ValueError("tabs are not allowed in maps")
    return lines


def parse_rows(text: str) -> list[str]:
    lines = _lines(text)
    if not lines:
        raise ValueError("empty map")
    width = max(len(ln) for ln in lines)
    return [ln.ljust(width) for ln in lines]


def parse_heights(text: str, width: int, height: int) -> list[list[int]]:
    lines = _lines(text)
    if len(lines) != height or any(len(ln) > width for ln in lines):
        raise ValueError(f"height grid must be {width}x{height}")
    return [[int(c) if c.isdigit() else 0 for c in ln.ljust(width)] for ln in lines]


def read_map(path: str | Path) -> MapData:
    path = Path(path)
    rows = parse_rows(path.read_text(encoding="utf-8"))
    data = MapData(rows=rows, name=path.stem)
    meta_path = path.with_suffix(".json")
    if meta_path.exists():
        data.meta = json.loads(meta_path.read_text(encoding="utf-8"))
    hfile = data.meta.get("height_file")
    hpath = path.parent / hfile if hfile else path.with_name(path.stem + ".height.txt")
    if hpath.exists():
        data.heights = parse_heights(hpath.read_text(encoding="utf-8"), data.width, data.height)
    elif hfile:
        raise FileNotFoundError(f"height_file {hpath} named in {meta_path} not found")
    return data


def map_info(m: MapData) -> dict:
    """Generator and seed: from the sidecar JSON, else from the file name (<generator>_<seed>)."""
    name, _, tail = m.name.rpartition("_")
    guess = {"generator": name, "seed": int(tail)} if tail.isdigit() and name else {"generator": m.name, "seed": 0}
    return {**guess, **{k: m.meta[k] for k in ("generator", "seed") if k in m.meta}}
