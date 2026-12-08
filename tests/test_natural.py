import random
import unittest

from mcgen import noise
from mcgen.legend import OUTDOOR, TREE, WALL
from mcgen.pipeline import generate
from tests.helpers import check_valid


class NoiseTest(unittest.TestCase):
    def test_simplex_range(self):
        rng = random.Random(1)
        vals = [noise.simplex3(rng.random() * 50, rng.random() * 50, 100.3) for _ in range(5000)]
        self.assertGreaterEqual(min(vals), -1.0)
        self.assertLessEqual(max(vals), 1.0)
        self.assertLess(min(vals), -0.5)
        self.assertGreater(max(vals), 0.5)

    def test_worley(self):
        for i in range(200):
            d1, d2, fid = noise.worley(i * 0.37, i * 0.11, 5.0)
            self.assertLessEqual(d1, d2)
            self.assertIsInstance(fid, int)
        # same input, same output (hash based, no state)
        self.assertEqual(noise.worley(1.5, 2.5, 3.5), noise.worley(1.5, 2.5, 3.5))


class NaturalTest(unittest.TestCase):
    def test_many_seeds(self):
        for name in ("noise_cave", "forest", "swamp"):
            for seed in range(25):
                check_valid(self, name, seed)

    def test_noise_cave_variants(self):
        for p in ("twisty", "angular"):
            for s in ("none", "blobs", "angular_rooms", "cavern"):
                check_valid(self, "noise_cave", 3, primary=p, secondary=s)

    def test_forest_branches(self):
        g = check_valid(self, "forest", 4, branch="forest").grid
        self.assertGreater(g.count({OUTDOOR}), 0)
        self.assertEqual(g.count({WALL}), 0)
        g = check_valid(self, "forest", 4, branch="dungeon").grid
        self.assertGreater(g.count({TREE}), 0)

    def test_swamp_outdoor(self):
        g = generate("swamp", 5).grid
        self.assertGreater(g.count({OUTDOOR}), 0)
        self.assertEqual(g[0, 0], TREE)


if __name__ == "__main__":
    unittest.main()
