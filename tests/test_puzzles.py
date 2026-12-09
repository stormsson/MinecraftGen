import unittest

from mcexport.datapack import export_model
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from rules import RuleContext, collect_functions
from rules.locks import check_access
from rules.puzzles import TYPES, Built, Frame, Puzzles, PuzzleType, check_marker, make_frame
from tests.test_export import mapdata

# room with a north wall; red door to the exit
LEVEL = """\
#########
#<......#
#.......#
#.......+>
#########
"""


class Dummy(PuzzleType):
    """Two buttons on the wall, a reset button; pressing button 1 wins."""
    name = "dummy"

    def check(self, params):
        return [] if params.get("ok", True) else ["not ok"]

    def build(self, model, frame, params, place):
        if params.get("fail"):
            return "no room"
        b = [frame.at(r, 1, 1) for r in (0, 1)]
        for r in (0, 1):
            place(frame.at(r, 1, 0), "minecraft:stone")
        for p in b:
            place(p, f"minecraft:stone_button[face=wall,facing={frame.facing}]", last=True)
        reset = frame.at(2, 0, 1)
        place(frame.at(2, 0, 0), "minecraft:stone")
        place(reset, "minecraft:polished_blackstone_button[face=wall]", last=True)
        return Built(b, reset, {"n": 2})

    def scores(self, built):
        return ["x"]

    def press(self, p, i):
        return [p.solved_call] if i == 1 else ["say wrong"]


def setUpModule():
    TYPES["dummy"] = Dummy()


def tearDownModule():
    TYPES.pop("dummy", None)


def puzzle(**kw):
    return {"kind": "puzzle", "type": "dummy", "color": "red", "x": 3, "y": 1, "wall": "n",
            "chest": [5, 1], **kw}


class CheckTest(unittest.TestCase):
    def test_marker(self):
        self.assertEqual(check_marker(puzzle()), [])
        self.assertTrue(any("unknown type" in p for p in check_marker(puzzle(type="nope"))))
        self.assertTrue(any("color" in p for p in check_marker(puzzle(color="pink"))))
        self.assertTrue(any("wall" in p for p in check_marker(puzzle(wall="up"))))
        self.assertTrue(any("chest on the puzzle cell" in p for p in check_marker(puzzle(chest=[3, 1]))))
        self.assertTrue(any("not ok" in p for p in check_marker(puzzle(params={"ok": False}))))

    def test_puzzle_is_key_source(self):
        rows = mapdata(LEVEL).rows
        lock = {"kind": "lock", "x": 8, "y": 3, "color": "red"}
        self.assertEqual(check_access(rows, [lock, puzzle()]), [])
        self.assertIn("no key for the red lock", check_access(rows, [lock, puzzle(color="blue")]))


class FrameTest(unittest.TestCase):
    def test_walls(self):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=2)
        for wall, face, x, y in (("n", "south", 2, 1), ("w", "east", 1, 2)):
            m = puzzle(x=x, y=y, wall=wall)
            f = make_frame(model, m, 2)
            self.assertEqual(f.facing, face)
            self.assertEqual(model.roles.get(f.at(0)), "wall")
            self.assertEqual(model.roles.get(f.at(0, -1, 1)), "floor")   # floor in front of the panel
            self.assertNotEqual(model.roles.get(f.at(1, 0, 1)), "wall")  # 2nd column of the cell
        self.assertIsNone(make_frame(model, puzzle(wall="x"), 2))

    def test_left_column(self):
        f = Frame((0, 0, 0), (1, 0), (0, 1))
        self.assertEqual(f.at(2, 1, 1), (2, 1, 1))


