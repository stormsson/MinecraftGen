import json
import unittest
from pathlib import Path

from mcexport.datapack import export_model
from mcexport.mapread import read_map
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from rules import RuleContext
from rules.traps import TOOL, TYPES, Traps, check_traps
from tests.test_export import mapdata

# corridor along X, '<' at (1, 1)
LEVEL = """\
###########
#<...^...>#
###########
"""
TEST_MAP = Path(__file__).parent / "fixtures" / "trap_test.txt"


def trap(t, **kw):
    return {"kind": "trap", "x": 5, "y": 1, "type": t, **kw}


class CheckTest(unittest.TestCase):
    rows = mapdata(LEVEL).rows

    def test_ok(self):
        for t in ("dart_plate", "tripwire", "sculk", "powder_snow", "potion"):
            self.assertEqual(check_traps(self.rows, [trap(t)]), [], t)
        self.assertEqual(check_traps(self.rows, [trap("checkpoint", target=[2, 1])]), [])

    def test_problems(self):
        self.assertTrue(any("unknown type" in p for p in check_traps(self.rows, [trap("pit")])))
        self.assertTrue(any("not on a '^'" in p for p in check_traps(self.rows, [{**trap("sculk"), "x": 4}])))
        self.assertTrue(any("too close" in p for p in check_traps(self.rows, [{**trap("sculk"), "x": 2}])))
        self.assertTrue(any("target" in p for p in check_traps(self.rows, [trap("checkpoint", target=[0, 0])])))
        self.assertTrue(any("ammo" in p for p in check_traps(self.rows, [trap("dart_plate", ammo="snowball")])))
        room = mapdata("#####\n#<..#\n#...#\n#..^#\n#..>#\n#####\n").rows
        probs = check_traps(room, [{"kind": "trap", "x": 3, "y": 3, "type": "tripwire"}])
        self.assertTrue(any("opposite" in p for p in probs))

    def test_deep_water(self):
        rows = mapdata("############\n#<.ww.^...>#\n############\n").rows
        self.assertEqual(check_traps(rows, [{**trap("sculk"), "x": 6}]), [])   # '>' reached by swimming
        probs = check_traps(rows, [{**trap("checkpoint", target=[3, 1]), "x": 6}])
        self.assertEqual(probs, ["checkpoint trap at (6, 1): target [3, 1] is not a walkable cell"])  # not deep water

    def test_tool(self):
        self.assertEqual(TOOL["params"]["type"], list(TYPES))


class RuleTest(unittest.TestCase):
    def model(self, markers, scale=1):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=scale)
        Traps().transform(model, RuleContext("lv", "mcgen", (0, 0, 0), markers=markers, options={"scale": scale}))
        return model

    def test_dart_scale1_warns(self):
        m = self.model([trap("dart_plate", ammo="wind_charge")])
        self.assertTrue(any("at least 2 blocks" in w for w in m.warnings))
        self.assertFalse(any("dispenser" in b for b in m.objects.values()))

    def test_dart_scale2(self):
        m = self.model([trap("dart_plate", ammo="arrow")], scale=2)
        # cell (5, 1) -> x 8..9, z 0..1; floor y -1, head y 1; walls at z -1/-2 and 2/3
        plates = sorted(p for p, b in m.fixups.items() if "pressure_plate" in b)
        self.assertEqual(plates, [(8, 0, 0), (8, 0, 1), (9, 0, 0), (9, 0, 1)])
        self.assertTrue(m.objects[8, 1, 2].startswith("minecraft:dispenser[facing=north]"))
        self.assertTrue(m.objects[8, 1, -1].startswith("minecraft:dispenser[facing=south]"))
        self.assertIn('id:"minecraft:arrow",count:64', m.objects[8, 1, 2])
        self.assertFalse(any("dispenser" in m.objects.get((x, 0, z), "") for x in (8, 9) for z in (-1, 2)))
        # plate (8, 0) fires the south dispenser: redstone block behind it at (8, 1, 3), then the wall back
        on, off = m.objects[8, -1, 0], m.objects[8, -2, 0]
        self.assertIn("setblock ~0 ~2 ~3 minecraft:redstone_block", on)
        self.assertIn("setblock ~0 ~3 ~3 minecraft:", off)
        self.assertNotIn("redstone_block", off)
        self.assertIn("auto:1b", off)

    def test_tripwire(self):
        for scale in (1, 2):
            m = self.model([trap("tripwire", ammo="arrow")], scale=scale)
            hooks = sorted(b for b in m.objects.values() if "tripwire_hook" in b)
            self.assertEqual(hooks, ["minecraft:tripwire_hook[facing=north,attached=true]",
                                     "minecraft:tripwire_hook[facing=south,attached=true]"])
            self.assertEqual(sum("dispenser" in b for b in m.objects.values()), 2)
            self.assertEqual(sum(b.startswith("minecraft:tripwire[") for b in m.fixups.values()), scale)

    def test_checkpoint(self):
        m = self.model([trap("checkpoint", target=[2, 1])])
        self.assertIn("title @a[distance=..2] title", m.objects[4, -1, 0])
        # chain block at (4, -2, 0) centre (4.5, -1.5, 0.5) -> target cell (1, 0) feet centre (1.5, 0, 0.5)
        self.assertIn("tp @a[distance=..3] ~-3 ~1.5 ~0", m.objects[4, -2, 0])
        self.assertIn("auto:1b", m.objects[4, -2, 0])
        self.assertIn("pressure_plate", m.fixups[4, 0, 0])

    def test_sculk_and_snow(self):
        m = self.model([trap("sculk")])
        self.assertEqual(m.objects[4, 0, -1], "minecraft:sculk_sensor")
        self.assertIn("effect give @a[distance=..4] minecraft:darkness", m.objects[4, 0, -2])
        m = self.model([trap("powder_snow")])
        self.assertEqual(m.objects[4, -1, 0], "minecraft:powder_snow")

    def test_default_and_unknown(self):
        m = self.model([{"kind": "trap", "x": 5, "y": 1}, trap("pit")], scale=2)
        self.assertTrue(any("wind_charge" in b for b in m.objects.values()))
        self.assertTrue(any("unknown type 'pit'" in w for w in m.warnings))

    def test_test_map(self):
        md = read_map(TEST_MAP)
        markers = json.loads(TEST_MAP.with_suffix(".json").read_text())["markers"]
        self.assertEqual(check_traps(md.rows, markers), [])
        model = build_model(md, merge_palette(None), scale=2)
        exp = export_model(model, "trap_test", options={"rules": ["materials", "start_teleport", "traps"]},
                           markers=markers)
        self.assertEqual(exp.warnings, [])
        lines = [ln for f in exp.functions if "/part_" in f.path for ln in f.lines]
        text = "\n".join(lines)
        for word in ("dispenser[facing=", "tripwire_hook", "tripwire[attached=true", "sculk_sensor",
                     "powder_snow", "chain_command_block", "splash_potion"):
            self.assertIn(word, text)
        # plates come after every dispenser
        last_disp = max(i for i, ln in enumerate(lines) if "dispenser" in ln)
        first_plate = min(i for i, ln in enumerate(lines) if "pressure_plate" in ln)
        self.assertLess(last_disp, first_plate)


if __name__ == "__main__":
    unittest.main()
