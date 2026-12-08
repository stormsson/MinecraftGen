import gzip
import struct
import unittest

from mcexport.mapread import parse_rows
from postprocess import dungeon_map
from postprocess.dungeon_map import SIZE, map_id, map_nbt, render, render_world
from rules.objects import chest_items

ROWS = parse_rows("""\
          
  #####   
  #<.+>   
  #####   
""")


def color(name, shade=2):
    return dungeon_map.BASE[name] * 4 + shade


class DungeonMapTest(unittest.TestCase):
    def test_render_crops_and_scales(self):
        px = render(ROWS)
        self.assertEqual(len(px), SIZE * SIZE)
        # grid without empty border: 5 x 3 cells -> 25 px per cell, centred
        w = SIZE // 5 * 5
        ox, oy = (SIZE - w) // 2, (SIZE - 3 * 25) // 2
        at = lambda cx, cy: px[ox + cx * 25 + 1 + (oy + cy * 25 + 1) * SIZE]  # noqa: E731
        self.assertEqual(at(0, 0), color("gray", 1))      # wall
        self.assertEqual(at(1, 1), color("emerald"))      # '<'
        self.assertEqual(at(2, 1), color("snow"))         # floor
        self.assertEqual(at(3, 1), color("wood"))         # door
        self.assertEqual(at(4, 1), color("gold"))         # '>'
        self.assertEqual(px[0], 0)                        # outside: transparent

    def test_locked_door_in_key_color(self):
        px = render(ROWS, [{"kind": "lock", "x": 5, "y": 2, "color": "red"}])
        self.assertIn(color("red"), px)

    def test_map_id_changes_with_plan(self):
        a, b = render(ROWS), render(ROWS, [{"kind": "lock", "x": 5, "y": 2, "color": "red"}])
        self.assertEqual(map_id("d", a), map_id("d", a))
        self.assertNotEqual(map_id("d", a), map_id("d", b))
        self.assertGreaterEqual(map_id("d", a), dungeon_map.FIRST_ID)

    def test_nbt_file(self):
        colors = render(ROWS)
        raw = gzip.decompress(map_nbt(colors))
        self.assertEqual(raw[:3], b"\x0a\x00\x00")          # unnamed root compound
        self.assertIn(b"\x0a\x00\x04data", raw)
        i = raw.index(b"\x07\x00\x06colors") + 9
        self.assertEqual(struct.unpack(">i", raw[i:i + 4])[0], SIZE * SIZE)
        self.assertEqual(raw[i + 4:i + 4 + SIZE * SIZE], colors)
        self.assertIn(b"\x01\x00\x06locked\x01", raw)
        self.assertTrue(raw.endswith(b"DataVersion" + struct.pack(">i", dungeon_map.DATA_VERSION) + b"\x00"))

    def test_render_world_on_real_blocks(self):
        # '<' is cell (3, 2); its north-west block is at world (1000, -500); 2 blocks per cell
        px, scale, cx, cz = render_world(ROWS, [], 2, (3, 2), (1000, -500))
        self.assertEqual(scale, 0)
        at = lambda wx, wz: px[(wx - cx + SIZE // 2) + (wz - cz + SIZE // 2) * SIZE]  # noqa: E731
        for dx in (0, 1):
            for dz in (0, 1):
                self.assertEqual(at(1000 + dx, -500 + dz), color("emerald"))   # the 2x2 '<' cell
        self.assertEqual(at(1002, -500), color("snow"))                         # next cell east
        self.assertEqual(at(1006, -500), color("gold"))                         # '>' 3 cells east
        self.assertEqual(at(998, -500), color("gray", 1))                       # wall west
        # centre on the dungeon: walls span x 998..1007, z -502..-497
        self.assertEqual((cx, cz), (1003, -499))

    def test_render_world_zooms_out(self):
        rows = ["<" + "." * 78 + ">"]                     # 80 cells = 160 blocks: too wide for scale 0
        px, scale, cx, cz = render_world(rows, [], 2, (0, 0), (0, 0))
        self.assertEqual(scale, 1)
        self.assertEqual(cx % 2, 0)
        self.assertEqual(px[(0 - cx) // 2 + SIZE // 2 + (0 - cz) // 2 * SIZE + SIZE // 2 * SIZE], color("emerald"))

    def test_tracking_nbt(self):
        raw = gzip.decompress(map_nbt(bytes(SIZE * SIZE), 1, (1003, -499), True))
        self.assertIn(b"\x01\x00\x10trackingPosition\x01", raw)
        self.assertIn(b"\x01\x00\x05scale\x01", raw)
        self.assertIn(b"\x03\x00\x07xCenter" + struct.pack(">i", 1003), raw)
        self.assertIn(b"\x03\x00\x07zCenter" + struct.pack(">i", -499), raw)

    def test_chest_item_with_components(self):
        s = chest_items([{"item": "minecraft:filled_map", "count": 1,
                          "components": {"minecraft:map_id": 123456, "minecraft:item_name": "Dungeon map"}}])
        self.assertEqual(s, '{Slot:0b,id:"minecraft:filled_map",count:1,components:'
                            '{"minecraft:map_id":123456,"minecraft:item_name":"Dungeon map"}}')


if __name__ == "__main__":
    unittest.main()
