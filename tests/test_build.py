"""python -m mcgen.build: the map: block of an adventure, and the four stages in one command.
Every build writes its maps and its pack to temp folders (never to a world)."""
import contextlib
import importlib
import io
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from mccommon.sidecar import jsonschema_available, validate_sidecar
from mcgen.generators import GENERATORS

ROOT = Path(__file__).resolve().parent.parent

# small and fast: cellular on 40x30 takes a few milliseconds
ADVENTURE = """\
schema_version: 1
title: Tiny build
monsters: {amount: few, mobs: [zombie]}
map:
  gen: cellular
  seed: 3
  width: 40
  height: 30
  params: {fill: 0.45}
"""


def yaml_available() -> bool:
    try:
        import jsonschema  # noqa: F401
        import yaml  # noqa: F401
    except ImportError:
        return False
    return True


def run_build(*argv: str) -> tuple[int, str, str]:
    from mcgen.build import main
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(list(argv))
    return rc, out.getvalue(), err.getvalue()


@unittest.skipUnless(yaml_available(), "PyYAML and jsonschema not installed")
class BuildTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.config = self.dir / "config.json"
        self.config.write_text("{}", encoding="utf-8")       # no world, whatever ./config.json says
        self.maps = self.dir / "maps"
        self.pack = self.dir / "pack"

    def adventure(self, text: str = ADVENTURE, name: str = "tiny") -> Path:
        path = self.dir / f"{name}.yaml"
        path.write_text(text, encoding="utf-8")
        return path

    def build(self, adventure: Path, *extra: str) -> tuple[int, str, str]:
        return run_build(str(adventure), "--maps-dir", str(self.maps), "--out", str(self.pack),
                         "--config", str(self.config), *extra)

    def test_build_writes_maps_and_pack(self):
        rc, out, err = self.build(self.adventure())
        self.assertEqual(rc, 0, err)
        for name in ("cellular_3.txt", "cellular_3.json", "cellular_3.png", "cellular_3_tiny.txt",
                     "cellular_3_tiny.json"):
            self.assertTrue((self.maps / name).exists(), name)
        self.assertTrue((self.pack / "pack.mcmeta").exists())
        self.assertTrue((self.pack / "data" / "mcgen" / "function" / "cellular_3_tiny.mcfunction").exists())
        for stage in ("[1/4] map", "[2/4] post-processing (seed 3)", "[3/4] checks: ok", "[4/4] export"):
            self.assertIn(stage, out)
        sidecar = json.loads((self.maps / "cellular_3_tiny.json").read_text(encoding="utf-8"))
        self.assertEqual((sidecar["generator"], sidecar["seed"], sidecar["params"]), ("cellular", 3, {"fill": 0.45}))
        self.assertEqual(sidecar["postprocess"]["seed"], 3)            # default: the map seed
        if jsonschema_available():
            self.assertEqual(validate_sidecar(sidecar), [])
            base = json.loads((self.maps / "cellular_3.json").read_text(encoding="utf-8"))
            self.assertEqual(validate_sidecar(base), [])

    def test_out_keeps_the_dungeon_map_out_of_the_configured_world(self):
        world = self.dir / "mc" / "saves" / "w"            # a fake world, in the temp folder
        world.mkdir(parents=True)
        (world / "level.dat").write_bytes(b"")
        self.config.write_text(json.dumps({"minecraft_dir": str(self.dir / "mc"), "world": "w"}), encoding="utf-8")
        rc, out, err = self.build(self.adventure(ADVENTURE.replace("title:", "start: {map: true}\ntitle:")))
        self.assertEqual(rc, 0, err)
        self.assertIn("--no-world", err)
        self.assertTrue((self.maps / "cellular_3_tiny.map.dat").exists())
        self.assertFalse((world / "data").exists())
        self.assertFalse((world / "datapacks").exists())
        self.assertTrue((self.pack / "pack.mcmeta").exists())

    def test_seed_option_is_the_postprocessing_seed(self):
        rc, out, err = self.build(self.adventure(), "--seed", "9", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertTrue((self.maps / "cellular_3.txt").exists())         # the map keeps map.seed
        sidecar = json.loads((self.maps / "cellular_3_tiny.json").read_text(encoding="utf-8"))
        self.assertEqual(sidecar["postprocess"]["seed"], 9)

    def test_dry_run_writes_no_pack(self):
        rc, out, err = self.build(self.adventure(), "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("dry run", out)
        self.assertFalse(self.pack.exists())
        self.assertTrue((self.maps / "cellular_3_tiny.txt").exists())

    def test_missing_map_block_is_an_error(self):
        text = ADVENTURE.split("map:")[0]
        rc, out, err = self.build(self.adventure(text))
        self.assertEqual(rc, 1)
        self.assertIn("no map: block", err)
        self.assertFalse(self.maps.exists())
        self.assertFalse(self.pack.exists())

    def test_invalid_description_is_an_error(self):
        rc, out, err = self.build(self.adventure(ADVENTURE.replace("cellular", "nope")))
        self.assertEqual(rc, 1)
        self.assertIn("map/gen", err)
        self.assertFalse(self.maps.exists())

    def test_generation_errors_are_reported(self):
        rc, out, err = self.build(self.adventure(ADVENTURE.replace("cellular", "roguey")))   # too small
        self.assertEqual(rc, 1)
        self.assertIn("map generation failed", err)
        rc, out, err = self.build(self.adventure(ADVENTURE.replace("fill: 0.45", "bogus: 1")))
        self.assertEqual(rc, 1)
        self.assertIn("map.params", err)
        self.assertFalse(self.pack.exists())

    def test_search_keeps_a_clean_first_seed(self):
        rc, out, err = self.build(self.adventure(), "--search", "5", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("[0/4] seed 3: 0 warning(s)", out)
        self.assertNotIn("seed 4", out)                      # stops at the first clean seed
        self.assertIn("using map seed 3", out)
        self.assertTrue((self.maps / "cellular_3_tiny.txt").exists())
        self.assertEqual(sorted(p.name for p in self.maps.iterdir() if p.suffix == ".txt"),
                         ["cellular_3.txt", "cellular_3_tiny.txt"])     # the tries stay in a temp folder

    def test_search_skips_failures_and_takes_the_fewest_warnings(self):
        from unittest import mock

        import mcgen.build as build
        results = {3: (False, ["no valid placement"]), 4: (True, ["a", "b"]), 5: (True, ["a"]), 6: (True, [])}
        fake = mock.Mock(side_effect=lambda settings, *a: results[settings["seed"]])
        with mock.patch.object(build, "try_seed", fake):
            rc, out, err = self.build(self.adventure(), "--search", "3", "--dry-run")
            self.assertEqual(rc, 0, err)
            self.assertIn("seed 3: fails", out)
            self.assertIn("using map seed 5 (1 warning(s))", out)        # 6 is past --search 3
            self.assertTrue((self.maps / "cellular_5_tiny.txt").exists())
            rc, out, err = self.build(self.adventure(), "--search", "10", "--dry-run")
            self.assertIn("using map seed 6 (0 warning(s))", out)
            self.assertEqual(fake.call_count, 3 + 4)                     # stopped at 6

    def test_search_with_no_placeable_seed_is_an_error(self):
        rc, out, err = self.build(self.adventure(ADVENTURE.replace("cellular", "roguey")), "--search", "2")
        self.assertEqual(rc, 1)
        self.assertIn("seed 3: fails (map generation failed", out)
        self.assertIn("no map seed in 3..4", err)
        self.assertFalse(self.pack.exists())

    def test_export_errors_stop_the_build(self):
        rc, out, err = run_build(str(self.adventure()), "--maps-dir", str(self.maps),
                                 "--config", str(self.config))     # no --out and no world: nowhere to export
        self.assertEqual(rc, 1)
        self.assertIn("no world", err)
        self.assertIn("export failed", err)


class MapSettingsTest(unittest.TestCase):
    def test_defaults_and_generator_params(self):
        from mcgen.build import generator_params, map_settings
        s = map_settings({"map": {"gen": "basic"}})
        self.assertEqual((s["seed"], s["width"], s["height"], s["prefabs"], s["trim"]), (1, 80, 70, 0, True))
        self.assertEqual(generator_params(s), {})
        s = map_settings({"map": {"gen": "maze", "prefabs": 2, "prefab": ["boss_arena"], "prefab_tags": ["boss", "treasure"],
                                  "params": {"rooms": 4}}})
        self.assertEqual(generator_params(s), {"rooms": 4, "prefabs": 2, "prefab": "boss_arena",
                                               "prefab_tags": "boss,treasure"})

    def test_console_scripts_resolve(self):
        scripts = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
        self.assertEqual(set(scripts), {"mcgen", "mcgen-postprocess", "mcgen-export", "mcgen-build"})
        for name, target in scripts.items():
            module, _, func = target.partition(":")
            with self.subTest(script=name):
                self.assertTrue(callable(getattr(importlib.import_module(module), func)))


@unittest.skipUnless(yaml_available(), "PyYAML and jsonschema not installed")
class MapBlockSchemaTest(unittest.TestCase):
    def check(self, block) -> list[str]:
        from postprocess.description import DescriptionError, validate_description
        try:
            validate_description({"schema_version": 1, "title": "T", "map": block})
        except DescriptionError as e:
            return e.problems
        return []

    def test_accepts(self):
        for block in ({"gen": "basic"},
                      {"gen": "maze", "seed": 7, "width": 60, "height": 50, "prefabs": 2, "prefab": ["boss_arena"],
                       "prefab_tags": ["boss"], "trim": False, "params": {"rooms": 4, "loops": 0.1, "doors": True}}):
            with self.subTest(block=block):
                self.assertEqual(self.check(block), [])

    def test_rejects(self):
        for block, word in (({}, "'gen' is a required"), ({"gen": "nope"}, "map/gen"),
                            ({"gen": "basic", "seed": "x"}, "map/seed"), ({"gen": "basic", "width": 5}, "map/width"),
                            ({"gen": "basic", "colour": 1}, "colour"),
                            ({"gen": "basic", "params": {"prefabs": 2}}, "map/params"),
                            ({"gen": "basic", "params": {"x": [1]}}, "map/params/x"),
                            ({"gen": "basic", "prefab": "boss_arena"}, "map/prefab")):
            with self.subTest(block=block):
                problems = self.check(block)
                self.assertTrue(any(word in p for p in problems), problems)

    def test_generator_names_match_mcgen(self):
        from postprocess.description import schema
        self.assertEqual(schema()["properties"]["map"]["properties"]["gen"]["enum"], sorted(GENERATORS))

    def test_example_map_block(self):
        from postprocess.description import load_description
        desc = load_description(ROOT / "tests" / "fixtures" / "golden_carrot.yaml")
        self.assertEqual(desc["map"]["gen"], "basic")
        self.assertIn(desc["map"]["gen"], GENERATORS)


if __name__ == "__main__":
    unittest.main()
