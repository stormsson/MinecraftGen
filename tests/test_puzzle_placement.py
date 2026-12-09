"""Step 6: puzzles as key sources in post-processing (postprocess/puzzles.py)."""
import random
import unittest
from pathlib import Path

import postprocess.registry  # noqa: F401  (registers the "puzzle" key source)
from mccommon.mapread import parse_rows, read_map
from mccommon.sidecar import validate_sidecar
from mcexport.datapack import export_model
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from postprocess.locks import KEY_SOURCES, place_locks
from postprocess.mapinfo import analyse
from postprocess.monsters import place_monsters
from postprocess.puzzles import CLEAR_START, CLEAR_START_ROOM, footprint, params_for, place_puzzle
from rules.locks import check_access
from rules.puzzles import TYPES
from tests.test_export import mapdata

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

# a small start room (too small for a key), then three rooms each closed by a door, then the exit
ROWS = parse_rows("""\
##############################################################
#####................#................#................#.....#
#...#................#................#................#.....#
#.<.+................+................+................+..>..#
#...#................#................#................#.....#
#####................#................#................#.....#
#####................#................#................#.....#
##############################################################
""")

# the only room on the start side is the start room
TINY = parse_rows("""\
##############
#......#.....#
#.<....+..>..#
#......#.....#
##############
""")

# a start room big enough for a puzzle, and nothing else before the door
START_ONLY = parse_rows("""\
##########################
#.................#......#
#.................#......#
#.<...............+...>..#
#.................#......#
#.................#......#
##########################
""")


def lock(color, puzzle=None, difficulty=None, **key):
    if puzzle:
        key["puzzle"] = puzzle
    if difficulty:
        key["difficulty"] = difficulty
    return {"id": f"{color}_door", "tool": "colored_lock", "color": color, "required": True,
            "key": {"spare": False, **key}}


def desc(*content):
    return {"schema_version": 1, "title": "T", "content": list(content)}


def doors(rows, markers):
    """The output grid: lock cells become doors."""
    out = [list(r) for r in rows]
    for m in markers:
        if m["kind"] == "lock":
            out[m["y"]][m["x"]] = "+"
    return ["".join(r) for r in out]


class ParamsTest(unittest.TestCase):
    def test_every_type_and_difficulty_is_valid(self):
        for kind in TYPES:
            for d in (1, 2, 3):
                for seed in range(20):
                    p = params_for(kind, d, random.Random(seed))
                    self.assertEqual(TYPES[kind].check(p), [], (kind, d, p))

    def test_difficulty_grows(self):
        r = random.Random(1)
        self.assertEqual([len(params_for("simon", d, r)["sequence"]) for d in (1, 2, 3)], [3, 4, 5])
        self.assertEqual(params_for("switchboard", 3, r)["formula"]["op"], "or")
        self.assertEqual(len(params_for("switchboard", 2, r)["formula"]["lanes"]), 3)
        lit = [sum(params_for("lights_out", d, random.Random(5))["start"]) for d in (1, 2, 3)]
        self.assertTrue(all(n < 9 for n in lit))

    def test_footprint(self):
        span, used, chests = footprint("switchboard", (5, 1), "n", {"formula": {"op": "and", "lanes": ["A", "!B", "C"]}})
        self.assertEqual(span, [(5, 1), (6, 1), (7, 1)])
        self.assertEqual(len(used), 9)                       # 3 more rows of 3
        span, used, chests = footprint("simon", (5, 1), "e", {"sequence": [0]})
        self.assertEqual(span, [(5, 1), (5, 2), (5, 3), (5, 4)])   # facing east, right is south
        self.assertEqual(chests[0][0], 4)                     # one cell out of the wall


