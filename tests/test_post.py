import random
import unittest

from mcgen import post
from mcgen.grid import Grid


class PostTest(unittest.TestCase):
    def grid(self):
        return Grid.from_lines([
            "#########",
            "#...#..##",
            "#...#..##",
            "#########",
            "#.#######",
            "#########",
        ])

    def test_zones_sorted_largest_first(self):
        sizes = [len(z) for z in post.zones(self.grid())]
        self.assertEqual(sizes, [6, 4, 1])

    def test_fill_small_zones(self):
        g = self.grid()
        self.assertEqual(post.fill_small_zones(g, keep=1), 5)
        self.assertTrue(post.is_connected(g))

    def test_stairs_at_far_ends(self):
        g = Grid.from_lines(["#######", "#.....#", "#######"])
        a, b = post.place_stairs(g, random.Random(1))
        self.assertEqual({a, b}, {(1, 1), (5, 1)})

    def test_trim_walls(self):
        g = Grid.from_lines(["#####", "#####", "##.##", "#####", "#####"])
        post.trim_walls(g)
        self.assertEqual(g.to_lines(), ["     ", " ### ", " #.# ", " ### ", "     "])

    def test_fix_doors(self):
        g = Grid.from_lines(["#####", "#.+.#", "#.#.#", "#+..#", "#####"])
        self.assertEqual(post.fix_doors(g), 1)
        self.assertEqual(g.to_lines(), ["#####", "#.+.#", "#.#.#", "#...#", "#####"])


if __name__ == "__main__":
    unittest.main()
