import random
import unittest
from pathlib import Path

from mcexport.datapack import export_model
from mcexport.mapread import read_map
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from rules import RuleContext
from rules.puzzle_simon import random_sequence
from rules.puzzle_switchboard import layout, lit, parse_formula, solutions
from rules.puzzles import TYPES, Puzzles, check_marker

FIXTURE = Path(__file__).parent / "fixtures" / "puzzle_rooms.txt"


def export(edit=None):
    """The fixture: (model after the puzzles rule, export, functions by path)."""
    m = read_map(FIXTURE)
    markers = [dict(x) for x in m.meta["markers"]]
    if edit:
        edit(markers)
    pal = merge_palette({"interior_height": 3})
    model = build_model(m, pal, "entrance", 2)
    Puzzles().transform(model, RuleContext("pr", "mcgen", (0, 0, 0), markers=markers, options={"scale": 2}))
    exp = export_model(build_model(m, pal, "entrance", 2), "pr",
                       options={"scale": 2, "rules": ["locks", "puzzles"]}, markers=markers)
    return model, exp, {f.path: f.lines for f in exp.functions}


def marker(type_, params):
    return {"kind": "puzzle", "type": type_, "color": "red", "x": 2, "y": 1, "wall": "n",
            "chest": [8, 2], "params": params}


class SimonTest(unittest.TestCase):
    def test_check(self):
        self.assertEqual(check_marker(marker("simon", {"sequence": [0, 1, 2]})), [])
        for bad in ({}, {"sequence": []}, {"sequence": [4]}, {"sequence": [0] * 9},
                    {"sequence": [0, 1], "step": 3}):
            self.assertTrue(check_marker(marker("simon", bad)), bad)

    def test_random_sequence(self):
        s = random_sequence(random.Random(1), 5, no_repeat=True)
        self.assertEqual(len(s), 5)
        self.assertTrue(all(a != b for a, b in zip(s, s[1:])))

    def test_build_and_functions(self):
        model, exp, funcs = export()
        self.assertEqual(exp.warnings, [])
        self.assertIn("simon", TYPES)
        pads = [b for b in model.objects.values() if b.endswith("_concrete")]
        self.assertEqual(len(pads), 4)
        pre = "pr/rules/puzzles/p0/"
        init = funcs[pre + "init"]
        for k, v in enumerate([0, 2, 1, 3]):
            self.assertIn(f"scoreboard players set #pr.p0.s{k} mcgen {v}", init)
        press = funcs[pre + "press_2"]
        self.assertEqual(press[0], "execute unless score #pr.p0.state mcgen matches 2 run return 0")
        self.assertTrue(any("matches 2 run return run function mcgen:pr/rules/puzzles/p0/good" in ln for ln in press))
        self.assertTrue(funcs[pre + "good"][-1].startswith("scoreboard players set #pr.p0.state mcgen 1"))
        self.assertTrue(any("solved" in ln for ln in funcs[pre + "good"]))
        self.assertEqual(len(funcs[pre + "off"]), 4)
        self.assertTrue(any("reset" in ln for ln in funcs[pre + "tick"]))     # start button


class SwitchboardTest(unittest.TestCase):
    def test_formula(self):
        g = parse_formula({"op": "and", "lanes": ["A", "!B", "C"]})
        self.assertEqual(solutions(g), [{"A": True, "B": False, "C": True}])
        g = parse_formula({"op": "or", "groups": [["A", "!B"], ["!C", "D"]]})
        self.assertEqual(lit(g, {"A": True, "B": False, "C": True, "D": False}), [True, False])
        for bad in ({"op": "xor"}, {"op": "and", "lanes": ["A"]}, {"op": "and", "lanes": ["A", "A"]},
                    {"op": "and", "lanes": ["A", "E"]}):
            self.assertIsInstance(parse_formula(bad), str, bad)

    def test_check(self):
        ok = marker("switchboard", {"formula": {"op": "and", "lanes": ["A", "!B"]}})
        self.assertEqual(check_marker(ok), [])
        on = marker("switchboard", {"formula": {"op": "and", "lanes": ["A", "B"]}})
        self.assertTrue(any("all levers ON" in p for p in check_marker(on)))
        off = marker("switchboard", {"formula": {"op": "and", "lanes": ["!A", "!B"]}})
        self.assertTrue(any("all levers OFF" in p for p in check_marker(off)))

    def test_layout_settled(self):
        """Placed state = all levers OFF: torches and dust power agree with the logic."""
        g = parse_formula({"op": "and", "lanes": ["A", "!B", "C"]})
        L = layout(g)
        self.assertTrue(L[0, 1, 0][2]["lit"])                 # A normal, unpowered: torch lit
        self.assertFalse(L[2, 1, 0][2]["lit"])                # B inverted, powered: torch off
        self.assertEqual(L[2, 0, 1][2]["power"], 15)          # dust after the inverting torch
        self.assertEqual(L[0, 0, 1][2]["power"], 0)
        self.assertFalse(L[1, 0, -3][2]["lit"])               # lamp off
        self.assertEqual({p for p, v in L.items() if v[0] == "stone" and p[2] == -1}, {(1, 0, -1), (2, 0, -1), (3, 0, -1)})

    def test_build_and_functions(self):
        model, exp, funcs = export()
        levers = [b for b in model.fixups.values() if b.startswith("minecraft:lever")]
        self.assertEqual(len(levers), 7)
        self.assertTrue(all("powered=false" in b for b in levers))
        self.assertEqual(sum(b.startswith("minecraft:redstone_lamp") for b in model.objects.values()), 3)
        tick = funcs["pr/rules/puzzles/p2/tick"]
        self.assertEqual(sum("redstone_lamp[lit=true]" in ln for ln in tick), 2)   # OR: two lamps
        self.assertIn("scoreboard players set #pr.p1.wait mcgen 40", funcs["pr/rules/puzzles/p1/init"])

    def test_no_room(self):
        def edit(markers):
            next(x for x in markers if x.get("type") == "switchboard")["x"] = 16   # 5 wide: into the east wall
        model, _, _ = export(edit)
        self.assertTrue(any("puzzle at (16, 1): needs" in w for w in model.warnings), model.warnings)


if __name__ == "__main__":
    unittest.main()
