import unittest

from mcgen.pipeline import generate
from tests.helpers import check_valid


class SpottyTest(unittest.TestCase):
    def test_deterministic(self):
        a = generate("spotty", 42).grid.to_lines()
        self.assertEqual(a, generate("spotty", 42).grid.to_lines())
        self.assertNotEqual(a, generate("spotty", 43).grid.to_lines())

    def test_many_seeds_valid(self):
        for seed in range(100):
            res = check_valid(self, "spotty", seed)
            self.assertGreater(res.floor_pct, 15.0, seed)

    def test_params(self):
        res = generate("spotty", 7, iterations=1200, boxy=False)
        self.assertEqual(res.params, {"iterations": 1200, "boxy": False})


if __name__ == "__main__":
    unittest.main()