class PlacementTest(unittest.TestCase):
    def place(self, d, rows=ROWS, seed=1):
        return place_locks(analyse(rows), d, [], random.Random(seed))

    def test_registered(self):
        self.assertIs(KEY_SOURCES["puzzle"], place_puzzle)

    def test_three_puzzles(self):
        d = desc(lock("red", "lights_out", 1), lock("blue", "simon", 2), lock("yellow", "switchboard", 3))
        for seed in (1, 2, 3):
            out, warn = self.place(d, seed=seed)
            pz = {m["type"]: m for m in out if m["kind"] == "puzzle"}
            self.assertEqual(set(pz), {"lights_out", "simon", "switchboard"}, (seed, warn))
            self.assertFalse([m for m in out if m["kind"] == "key"])
            self.assertEqual(check_access(doors(ROWS, out), out), [])
            self.assertEqual(validate_sidecar({"markers": out}), [])
            info = analyse(ROWS)
            cells = [tuple(c) for m in pz.values() for c in m["cells"]]
            self.assertEqual(len(cells), len(set(cells)))     # no two puzzles share a cell
            for c in cells:
                self.assertEqual(ROWS[c[1]][c[0]], ".")
                self.assertGreater(max(abs(c[0] - info.start[0]), abs(c[1] - info.start[1])), CLEAR_START)
            for m in pz.values():
                self.assertIn(m["chest"], m["cells"])
                self.assertEqual(m["source"], f"{m['color']}_door")
                self.assertEqual(TYPES[m["type"]].check(m["params"]), [])

    def test_seeded(self):
        d = desc(lock("red", "simon", 3))
        self.assertEqual(self.place(d, seed=7), self.place(d, seed=7))

    def test_no_room_gives_a_plain_key(self):
        out, warn = self.place(desc(lock("red", "switchboard", 3)), rows=TINY)
        self.assertEqual([m["kind"] for m in out if m["kind"] in ("key", "puzzle")], ["key"])
        self.assertTrue(any("no room fits a 'switchboard' puzzle" in w for w in warn), warn)

    def test_start_room_when_it_is_all_there_is(self):
        # the door shuts the start room: the puzzle goes there, CLEAR_START_ROOM from '<'
        for seed in (1, 2, 3):
            out, warn = self.place(desc(lock("red", "lights_out", 1)), rows=START_ONLY, seed=seed)
            pz = [m for m in out if m["kind"] == "puzzle"]
            self.assertEqual(len(pz), 1, warn)
            info = analyse(START_ONLY)
            for c in pz[0]["cells"]:
                self.assertEqual(info.zone.get(tuple(c)), info.zone[info.start])
                self.assertGreater(max(abs(c[0] - info.start[0]), abs(c[1] - info.start[1])), CLEAR_START_ROOM)
            self.assertEqual(check_access(doors(START_ONLY, out), out), [])

    def test_plain_keys_unchanged(self):
        out, warn = self.place(desc(lock("red")))
        self.assertEqual([m["kind"] for m in out if m["kind"] in ("key", "puzzle")], ["key"])

    def test_monsters_keep_away(self):
        out, _ = self.place(desc(lock("red", "switchboard", 2)))
        pz = next(m for m in out if m["kind"] == "puzzle")
        mons, _ = place_monsters(analyse(ROWS), {**desc(), "monsters": {"amount": "many", "mobs": ["zombie"]}},
                                 out, random.Random(1), {"safe_radius": 0, "spacing": 1})
        for m in mons:
            if m["kind"] == "monster":
                for c in pz["cells"]:
                    self.assertGreater(max(abs(m["x"] - c[0]), abs(m["y"] - c[1])), 5)


class ExampleMapTest(unittest.TestCase):
    """A real generated map: placement, access check, schema, and the rule builds every puzzle."""

    def test_roguey(self):
        m = read_map(EXAMPLES / "roguey_1.txt")
        d = desc(lock("red", "lights_out", 1), lock("blue", "simon", 2), lock("yellow", "switchboard", 3))
        out, warn = place_locks(analyse(m.rows, m.meta), d, list(m.meta.get("markers", [])), random.Random(1))
        self.assertEqual(sorted(x["type"] for x in out if x["kind"] == "puzzle"), ["lights_out", "simon", "switchboard"])
        rows = doors(m.rows, out)
        self.assertEqual(check_access(rows, out), [])
        self.assertEqual(validate_sidecar({"markers": out}), [])
        model = build_model(mapdata("\n".join(rows) + "\n"), merge_palette({"interior_height": 3}), "entrance", 2)
        exp = export_model(model, "r", options={"scale": 2, "rules": ["underground", "locks", "puzzles"]}, markers=out)
        self.assertEqual([w for w in exp.warnings if "puzzle" in w], [])
        self.assertEqual(sum(f.path.endswith("/tick") for f in exp.functions), 3)


if __name__ == "__main__":
    unittest.main()