class RuleTest(unittest.TestCase):
    def build(self, markers, scale=2):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=scale)
        ctx = RuleContext("lv", "mcgen", (0, 0, 0), markers=markers, options={"scale": scale})
        Puzzles().transform(model, ctx)
        return model

    def test_build(self):
        model = self.build([puzzle()])
        chests = [b for b in model.objects.values() if b.startswith("minecraft:chest")]
        self.assertEqual(len(chests), 1)
        self.assertIn('lock:{items:"minecraft:structure_void",components:{"minecraft:custom_data":'
                      '{mcgen_lock:"lv:p0"}}}', chests[0])
        self.assertIn('mcgen_key:"lv:red"', chests[0])
        self.assertIn("facing=south", chests[0])
        ctrl = [b for b in model.objects.values() if "repeating_command_block" in b]
        self.assertEqual(len(ctrl), 1)
        self.assertIn("execute if entity @a[distance=..16] run function mcgen:lv/rules/puzzles/p0/tick", ctrl[0])
        self.assertEqual(sum("minecraft:stone_button" in b for b in model.fixups.values()), 2)
        note = model.notes["puzzles"][0]
        self.assertEqual(len(note["buttons"]), 2)
        self.assertEqual(model.warnings, [])

    def test_bad_markers_warn(self):
        model = self.build([puzzle(color="pink"), puzzle(params={"fail": True})])
        self.assertTrue(any("color" in w for w in model.warnings))
        self.assertTrue(any("no room" in w for w in model.warnings))
        self.assertNotIn("puzzles", model.notes)
        model = self.build([puzzle(y=2)])   # no wall north of (3, 2)
        self.assertTrue(any("no wall on its n side" in w for w in model.warnings))
        model = self.build([puzzle(chest=[4, 1])])   # the reset button is on the chest's block
        self.assertTrue(any("chest or controller inside the panel" in w for w in model.warnings))

    def test_functions_and_export(self):
        model = build_model(mapdata(LEVEL), merge_palette(None), scale=2)
        opts = {"scale": 2, "rules": ["puzzles"]}
        exp = export_model(model, "lv", options=opts, markers=[puzzle()])
        funcs = {f.path: f.lines for f in exp.functions}
        tick = funcs["lv/rules/puzzles/p0/tick"]
        self.assertEqual(tick[0], "execute if score #lv.p0.done mcgen matches 1 run return 0")
        self.assertIn("function mcgen:lv/rules/puzzles/p0/init", tick[1])
        self.assertTrue(any("#minecraft:buttons[powered=true] unless score #lv.p0.b1 mcgen matches 1 "
                            "run function mcgen:lv/rules/puzzles/p0/press_1" in ln for ln in tick))
        self.assertTrue(any(ln.startswith("execute store success score #lv.p0.b0 mcgen if block") for ln in tick))
        self.assertTrue(any("run function mcgen:lv/rules/puzzles/p0/reset" in ln for ln in tick))
        self.assertEqual(funcs["lv/rules/puzzles/p0/press_1"], ["function mcgen:lv/rules/puzzles/p0/solved"])
        solved = funcs["lv/rules/puzzles/p0/solved"]
        self.assertEqual(solved[0], "scoreboard players set #lv.p0.done mcgen 1")
        self.assertTrue(solved[1].startswith("data remove block ~") and solved[1].endswith(" lock"))
        reset = funcs["lv/rules/reset"]
        for h in ("done", "init", "b0", "b1", "breset", "x"):
            self.assertIn(f"scoreboard players reset #lv.p{0}.{h} mcgen", reset)

    def test_relative_positions_survive_translation(self):
        """Functions use controller-relative positions: the same after the exporter moves the model."""
        model = self.build([puzzle()])
        moved = model.translated(37, -12, 5)
        def ctx(m):
            return RuleContext("lv", "mcgen", (0, 0, 0), model=m)
        self.assertEqual(collect_functions(["puzzles"], ctx(model)), collect_functions(["puzzles"], ctx(moved)))
        # the chest offset points at the chest
        ctrl = next(p for p, b in model.objects.items() if "repeating_command_block" in b)
        dx, dy, dz = model.notes["puzzles"][0]["chest"]
        self.assertTrue(model.objects[ctrl[0] + dx, ctrl[1] + dy, ctrl[2] + dz].startswith("minecraft:chest"))
        for b in model.notes["puzzles"][0]["buttons"]:
            p = (ctrl[0] + b[0], ctrl[1] + b[1], ctrl[2] + b[2])
            self.assertIn("stone_button", model.fixups[p])

    def test_no_markers(self):
        model = self.build([])
        self.assertEqual(collect_functions(["puzzles"], RuleContext("lv", "mcgen", (0, 0, 0), model=model)), {})


class FunctionsHookTest(unittest.TestCase):
    def test_bad_name(self):
        from rules import RULES, Rule

        class Bad(Rule):
            name = "bad"

            def functions(self, ctx):
                return {"Tick Now": ["say hi"]}

        RULES["bad"] = Bad
        try:
            with self.assertRaises(ValueError):
                collect_functions(["bad"], RuleContext("lv", "mcgen", (0, 0, 0)))
        finally:
            RULES.pop("bad")


if __name__ == "__main__":
    unittest.main()
