import contextlib
import io
import json
import random
import tempfile
import unittest
from pathlib import Path

from mccommon.mapread import parse_rows
from mccommon.sidecar import validate_sidecar
from postprocess import locks
from postprocess.__main__ import with_doors
from postprocess.checks import check_level, walk
from postprocess.locks import gates, place_locks
from postprocess.mapinfo import analyse
from postprocess.monsters import PlacementError

# no door, no passage: one open cave
CAVE = parse_rows("""\
############
#..........#
#..........#
#.<......>.#
#..........#
#..........#
############
""")

# a cave with no doors, whose exit sits in an alcove behind a 2-wide opening
ALCOVE = parse_rows("""\
####################
#.........#........#
#.........#........#
#..<......#........#
#..................#
#..................#
#.........#####..###
#.........#......>.#
#.........#........#
####################
""")


def lock(id_, color, **kw):
    return {"id": id_, "tool": "colored_lock", "color": color, "required": True, "key": {"spare": False}, **kw}


def desc(*content):
    return {"schema_version": 1, "title": "T", "content": list(content)}


ROWS = parse_rows("""\
##################################
#.........#.........#............#
#.........#.........#............#
#...<.....+.........+......>.....#
#.........#.........#............#
#.........#.........#............#
#.........#.........#............#
##################################
""")


class GatesTest(unittest.TestCase):
    def test_doors_that_cut_the_map(self):
        info = analyse(ROWS)
        self.assertEqual(gates(info), [((10, 3),), ((20, 3),)])

    def test_passage_cell_is_a_gate(self):
        rows = [r.replace("+", ".") if i == 3 else r for i, r in enumerate(ROWS)]
        rows[3] = rows[3][:20] + "." + rows[3][21:]
        info = analyse(rows)
        self.assertEqual(len(gates(info)), 2)

    def test_open_cave_has_none(self):
        self.assertEqual(gates(analyse(CAVE)), [])


class PlaceTest(unittest.TestCase):
    def place(self, d, markers=(), seed=1, rows=ROWS):
        return place_locks(analyse(rows), d, list(markers), random.Random(seed))

    def test_one_lock_key_on_the_start_side(self):
        out, warn = self.place(desc(lock("red_door", "red")))
        self.assertEqual(warn, [])
        lk = [m for m in out if m["kind"] == "lock"]
        key = [m for m in out if m["kind"] == "key"]
        self.assertEqual(len(key), 1)
        self.assertEqual(key[0]["color"], "red")
        self.assertLess(key[0]["x"], 10)                 # the start room
        self.assertTrue(lk)
        self.assertEqual(check_level(ROWS, out), [])

    def test_behind_orders_the_doors(self):
        for seed in range(5):
            out, _ = self.place(desc(lock("blue_door", "blue", behind="red_door"), lock("red_door", "red")), seed=seed)
            red = next(m for m in out if m["kind"] == "lock" and m["color"] == "red")
            blue = next(m for m in out if m["kind"] == "lock" and m["color"] == "blue")
            self.assertEqual((red["x"], blue["x"]), (10, 20))
            self.assertEqual(walk(ROWS, out).order, ["red", "blue"])
            self.assertEqual(check_level(ROWS, out), [])

    def test_key_behind_another_lock(self):
        d = desc(lock("red_door", "red"), lock("blue_door", "blue", behind="red_door",
                                               key={"spare": False, "behind": "red_door"}))
        out, _ = self.place(d)
        blue_key = next(m for m in out if m["kind"] == "key" and m["color"] == "blue")
        self.assertTrue(10 < blue_key["x"] < 20)
        self.assertEqual(check_level(ROWS, out), [])

    def test_spare_key(self):
        out, _ = self.place(desc(lock("red_door", "red", key={"spare": True})))
        self.assertEqual(sum(m["kind"] == "key" for m in out), 2)

    def test_hand_placed_lock_wins(self):
        hand = [{"kind": "lock", "x": 20, "y": 3, "color": "red"}, {"kind": "key", "x": 2, "y": 1, "color": "red"}]
        out, warn = self.place(desc(lock("red_door", "red")), hand)
        self.assertEqual(out, hand)
        self.assertIn("kept as placed by hand", warn[0])

    def test_required_lock_without_gate_fails(self):
        with self.assertRaisesRegex(PlacementError, "no closable enclosure"):
            self.place(desc(lock("red_door", "red")), rows=CAVE)
        out, warn = self.place(desc({**lock("red_door", "red"), "required": False}), rows=CAVE)
        self.assertEqual([m for m in out if m["kind"] in ("lock", "key")], [])
        self.assertTrue(warn)


    def test_exit_room_fallback(self):
        self.assertEqual(gates(analyse(ALCOVE)), [])                # no real chokepoint
        out, warn = self.place(desc(lock("red_door", "red")), rows=ALCOVE)
        lk = sorted((m["x"], m["y"]) for m in out if m["kind"] == "lock")
        self.assertEqual(lk, [(15, 6), (16, 6)])                    # the alcove's opening
        self.assertIn("closes the exit room", warn[0])
        key = next(m for m in out if m["kind"] == "key")
        self.assertLess(key["y"], 6)
        self.assertEqual(check_level(with_doors(ALCOVE, lk), out), [])

    def test_one_exit_room_fallback_per_map(self):
        with self.assertRaisesRegex(PlacementError, "blue lock"):
            self.place(desc(lock("red_door", "red"), lock("blue_door", "blue", behind="red_door")), rows=ALCOVE)
        # the second one optional: warned and skipped, the first takes the exit room
        out, warn = self.place(desc(lock("red_door", "red"),
                                    {**lock("blue_door", "blue", behind="red_door"), "required": False}),
                               rows=ALCOVE)
        self.assertEqual({m["color"] for m in out if m["kind"] == "lock"}, {"red"})
        self.assertTrue(any("closes the exit room" in w for w in warn))


