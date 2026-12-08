import json
import random
import unittest

from mcgen import prefab
from mcgen.legend import DOOR, MARKERS, SOLID
from mcgen.pipeline import generate

from .helpers import check_valid

SAMPLE = """# comment
NAME:   t1
TAGS:   treasure no_rotate
WEIGHT: 5
SUBST:  ? = #:1 .:3
MAP
#@#
#?#
#C#
ENDMAP
"""


class TestParse(unittest.TestCase):
    def test_parse(self):
        (p,) = prefab.parse_prefabs(SAMPLE)
        self.assertEqual((p.name, p.weight, p.tags, p.size), ("t1", 5, {"treasure", "no_rotate"}, (3, 3)))
        self.assertEqual(p.subst, [("?", [(1, "#"), (3, ".")])])
        lines = prefab.apply_subst(p, random.Random(1))
        self.assertIn(lines[1][1], "#.")

    def test_errors(self):
        with self.assertRaises(ValueError):
            prefab.parse_prefabs("NAME: x\nMAP\n#Q#\nENDMAP\n")
        with self.assertRaises(ValueError):
            prefab.parse_prefabs("NAME: x\nMAP\n###\n")
        with self.assertRaises(ValueError):
            prefab.parse_prefabs("TAGS: a\n")

    def test_transform(self):
        lines = ["ab", "cd", "ef"]
        out, how = prefab.transform(lines, set(), random.Random(3))
        self.assertEqual(sorted("".join(out)), sorted("abcdef"))
        self.assertEqual(prefab.transform(lines, {"no_rotate", "no_hmirror", "no_vmirror"},
                                          random.Random(0)), (lines, "none"))
        rot = ["".join(c) for c in zip(*lines[::-1])]
        self.assertEqual(rot, ["eca", "fdb"])


class TestLibrary(unittest.TestCase):
    def test_library_is_sound(self):
        lib = prefab.library()
        self.assertGreaterEqual(len(lib), 6)
        for p in lib.values():
            w, h = p.size
            rows = [line.ljust(w) for line in p.lines]
            solid = lambda x, y: not (0 <= x < w and 0 <= y < h) or rows[y][x] in SOLID  # noqa: E731
            for y, row in enumerate(rows):
                for x, ch in enumerate(row):
                    if ch == DOOR:
                        framed = (solid(x, y - 1) and solid(x, y + 1)) or (solid(x - 1, y) and solid(x + 1, y))
                        self.assertTrue(framed, (p.name, x, y))
                    if ch == prefab.EXIT:
                        edge = any(not (0 <= nx < w and 0 <= ny < h) or rows[ny][nx] == " "
                                   for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
                        self.assertTrue(edge, (p.name, x, y))


class TestPlacement(unittest.TestCase):
    def test_every_prefab_in_layouts(self):
        for gen in ("basic", "roguey", "cellular", "forest", "stronghold"):
            for i, name in enumerate(prefab.library()):
                res = check_valid(self, gen, 100 + i, prefab=name)
                self.assertEqual([p.name for p in res.prefabs], [name])
                p = res.prefabs[0]
                for c in (res.entrance, res.exit):
                    inside = p.x <= c[0] < p.x + p.width and p.y <= c[1] < p.y + p.height
                    self.assertFalse(inside, (gen, name, c))

    def test_random_prefabs_and_sidecar(self):
        res = check_valid(self, "basic", 7, prefabs=3)
        self.assertEqual(len(res.prefabs), 3)
        self.assertEqual(len({p.name for p in res.prefabs}), 3)
        data = json.loads(json.dumps(res.sidecar()))
        self.assertEqual(len(data["prefabs"]), 3)
        for m in data["markers"]:
            self.assertEqual(MARKERS[res.grid[m["x"], m["y"]]], m["kind"])
            self.assertIsNotNone(m["prefab"])

    def test_tags(self):
        res = generate("maze", 3, prefabs=1, prefab_tags="boss")
        self.assertEqual(res.prefabs[0].name, "boss_arena")
        self.assertEqual(res.grid.count({"B"}), 1)

    def test_deterministic(self):
        a = generate("cellular", 11, prefabs=2)
        b = generate("cellular", 11, prefabs=2)
        self.assertEqual(a.grid.to_lines(), b.grid.to_lines())

    def test_unknown_prefab(self):
        with self.assertRaises(KeyError):
            generate("basic", 1, prefab="nope")


if __name__ == "__main__":
    unittest.main()
