"""The sidecar JSON schema (mccommon/schema/sidecar.schema.json): real sidecars pass, bad markers
do not, postprocess validates before writing, mcexport after reading (and works without jsonschema)."""
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mccommon.sidecar import SIDECAR_VERSION, jsonschema_available, load_schema, validate_sidecar
from rules import locks, traps

ROOT = Path(__file__).resolve().parent.parent
SIDECARS = sorted([*ROOT.glob("examples/*.json"), *ROOT.glob("examples/adventures/*.json"),
                   *ROOT.glob("tests/fixtures/*.json")])

# the agreed contract with the puzzle rule (rules/puzzles.py)
PUZZLE = {"kind": "puzzle", "type": "lights_out", "color": "red", "x": 12, "y": 4, "wall": "n",
          "chest": [13, 4], "params": {"start": [1, 0, 1, 0, 0, 0, 1, 0, 1]}}
LOCK_LEVEL = "#####\n#<.+>\n#####\n"


def sidecar(*markers: dict) -> dict:
    return {"generator": "handmade", "seed": 0, "markers": list(markers)}


@unittest.skipUnless(jsonschema_available(), "jsonschema not installed")
class SchemaTest(unittest.TestCase):
    def assertValid(self, data: dict):
        self.assertEqual(validate_sidecar(data), [])

    def assertInvalid(self, data: dict, *words: str) -> list[str]:
        problems = validate_sidecar(data)
        self.assertTrue(problems, "expected problems")
        for w in words:
            self.assertTrue(any(w in p for p in problems), f"{w!r} not in {problems}")
        return problems

    def test_example_and_fixture_sidecars_validate(self):
        self.assertGreaterEqual(len(SIDECARS), 7)
        for path in SIDECARS:
            with self.subTest(path=path.name):
                self.assertValid(json.loads(path.read_text(encoding="utf-8-sig")))

    def test_postprocess_output_validates(self):
        from postprocess.__main__ import main
        for adventure in ("golden_carrot", "prova_del_guerriero"):
            with self.subTest(adventure=adventure), tempfile.TemporaryDirectory() as d:
                out = Path(d) / "out.txt"
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    rc = main([str(ROOT / "examples/basic_prefabs_4.txt"),
                               str(ROOT / f"examples/adventures/{adventure}.yaml"), "--seed", "3",
                               "--out", str(out), "--config", str(Path(d) / "none.json")])
                self.assertEqual(rc, 0)
                data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
                self.assertEqual(data["sidecar_version"], SIDECAR_VERSION)
                self.assertEqual(next(iter(data)), "sidecar_version")
                kinds = {m["kind"] for m in data["markers"]}
                self.assertTrue({"book", "chest", "monster", "decor", "exit"} <= kinds, kinds)
                self.assertValid(data)

    def test_postprocess_refuses_an_invalid_sidecar(self):
        from postprocess.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "level.txt").write_text(LOCK_LEVEL, encoding="utf-8")
            (d / "level.json").write_text(json.dumps(sidecar({"kind": "lock", "x": 3, "y": 1})), encoding="utf-8")
            (d / "adv.yaml").write_text(json.dumps({"schema_version": 1, "title": "T"}), encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                rc = main([str(d / "level.txt"), str(d / "adv.yaml"), "--out", str(d / "out" / "o.txt"),
                           "--config", str(d / "none.json")])
            self.assertEqual(rc, 1)
            self.assertIn("'color' is a required property", err.getvalue())
            self.assertFalse((d / "out").exists())

    def test_every_marker_kind_validates(self):
        self.assertValid(sidecar(
            {"glyph": "C", "kind": "chest", "x": 1, "y": 1, "prefab": None},
            {"glyph": "M", "kind": "mob", "x": 1, "y": 2, "prefab": "den"},
            {"glyph": "B", "kind": "boss", "x": 1, "y": 3, "prefab": "arena"},
            {"glyph": "A", "kind": "altar", "x": 1, "y": 4, "prefab": None},
            {"glyph": "F", "kind": "fountain", "x": 1, "y": 5, "prefab": None},
            {"glyph": "M", "kind": "monster", "x": 2, "y": 1, "prefab": "den", "id": "m1", "source": "m1",
             "mob": "minecraft:spider", "count": 2, "name": "Bone guard"},
            {"kind": "lock", "x": 3, "y": 1, "color": "red"},
            {"kind": "key", "x": 3, "y": 2, "color": "red"},
            {"kind": "trap", "x": 4, "y": 1},
            {"kind": "trap", "x": 4, "y": 2, "type": "checkpoint", "target": [4, 1]},
            {"kind": "book", "x": 5, "y": 1, "in": "lectern", "wall": "n", "title": "T", "author": "A", "pages": ["p"]},
            {"kind": "chest", "id": "kit", "source": "start.kit", "x": 5, "y": 2, "wall": "s", "refill": "death",
             "items": [{"item": "minecraft:filled_map", "count": 1, "components": {"minecraft:map_id": 3}}]},
            {"kind": "chest", "x": 5, "y": 3, "wall": "e", "container": "barrel", "name": "Box",
             "items": [{"item": "minecraft:stick", "count": 8}]},
            {"kind": "furnace", "x": 6, "y": 1, "wall": "w", "fuel": {"item": "minecraft:coal", "count": 8}},
            {"kind": "crafting_table", "x": 6, "y": 2, "wall": "n"},
            {"kind": "decor", "x": 7, "y": 1, "item": "lantern", "block": "minecraft:lantern[hanging=true]",
             "slot": "ceiling", "height": 1, "room": "hall"},
            {"kind": "exit", "id": "exit", "source": "exit", "x": 8, "y": 1, "title": "Victory!",
             "subtitle": "You found the exit!", "lines": ["The end."]},
            PUZZLE,
        ))

    def test_puzzle_markers(self):
        self.assertValid(sidecar(PUZZLE))
        self.assertValid(sidecar({**PUZZLE, "type": "switchboard", "difficulty": 2,
                                  "params": {"formula": {"op": "and", "lanes": ["A", "!B"]}}}))
        no_chest = {k: v for k, v in PUZZLE.items() if k != "chest"}
        self.assertInvalid(sidecar(no_chest), "'chest' is a required property", "markers/0 (puzzle at 12, 4)")
        self.assertInvalid(sidecar({**PUZZLE, "color": "purple"}), "markers/0/color")
        self.assertInvalid(sidecar({**PUZZLE, "wall": "up"}), "markers/0/wall")
        self.assertInvalid(sidecar({**PUZZLE, "chest": [13]}), "markers/0/chest")

    def test_bad_markers_are_rejected(self):
        self.assertInvalid(sidecar({"kind": "lock", "x": 6, "y": 2}), "'color' is a required property")
        self.assertInvalid(sidecar({"kind": "key", "x": 6, "y": 2, "color": "pink"}), "markers/0/color")
        self.assertInvalid(sidecar({"kind": "sign", "x": 6, "y": 2}), "markers/0/kind", "'sign' is not one of")
        self.assertInvalid(sidecar({"kind": "key", "x": -1, "y": 2, "color": "red"}), "markers/0/x")
        self.assertInvalid(sidecar({"kind": "key", "x": 1, "color": "red"}), "'y' is a required property")
        self.assertInvalid(sidecar({"x": 1, "y": 1}), "'kind' is a required property")
        self.assertInvalid(sidecar({"kind": "trap", "x": 1, "y": 1, "type": "spikes"}), "markers/0/type")
        self.assertInvalid(sidecar({"kind": "trap", "x": 1, "y": 1, "colour": "red"}), "Additional properties")
        self.assertInvalid(sidecar({"kind": "monster", "x": 1, "y": 1, "count": 2}), "'mob' is a required property")
        self.assertInvalid(sidecar({"kind": "decor", "x": 1, "y": 1, "item": "barrel"}), "'block' is a required")
        self.assertInvalid({"markers": [], "postprocess": {"seed": 1}}, "postprocess")
        self.assertInvalid({"markers": {}}, "markers")

    def test_sidecar_version(self):
        self.assertValid({"sidecar_version": SIDECAR_VERSION, "markers": []})
        self.assertInvalid({"sidecar_version": 0}, "sidecar_version")
        self.assertInvalid({"sidecar_version": SIDECAR_VERSION + 1}, "newer than this program")

    def test_enums_match_the_rules(self):
        defs = load_schema()["$defs"]
        self.assertEqual(defs["color"]["enum"], list(locks.COLORS))
        self.assertEqual(defs["trap"]["properties"]["type"]["enum"], list(traps.TYPES))
        self.assertEqual(defs["trap"]["properties"]["ammo"]["enum"], list(traps.AMMO))
        self.assertEqual(defs["trap"]["properties"]["effect"]["enum"], list(traps.EFFECTS))

    def test_validation_does_not_change_the_data(self):
        data = sidecar(PUZZLE)
        before = copy.deepcopy(data)
        validate_sidecar(data)
        self.assertEqual(data, before)


class McexportTest(unittest.TestCase):
    def export(self, meta: dict, available: bool | None = None) -> tuple[int, str]:
        from mcexport.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "level.txt").write_text(LOCK_LEVEL, encoding="utf-8")
            (d / "level.json").write_text(json.dumps(meta), encoding="utf-8")
            (d / "config.json").write_text("{}", encoding="utf-8")
            err = io.StringIO()
            with contextlib.ExitStack() as stack:
                if available is not None:   # simulate a missing jsonschema
                    stack.enter_context(mock.patch("mccommon.sidecar.jsonschema_available", return_value=available))
                    stack.enter_context(mock.patch("mcexport.__main__.jsonschema_available", return_value=available))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                stack.enter_context(contextlib.redirect_stderr(err))
                rc = main([str(d / "level.txt"), "--dry-run", "--no-check", "--config", str(d / "config.json")])
            return rc, err.getvalue()

    @unittest.skipUnless(jsonschema_available(), "jsonschema not installed")
    def test_valid_sidecar_exports(self):
        rc, err = self.export(sidecar({"kind": "lock", "x": 3, "y": 1, "color": "red"},
                                      {"kind": "key", "x": 2, "y": 1, "color": "red"}))
        self.assertEqual(rc, 0, err)
        self.assertNotIn("jsonschema", err)

    @unittest.skipUnless(jsonschema_available(), "jsonschema not installed")
    def test_invalid_sidecar_is_an_error(self):
        rc, err = self.export(sidecar({"kind": "lock", "x": 3, "y": 1}))
        self.assertEqual(rc, 1)
        self.assertIn("does not match the sidecar schema", err)
        self.assertIn("'color' is a required property", err)

    def test_without_jsonschema_warns_and_exports(self):
        rc, err = self.export(sidecar({"kind": "lock", "x": 3, "y": 1}), available=False)
        self.assertEqual(rc, 0, err)
        self.assertEqual(err.count("warning: jsonschema not installed: sidecar not validated"), 1)

    def test_validate_finds_nothing_without_jsonschema(self):
        with mock.patch("mccommon.sidecar.jsonschema_available", return_value=False):
            self.assertEqual(validate_sidecar(sidecar({"kind": "lock", "x": -3, "y": 1})), [])


if __name__ == "__main__":
    unittest.main()
