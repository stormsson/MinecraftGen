"""Read/write the .txt map format (ADR 0002): one row of text per map row."""
from __future__ import annotations

from pathlib import Path

from .grid import Grid
from .legend import GLYPHS


def write_map(path: str | Path, grid: Grid) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(grid.to_lines()) + "\n", encoding="utf-8", newline="\n")


def read_map(path: str | Path, glyphs: set[str] = GLYPHS) -> Grid:
    text = Path(path).read_text(encoding="utf-8")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    lines = [line.rstrip("\r") for line in lines]
    grid = Grid.from_lines(lines)
    for x, y in grid.coords():
        if grid[x, y] not in glyphs:
            raise ValueError(f"unknown glyph {grid[x, y]!r} at ({x}, {y})")
    return grid
