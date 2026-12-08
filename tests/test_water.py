import random
import unittest

from mcgen import extras, post
from mcgen.grid import Grid
from mcgen.legend import DEEP, FLOOR, LAVA, SHALLOW, WALL
from mcgen.pipeline import generate
from tests.helpers import check_valid


class WaterTest(unittest.TestCase):
    def test_cave_pools_many_seeds(self):
        for seed in range(60):
            check_valid(self, "cave_pools", seed)

    def test_cave_pools_liquids(self):
        g = generate("cave_pools", 1, liquid="lava").grid
        self.assertGreater(g.count({LAVA}), 0)
        g = generate("cave_pools", 1, liquid="none").grid
        self.assertEqual(g.count({LAVA, DEEP}), 0)

    def test_basic_deep_levels_valid(self):
        liquid = 0
        for seed in range(60):
            res = check_valid(self, "basic", seed, depth=15)
            liquid += res.grid.count({DEEP, LAVA, SHALLOW})
        self.assertGreater(liquid, 0)

    def test_bridge_across_river(self):
        rows = ["#########"] + ["#...w...#"] * 5 + ["#########"]
        g = Grid.from_lines(rows)
        self.assertEqual(post.bridge_zones(g, min_size=5), 1)
        self.assertTrue(post.is_connected(g))
        self.assertEqual(g.count({SHALLOW}), 1)

    def test_lava_bridge_becomes_floor(self):
        g = Grid.from_lines(["#######", "#..l..#", "#..l..#", "#######"])
        post.bridge_zones(g, min_size=2)
        self.assertEqual(g.count({LAVA}), 1)
        self.assertTrue(post.is_connected(g))

    def test_add_pools_leaves_paths(self):
        g = Grid(40, 30, WALL)
        for y in range(1, 29):
            for x in range(1, 39):
                g[x, y] = FLOOR
        extras.add_pools(g, random.Random(4), {DEEP: 1}, pool_size=20)
        self.assertGreater(g.count({DEEP}), 0)
        self.assertTrue(post.is_connected(g))

    def test_trim_keeps_walls_next_to_liquid(self):
        g = Grid.from_lines(["#####", "#####", "##w##", "#####", "#####"])
        post.trim_walls(g)
        self.assertEqual(g.to_lines()[1:4], [" ### ", " #w# ", " ### "])


if __name__ == "__main__":
    unittest.main()
