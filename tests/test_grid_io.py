import tempfile
import unittest
from pathlib import Path

from mcgen.grid import Grid
from mcgen.mapio import read_map, write_map


class GridIOTest(unittest.TestCase):
    def test_roundtrip_keeps_spaces(self):
        g = Grid.from_lines(["  ###", " #.<#", " #>.#", " ####"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.txt"
            write_map(p, g)
            self.assertEqual(read_map(p).to_lines(), g.to_lines())

    def test_rejects_ragged_rows(self):
        with self.assertRaises(ValueError):
            Grid.from_lines(["###", "#."])

    def test_rejects_unknown_glyph(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.txt"
            p.write_text("###\n#Z#\n###\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_map(p)


if __name__ == "__main__":
    unittest.main()
