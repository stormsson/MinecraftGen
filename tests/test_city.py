import random
import unittest

from mcgen import omnigrid
from mcgen.legend import OUTDOOR
from mcgen.pipeline import generate
from tests.helpers import check_valid


class OmnigridTest(unittest.TestCase):
    def test_subdivide_tiles_the_area(self):
        cells = omnigrid.subdivide(random.Random(1), 1, 1, 60, 40, minimum_size=4,
                                   level_multiplier=0.95, guaranteed_divides=6)
        self.assertEqual(sum((c.x2 - c.x1 + 1) * (c.y2 - c.y1 + 1) for c in cells), 60 * 40)
        for c in cells:
            self.assertGreaterEqual(c.x2 - c.x1 + 1, 4)
            self.assertGreaterEqual(c.y2 - c.y1 + 1, 4)
            for b in c.borders:
                self.assertIs(b.inverse.inverse, b)
                self.assertEqual(b.len, b.inverse.len)

    def test_connect_merges_groups(self):
        cells = omnigrid.subdivide(random.Random(2), 0, 0, 39, 29, minimum_size=5, guaranteed_divides=4)
        groups = omnigrid.connect(random.Random(2), cells, lambda g: 10, lambda c: 10,
                                  lambda b: 10 if b.with_.group is not b.of.group else 0)
        self.assertEqual(len(groups), 1)


class CityTest(unittest.TestCase):
    def test_many_seeds(self):
        for name in ("chaotic_city", "stronghold"):
            for seed in range(60):
                check_valid(self, name, seed)

    def test_fortress_walls(self):
        for seed in range(20):
            res = check_valid(self, "stronghold", seed, walls=True)
            self.assertGreater(res.grid.count({OUTDOOR}), 0)

    def test_outdoor_and_indoor(self):
        g = generate("chaotic_city", 3, market=True).grid
        self.assertGreater(g.count({OUTDOOR}), 0)

    def test_deterministic(self):
        for name in ("chaotic_city", "stronghold"):
            a = generate(name, 42).grid.to_lines()
            self.assertEqual(a, generate(name, 42).grid.to_lines(), name)


if __name__ == "__main__":
    unittest.main()