class KeySourceTest(unittest.TestCase):
    """The puzzle extension point: a registered key source replaces the plain key."""

    def setUp(self):
        self.saved = locks.KEY_SOURCES.pop("puzzle", None)     # postprocess.puzzles registers the real one

    def tearDown(self):
        locks.KEY_SOURCES.pop("puzzle", None)
        if self.saved is not None:
            locks.KEY_SOURCES["puzzle"] = self.saved

    def test_registered_source_gives_a_puzzle_marker(self):
        seen = []

        def puzzle(req):
            seen.append(req)
            x, y = req.cells[0]
            return {"kind": "puzzle", "type": "lights_out", "color": req.color, "x": x, "y": y, "wall": "n",
                    "chest": [x + 1, y], "params": {"start": [1, 0, 1, 0, 0, 0, 1, 0, 1]},
                    "difficulty": req.source.get("difficulty", 1)}
        locks.register_key_source("puzzle", puzzle)
        out, warn = place_locks(analyse(ROWS), desc(lock("red_door", "red", key={"puzzle": "lights_out"})), [],
                                random.Random(1))
        self.assertEqual(len(seen), 1)
        self.assertEqual([m["kind"] for m in out if m["kind"] in ("key", "puzzle")], ["puzzle"])
        self.assertEqual(walk(ROWS, out).have, {"red"})
        self.assertEqual(validate_sidecar({"markers": out}), [])

    def test_unregistered_source_falls_back_to_a_key(self):
        out, warn = place_locks(analyse(ROWS), desc(lock("red_door", "red", key={"puzzle": "lights_out"})), [],
                                random.Random(1))
        self.assertEqual([m["kind"] for m in out if m["kind"] in ("key", "puzzle")], ["key"])
        self.assertTrue(any("no placer for key source 'puzzle'" in w for w in warn))


class PostprocessTest(unittest.TestCase):
    def test_passage_becomes_a_door_in_the_output_map(self):
        from postprocess.__main__ import main
        rows = list(ROWS)
        rows[3] = rows[3].replace("+", ".")           # no doors at all: both gates are passages
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "level.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
            (d / "adv.yaml").write_text(json.dumps(desc(lock("red_door", "red"))), encoding="utf-8")
            out = d / "out" / "level_adv.txt"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc = main([str(d / "level.txt"), str(d / "adv.yaml"), "--out", str(out), "--config", str(d / "x.json")])
            self.assertEqual(rc, 0)
            side = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
            added = side["postprocess"]["doors_added"]
            grid = out.read_text(encoding="utf-8").splitlines()
            for x, y in added:
                self.assertEqual(grid[y][x], "+")
            lks = [(m["x"], m["y"]) for m in side["markers"] if m["kind"] == "lock"]
            self.assertEqual(sorted(lks), sorted(map(tuple, added)))
            self.assertEqual(side["postprocess"]["required"], ["red_door"])
            self.assertEqual(check_level(grid, side["markers"], side["postprocess"]["required"]), [])

    def test_exit_room_fallback_on_generated_caves(self):
        from postprocess.__main__ import run
        d = desc(lock("red_door", "red"), {**lock("blue_door", "blue", behind="red_door"), "required": False})
        with tempfile.TemporaryDirectory() as tmp:
            adv = Path(tmp) / "adv.yaml"
            adv.write_text(json.dumps(d), encoding="utf-8")
            for name in ("forest_1", "basic_river_10"):              # no chokepoint on either
                with self.subTest(name), contextlib.redirect_stdout(io.StringIO()):
                    side, warn, _ = run(Path(f"examples/{name}.txt"), adv, 1)
                    self.assertTrue(any("closes the exit room" in w for w in warn))
                    lks = {(m["x"], m["y"]) for m in side["markers"] if m["kind"] == "lock"}
                    self.assertTrue(lks)
                    self.assertTrue(set(map(tuple, side["postprocess"]["doors_added"])) <= lks)


class DoorFacingTest(unittest.TestCase):
    """A row of door cells (an opening closed by the exit-room fallback) faces along the passage."""

    def test_row_of_doors(self):
        from mcexport.palette import merge_palette
        from mcexport.voxels import _door_facing
        from tests.test_export import mapdata
        pal = merge_palette(None)
        across = mapdata("\n".join(["#####", "#...#", "#+++#", "#...#", "#####"]))   # passage runs north-south
        self.assertEqual({_door_facing(across, pal, x, 2) for x in (1, 2, 3)}, {"south"})
        along = mapdata("\n".join(["#####", "#.+.#", "#.+.#", "#.+.#", "#####"]))    # passage runs east-west
        self.assertEqual({_door_facing(along, pal, 2, z) for z in (1, 2, 3)}, {"east"})
        single = mapdata("\n".join(["#####", "#.#.#", "#.+.#", "#.#.#", "#####"]))
        self.assertEqual(_door_facing(single, pal, 2, 2), "east")


if __name__ == "__main__":
    unittest.main()
