import unittest

from mccommon.grid import BLOCKED, N4, N8, NO_ITEMS, anchor_cell, bfs, can_hold_item, find, glyph, walkable
from mccommon.text import mc_id, snbt_cmd, snbt_str
from rules.base import command_block

ROWS = ["#####",
        "#<w>#",
        "#####"]


class GridTest(unittest.TestCase):
    def test_legend(self):
        self.assertEqual(BLOCKED, set("# lt"))
        self.assertTrue(walkable("w"))          # deep water: the player swims
        self.assertFalse(can_hold_item("w"))    # ...but nothing is placed on it
        self.assertEqual(NO_ITEMS, BLOCKED | {"w"})
        for g in ".,~^+<>CM":
            self.assertTrue(walkable(g) and can_hold_item(g), g)
        self.assertEqual((len(N4), len(N8)), (4, 8))

    def test_glyph_find(self):
        self.assertEqual(glyph(ROWS, 1, 1), "<")
        self.assertEqual(glyph(ROWS, -1, 0), " ")
        self.assertEqual(glyph(ROWS, 0, 9), " ")
        self.assertEqual(find(ROWS, ">"), (3, 1))
        self.assertIsNone(find(ROWS, "C"))

    def test_bfs(self):
        prev = bfs(ROWS, (1, 1), walkable)
        self.assertEqual(list(prev), [(1, 1), (2, 1), (3, 1)])
        self.assertEqual(prev[3, 1], (2, 1))
        self.assertEqual(list(bfs(ROWS, (1, 1), walkable, closed={(2, 1)})), [(1, 1)])

    def test_anchor_cell(self):
        self.assertEqual(anchor_cell(ROWS, "entrance"), (1, 1))
        self.assertEqual(anchor_cell(["...", "..."], "entrance"), (0, 0))
        self.assertEqual(anchor_cell(ROWS, "center"), (2, 1))
        self.assertEqual(anchor_cell(ROWS, "corner"), (0, 0))
        with self.assertRaises(ValueError):
            anchor_cell(ROWS, "middle")


class TextTest(unittest.TestCase):
    def test_mc_id(self):
        self.assertEqual(mc_id("zombie"), "minecraft:zombie")
        self.assertEqual(mc_id("mymod:thing"), "mymod:thing")

    def test_snbt(self):
        self.assertEqual(snbt_str('a "b"\\\nc'), '"a \\"b\\"\\\\\\nc"')
        self.assertEqual(snbt_cmd("say it's"), "'say it\\'s'")

    def test_command_block(self):
        self.assertEqual(command_block("chain_command_block", "down", "say 'hi'", auto=True, conditional=True),
                         "minecraft:chain_command_block[facing=down,conditional=true]"
                         "{Command:'say \\'hi\\'',auto:1b,TrackOutput:0b}")
        self.assertEqual(command_block("command_block", "east", "say hi"),
                         "minecraft:command_block[facing=east]{Command:'say hi',TrackOutput:0b}")


if __name__ == "__main__":
    unittest.main()
