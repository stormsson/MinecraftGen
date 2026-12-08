import unittest

from mcexport.datapack import export_model
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from rules import RuleContext
from rules.locks import COLORS, TOOL, Locks, check_access
from tests.test_export import mapdata

# '+' at (6, 2) leads to '>' through a corridor; key cells inside and outside
LEVEL = """\
#########
#<.....##
#......+>
#########
"""
RED_LOCK = {"kind": "lock", "x": 7, "y": 2, "color": "red"}
RED_KEY = {"kind": "key", "x": 3, "y": 1, "color": "red"}

# two rooms behind each other: blue key behind the red door
CHAIN = """\
###########
#<..+..+.>#
###########
"""


class AccessTest(unittest.TestCase):
    def rows(self, text):
        return mapdata(text).rows

    def test_solvable(self):
        self.assertEqual(check_access(self.rows(LEVEL), [RED_LOCK, RED_KEY]), [])

    def test_missing_key(self):
        self.assertIn("no key for the red lock", check_access(self.rows(LEVEL), [RED_LOCK]))

    def test_key_behind_own_door(self):
        key = {"kind": "key", "x": 8, "y": 2, "color": "red"}
        probs = check_access(self.rows(LEVEL), [RED_LOCK, key])
        self.assertTrue(any("cannot be reached" in p for p in probs))
        self.assertIn("exit '>' cannot be reached", probs)

    def test_chain_order(self):
        rows = self.rows(CHAIN)
        markers = [{"kind": "lock", "x": 4, "y": 1, "color": "red"},
                   {"kind": "lock", "x": 7, "y": 1, "color": "blue"},
                   {"kind": "key", "x": 2, "y": 1, "color": "red"},
                   {"kind": "key", "x": 5, "y": 1, "color": "blue"}]
        self.assertEqual(check_access(rows, markers), [])
        markers[2], markers[3] = ({**markers[2], "x": 5}, {**markers[3], "x": 2})  # red key behind red door
        self.assertIn("red key at (5, 1) cannot be reached", check_access(rows, markers))

    def test_deep_water(self):
        rows = self.rows("##########\n#<..www.>#\n##########\n")
        key = {"kind": "key", "x": 7, "y": 1, "color": "red"}
        self.assertEqual(check_access(rows, [key]), [])     # swim across to the key and the exit
        probs = check_access(rows, [{**key, "x": 5}])
        self.assertIn("red key at (5, 1) is not on a floor cell", probs)   # no key on deep water

    def test_bad_markers(self):
        probs = check_access(self.rows(LEVEL), [{**RED_LOCK, "x": 2, "color": "pink"}, {**RED_KEY, "x": 0}])
        self.assertTrue(any("unknown color 'pink'" in p for p in probs))
        self.assertTrue(any("not on a door cell" in p for p in probs))
        self.assertTrue(any("not on a floor cell" in p for p in probs))

    def test_tool_contract(self):
        self.assertEqual(TOOL["max_per_level"], 4)
        self.assertEqual(TOOL["params"]["color"], list(COLORS))


class LocksRuleTest(unittest.TestCase):
    def model(self, markers, scale=1, **opts):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=scale)
        ctx = RuleContext("lv", "mcgen", (0, 0, 0), markers=markers, options={"scale": scale, **opts})
        Locks().transform(model, ctx)
        return model

    def test_no_markers_no_change(self):
        plain = build_model(mapdata(LEVEL), merge_palette(None))
        self.assertEqual(self.model([]).shell, plain.shell)

    def test_door_key_and_blocks(self):
        m = self.model([RED_LOCK, RED_KEY])
        # anchor '<' at (1, 1): door (7, 2) -> (6, 0, 1)
        self.assertTrue(m.doors[6, 0, 1].startswith("minecraft:iron_door[facing=east"))
        self.assertIn("half=upper", m.doors[6, 1, 1])
        self.assertEqual(m.shell[6, -1, 1], "minecraft:red_concrete")   # floor under the door
        self.assertEqual(m.shell[6, 2, 1], "minecraft:red_concrete")    # lintel
        self.assertEqual(m.shell[6, 0, 0], "minecraft:red_concrete")    # side post
        cb = m.objects[6, -2, 1]
        self.assertTrue(cb.startswith("minecraft:repeating_command_block[facing=down]"))
        self.assertIn('if items entity @s container.* *[minecraft:custom_data~{mcgen_key:"lv:red"}]', cb)
        self.assertIn("run fill ~ ~2 ~ ~ ~3 ~ minecraft:air replace minecraft:iron_door", cb)
        self.assertIn("TrackOutput:0b", cb)
        self.assertNotIn("'", cb[cb.index("Command:'") + 9:cb.rindex("'")])  # quoting stays valid
        self.assertIn("conditional=true", m.objects[6, -3, 1])
        self.assertIn("playsound", m.objects[6, -3, 1])
        chest = m.objects[2, 0, 0]   # key (3, 1) -> (2, 0, 0), on the floor
        self.assertIn('mcgen_key:"lv:red"', chest)
        self.assertIn('"minecraft:item_name":{text:"Red key",color:"red"}', chest)
        self.assertNotIn((2, 0, 0), m.shell)

    def test_json_text(self):
        chest = self.model([RED_LOCK, RED_KEY], locks_text="json").objects[2, 0, 0]
        self.assertIn('"minecraft:item_name":\'{"text":"Red key","color":"red"}\'', chest)

    def test_double_door(self):
        m = self.model([RED_LOCK, RED_KEY], scale=2)
        irons = [p for p, b in m.doors.items() if b.startswith("minecraft:iron_door") and "lower" in b]
        self.assertEqual(len(irons), 2)
        cbs = [b for b in m.objects.values() if "repeating_command_block" in b]
        self.assertEqual(len(cbs), 1)
        self.assertIn("run fill ~ ~2 ~ ~ ~3 ~1 minecraft:air", cbs[0])  # both leaves, along Z

    def test_warnings(self):
        m = self.model([{**RED_LOCK, "x": 2}, {**RED_KEY, "color": "blue"}])
        self.assertTrue(any("not on a door" in w for w in m.warnings))
        self.assertTrue(any("blue key has no lock" in w for w in m.warnings))
        m = self.model([{**RED_LOCK, "color": c} for c in ("red", "blue", "yellow", "green", "pink")])
        self.assertTrue(any("invalid" in w for w in m.warnings))

    def test_exporter_with_other_rules(self):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=2)
        exp = export_model(model, "lv", options={"rules": ["underground", "materials", "locks", "start_teleport"]},
                           markers=[RED_LOCK, RED_KEY])
        parts = [ln for f in exp.functions if "/part_" in f.path for ln in f.lines]
        self.assertTrue(any("repeating_command_block" in ln for ln in parts))
        self.assertTrue(any("minecraft:iron_door" in ln for ln in parts))
        self.assertFalse(any("minecraft:oak_door" in ln for ln in parts))
        self.assertTrue(any("red_concrete" in ln for ln in parts))


if __name__ == "__main__":
    unittest.main()
