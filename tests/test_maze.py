import random
import unittest

from mcgen.generators import maze
from mcgen.pipeline import generate
from tests.helpers import check_valid


def edges(g):
    return sum(1 for x, y in g.coords() if g.passable(x, y)
               for nx, ny in ((x + 1, y), (x, y + 1)) if g.in_bounds(nx, ny) and g.passable(nx, ny))


class MazeTest(unittest.TestCase):
    def test_many_seeds(self):
        for seed in range(100):
            check_valid(self, "maze", seed)

    def test_deterministic(self):
        a = generate("maze", 42).grid.to_lines()
        self.assertEqual(a, generate("maze", 42).grid.to_lines())

    def test_perfect_maze_is_a_tree(self):
        g = maze.generate(41, 31, random.Random(5), rooms=0, braid_fraction=0.0, loops=0.0)
        cells = g.count({"."})
        self.assertEqual(edges(g), cells - 1)

    def test_braid_removes_dead_ends(self):
        def dead_ends(g):
            return sum(1 for x, y in g.coords() if g.passable(x, y)
                       and sum(g.passable(*n) for n in g.neighbors(x, y)) == 1)
        perfect = maze.generate(41, 31, random.Random(5), rooms=0, braid_fraction=0.0, loops=0.0)
        braided = maze.generate(41, 31, random.Random(5), rooms=0, braid_fraction=1.0, loops=0.0)
        self.assertLess(dead_ends(braided), dead_ends(perfect) // 4)

    def test_rooms_are_placed(self):
        g = maze.generate(80, 70, random.Random(2), rooms=6, braid_fraction=0.0)
        # a room is a 3x3 (or bigger) block of floor, impossible in a pure maze
        blocks = sum(1 for x in range(1, 77) for y in range(1, 67)
                     if all(g.passable(x + i, y + j) for i in range(3) for j in range(3)))
        self.assertGreater(blocks, 0)


if __name__ == "__main__":
    unittest.main()
