import random
import unittest

from mcexport.datapack import export_model
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from rules import RuleContext
from rules.puzzle_lights_out import LightsOut, neighbors, press_pattern, random_start, start_from_presses
from rules.puzzles import TYPES, Puzzles, check_marker
from tests.test_export import mapdata

# room with a 4-cell north wall; red door to the exit
LEVEL = """\
#########
#<......#
#.......#
#.......+>
#########
"""
START = [1, 0, 1, 0, 0, 0, 1, 0, 1]


def puzzle(**kw):
    return {"kind": "puzzle", "type": "lights_out", "color": "red", "x": 3, "y": 1, "wall": "n",
            "chest": [5, 2], "params": {"start": START}, **kw}


class LogicTest(unittest.TestCase):
    def test_registered(self):
        self.assertIsInstance(TYPES["lights_out"], LightsOut)

    def test_neighbors(self):
        self.assertEqual(sorted(neighbors(0)), [1, 3])
        self.assertEqual(sorted(neighbors(4)), [1, 3, 5, 7])
        self.assertEqual(sorted(neighbors(8)), [5, 7])

    def test_presses_undo(self):
        g = start_from_presses([0, 4])
        self.assertEqual(press_pattern(press_pattern(g, 4), 0), [1] * 9)

    def test_random_start(self):
        rng = random.Random(3)
        for k in (2, 3, 4):
            g = random_start(rng, k)
            self.assertEqual(len(g), 9)
            self.assertFalse(all(g))

    def test_check(self):
        self.assertEqual(check_marker(puzzle()), [])
        bad = [puzzle(params={}), puzzle(params={"start": [1] * 8}), puzzle(params={"start": [2] * 9})]
        for m in bad:
            self.assertTrue(any("9 values" in p for p in check_marker(m)), m)
        self.assertTrue(any("already solved" in p for p in check_marker(puzzle(params={"start": [1] * 9}))))


class BuildTest(unittest.TestCase):
    def model(self, markers):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=2)
        ctx = RuleContext("lv", "mcgen", (0, 0, 0), markers=markers, options={"scale": 2})
        Puzzles().transform(model, ctx)
        return model

    def test_build(self):
        model = self.model([puzzle()])
        self.assertEqual(model.warnings, [])
        bulbs = [b for b in model.objects.values() if "copper_bulb" in b]
        self.assertEqual(len(bulbs), 9)
        self.assertEqual(sum("lit=true" in b for b in bulbs), 4)
        self.assertEqual(sum("minecraft:stone_button" in b for b in model.fixups.values()), 9)
        self.assertEqual(sum("polished_blackstone_button" in b for b in model.fixups.values()), 1)
        self.assertEqual(sum("wall_sign" in b for b in model.fixups.values()), 1)
        note = model.notes["puzzles"][0]
        ctrl = next(p for p, b in model.objects.items() if "repeating_command_block" in b)
        ox, oz = note["data"]["out"]
        for i, b in enumerate(note["buttons"]):
            bulb = model.objects[ctrl[0] + b[0] - ox, ctrl[1] + b[1], ctrl[2] + b[2] - oz]
            self.assertIn(f"lit={'true' if START[i] else 'false'}", bulb)

    def test_no_room(self):
        # last cell before the east wall: the 3-wide panel runs into the corner
        model = self.model([puzzle(x=7, y=1)])
        self.assertTrue(any("needs" in w for w in model.warnings), model.warnings)

    def test_functions(self):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=2)
        exp = export_model(model, "lv", options={"scale": 2, "rules": ["puzzles"]}, markers=[puzzle()])
        funcs = {f.path: f.lines for f in exp.functions}
        pre = "lv/rules/puzzles/p0/"
        press4 = funcs[pre + "press_4"]
        self.assertEqual(sum(ln.startswith("execute store success score #lv.p0.tmp") for ln in press4), 4)
        self.assertEqual(len(press4), 4 * 5)
        self.assertEqual(sum(ln.startswith("execute store success") for ln in funcs[pre + "press_0"]), 2)
        self.assertTrue(all("powered=" in ln for ln in press4 if "setblock" in ln))
        tick = funcs[pre + "tick"]
        self.assertEqual(tick[-1].count("[lit=true]"), 9)
        self.assertTrue(tick[-1].endswith("run function mcgen:lv/rules/puzzles/p0/solved"))
        self.assertEqual(len(funcs[pre + "reset"]), 18)
        self.assertIn("scoreboard players reset #lv.p0.tmp mcgen", funcs["lv/rules/reset"])


if __name__ == "__main__":
    unittest.main()
