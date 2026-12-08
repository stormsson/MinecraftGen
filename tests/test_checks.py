import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from mccommon.mapread import parse_rows
from postprocess.checks import check_cells, check_level, check_walk, walk

# two rooms through a door; '>' in the right room, a closet behind a second door
ROWS = parse_rows("""\
#############
#.....#.....#
#.<...#.....#
#.....+...>.#
#.....#.....#
####+########
   #.#
   ###
""")
DOOR = {"kind": "lock", "x": 6, "y": 3, "color": "red"}
CLOSET = {"kind": "lock", "x": 4, "y": 5, "color": "blue"}


def key(x, y, color="red"):
    return {"kind": "key", "x": x, "y": y, "color": color}


class WalkTest(unittest.TestCase):
    def test_key_before_its_lock(self):
        self.assertEqual(check_walk(ROWS, [DOOR, key(1, 1)]), [])
        w = walk(ROWS, [DOOR, key(1, 1)])
        self.assertEqual(w.order, ["red"])
        self.assertIn((10, 3), w.seen)

    def test_key_behind_its_own_lock(self):
        problems = check_level(ROWS, [DOOR, key(8, 1)])
        self.assertIn("red key at (8, 1) cannot be reached", problems)   # check_access, the lock checker
        self.assertIn("exit '>' cannot be reached", problems)

    def test_chained_keys(self):
        # blue key in the start room opens the closet, red key in the closet opens the exit door
        self.assertEqual(check_walk(ROWS, [DOOR, CLOSET, key(1, 1, "blue"), key(4, 6)]), [])

    def test_puzzle_is_a_key_source(self):
        puzzle = {"kind": "puzzle", "type": "lights_out", "color": "red", "x": 1, "y": 4, "wall": "w",
                  "chest": [2, 4], "params": {}}
        w = walk(ROWS, [DOOR, puzzle])
        self.assertEqual(w.have, {"red"})
        self.assertIn((10, 3), w.seen)

    def test_book_and_required_reached(self):
        book = {"kind": "book", "id": "note", "x": 9, "y": 1, "pages": ["hi"]}
        mob = {"kind": "monster", "id": "guard", "x": 8, "y": 4, "mob": "minecraft:zombie"}
        problems = check_walk(ROWS, [DOOR, key(8, 2), book, mob], required=["guard", "missing"])
        self.assertTrue(any(p.startswith("book note") for p in problems))
        self.assertIn("required 'guard' at (8, 4) cannot be reached", problems)
        self.assertIn("required 'missing' was not placed", problems)


class CellTest(unittest.TestCase):
    def test_lock_and_key_cells(self):
        problems = check_level(ROWS, [{**DOOR, "x": 5}, key(0, 0)])
        self.assertTrue(any("not on a door cell" in p for p in problems))
        self.assertTrue(any("key at (0, 0)" in p for p in problems))

    def test_one_marker_per_cell_but_decor(self):
        chest = {"kind": "chest", "x": 3, "y": 1, "items": []}
        problems = check_cells(ROWS, [chest, {"kind": "book", "x": 3, "y": 1}])
        self.assertTrue(any(p.startswith("2 markers on (3, 1)") for p in problems))
        self.assertEqual(check_cells(ROWS, [chest, {"kind": "decor", "x": 3, "y": 1, "slot": "wall_mid"}]), [])

    def test_nothing_on_entrance_or_exit(self):
        problems = check_cells(ROWS, [{"kind": "chest", "x": 2, "y": 2}, {"kind": "exit", "x": 10, "y": 3}])
        self.assertEqual(problems, ["chest at (2, 2) stands on <"])
        self.assertTrue(check_cells(ROWS, [{"kind": "exit", "x": 9, "y": 3}]))

    def test_monster_distance_and_sign_lines(self):
        near = {"kind": "monster", "id": "m", "x": 3, "y": 2, "mob": "minecraft:zombie"}
        self.assertEqual(check_cells(ROWS, [near], {"safe_radius": 1}), [])
        self.assertTrue(check_cells(ROWS, [near], {"safe_radius": 5}))
        sign = {"kind": "sign", "x": 1, "y": 1, "lines": ["a", "b", "c", "d", "e"]}
        self.assertEqual(check_cells(ROWS, [sign], {}), ["sign at (1, 1) has 5 lines (max 4)"])

    def test_traps_are_checked(self):
        self.assertTrue(check_level(ROWS, [{"kind": "trap", "x": 3, "y": 3, "type": "dart_plate"}]))


class GateTest(unittest.TestCase):
    """postprocess fails after its retries; mcexport refuses to export unless --no-check."""

    def write(self, d: Path, markers: list[dict]) -> Path:
        (d / "level.txt").write_text("\n".join(ROWS) + "\n", encoding="utf-8")
        (d / "level.json").write_text(json.dumps({"markers": markers}), encoding="utf-8")
        (d / "config.json").write_text("{}", encoding="utf-8")
        return d / "level.txt"

    def test_mcexport_gate(self):
        from mcexport.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            path = self.write(d, [DOOR, key(8, 1)])
            args = [str(path), "--config", str(d / "config.json"), "--out", str(d / "pack")]
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                self.assertEqual(main(args), 1)
            self.assertIn("cannot be reached", err.getvalue())
            self.assertFalse((d / "pack").exists())
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args + ["--no-check"]), 0)
            self.assertTrue((d / "pack").exists())

    def test_postprocess_gives_up_with_the_problems(self):
        from postprocess.__main__ import CheckError, run
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            path = self.write(d, [DOOR, key(8, 1)])      # hand-placed and broken: no seed can fix it
            (d / "adv.yaml").write_text(json.dumps({"schema_version": 1, "title": "T"}), encoding="utf-8")
            with self.assertRaises(CheckError) as cm:
                run(path, d / "adv.yaml", seed=1)
            self.assertIn("exit '>' cannot be reached", cm.exception.problems)


if __name__ == "__main__":
    unittest.main()
