import random
import unittest

from mcgen.generators.roguey import Room, dig_maze
from mcgen.grid import Grid
from mcgen.legend import FLOOR
from mcgen.pipeline import generate
from mcgen import post
from tests.helpers import check_valid


class RoomsTest(unittest.TestCase):
    def test_deterministic(self):
        for name in ("roguey", "basic"):
            a = generate(name, 42).grid.to_lines()
            self.assertEqual(a, generate(name, 42).grid.to_lines(), name)
            self.assertNotEqual(a, generate(name, 43).grid.to_lines(), name)

    def test_roguey_many_seeds(self):
        for seed in range(100):
            check_valid(self, "roguey", seed)

    def test_basic_many_seeds(self):
        for seed in range(100):
            check_valid(self, "basic", seed)

    def test_roguey_grid_size_params(self):
        for rows, cols in ((3, 3), (5, 5), (3, 5)):
            check_valid(self, "roguey", 1, rows=rows, cols=cols)

    def test_maze_is_perfect_and_connected(self):
        g = Grid(15, 11)
        dig_maze(g, random.Random(3), Room(1, 1, 13, 9, True, True, FLOOR))
        self.assertTrue(post.is_connected(g))
        # every lattice point (odd offsets from x1,y1 even) is dug
        for y in range(1, 10, 2):
            for x in range(1, 14, 2):
                self.assertEqual(g[x, y], FLOOR)


if __name__ == "__main__":
    unittest.main()
