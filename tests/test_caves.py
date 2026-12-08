import random
import unittest

from mcgen import post
from mcgen.generators import delve
from mcgen.grid import Grid
from mcgen.legend import WALL
from mcgen.pipeline import generate
from tests.helpers import check_valid


class CavesTest(unittest.TestCase):
    def test_delve_many_seeds(self):
        for seed in range(100):
            check_valid(self, "delve", seed)

    def test_cellular_many_seeds(self):
        for seed in range(100):
            check_valid(self, "cellular", seed)

    def test_deterministic(self):
        for name in ("delve", "cellular"):
            a = generate(name, 42).grid.to_lines()
            self.assertEqual(a, generate(name, 42).grid.to_lines(), name)

    def test_delve_respects_cellnum_and_border(self):
        g = Grid(40, 30, WALL)
        dug = delve.delve(g, random.Random(1), 3, 3, 0, 150, 1)
        self.assertEqual(dug, 150)
        self.assertEqual(g.count({"."}), 150)
        for x in range(40):
            self.assertEqual(g[x, 0], WALL)
            self.assertEqual(g[x, 29], WALL)

    def test_delve_no_loops_is_one_group(self):
        g = Grid(40, 30, WALL)
        delve.delve(g, random.Random(2), 3, 3, 0, 200, 1)
        post.open_diagonals(g)
        self.assertTrue(post.is_connected(g))

    def test_presets(self):
        check_valid(self, "delve", 3, preset="twisted")
        check_valid(self, "delve", 3, preset="spider")
        with self.assertRaises(ValueError):
            generate("delve", 3, preset="nope")


class DiagonalTest(unittest.TestCase):
    def test_open_diagonals(self):
        g = Grid.from_lines(["#####", "#.###", "##.##", "#####"])
        self.assertEqual(post.open_diagonals(g), 1)
        self.assertTrue(post.is_connected(g))


if __name__ == "__main__":
    unittest.main()
