from __future__ import annotations

from collections.abc import Iterator

from .legend import PASSABLE, WALL

N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


class Grid:
    """2D char grid. x = column, y = row. Origin top-left."""

    def __init__(self, width: int, height: int, fill: str = WALL):
        if width < 1 or height < 1:
            raise ValueError("grid must be at least 1x1")
        self.width = width
        self.height = height
        self.cells = [[fill] * width for _ in range(height)]

    @classmethod
    def from_lines(cls, lines: list[str]) -> Grid:
        if not lines:
            raise ValueError("empty map")
        width = len(lines[0])
        for i, line in enumerate(lines):
            if len(line) != width:
                raise ValueError(f"row {i} has length {len(line)}, expected {width}")
        g = cls(width, len(lines))
        g.cells = [list(line) for line in lines]
        return g

    def to_lines(self) -> list[str]:
        return ["".join(row) for row in self.cells]

    def copy(self) -> Grid:
        return Grid.from_lines(self.to_lines())

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def __getitem__(self, xy: tuple[int, int]) -> str:
        x, y = xy
        return self.cells[y][x]

    def __setitem__(self, xy: tuple[int, int], glyph: str) -> None:
        x, y = xy
        self.cells[y][x] = glyph

    def coords(self) -> Iterator[tuple[int, int]]:
        for y in range(self.height):
            for x in range(self.width):
                yield x, y

    def neighbors(self, x: int, y: int, dirs=N4) -> Iterator[tuple[int, int]]:
        for dx, dy in dirs:
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.width and 0 <= ny < self.height:
                yield nx, ny

    def count(self, glyphs: set[str]) -> int:
        return sum(1 for row in self.cells for c in row if c in glyphs)

    def passable(self, x: int, y: int) -> bool:
        return self.cells[y][x] in PASSABLE

    def __str__(self) -> str:
        return "\n".join(self.to_lines())
