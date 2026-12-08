import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from postprocess.__main__ import main
from tests.test_monsters import LEVEL

DESC = {"schema_version": 1, "title": "T", "monsters": {"amount": "few", "mobs": ["zombie"]}}


class CliTest(unittest.TestCase):
    def run_cli(self, cfg: dict, bom: bool = False) -> list[dict]:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "level.txt").write_text(LEVEL, encoding="utf-8")
            (d / "adv.yaml").write_text(json.dumps(DESC), encoding="utf-8")   # JSON is YAML
            (d / "config.json").write_text(json.dumps(cfg), encoding="utf-8-sig" if bom else "utf-8")
            out = d / "out" / "level_adv.txt"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc = main([str(d / "level.txt"), str(d / "adv.yaml"), "--out", str(out),
                           "--config", str(d / "config.json")])
            self.assertEqual(rc, 0)
            return json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))["markers"]

    def test_config_postprocess_options(self):
        mobs = lambda ms: [m for m in ms if m.get("kind") == "monster"]  # noqa: E731
        self.assertTrue(mobs(self.run_cli({})))
        # safe_radius from config.json: the whole map is too close to '<'
        self.assertEqual(mobs(self.run_cli({"postprocess": {"safe_radius": 100}})), [])
        # a config saved with a UTF-8 BOM (Windows editors) is read too
        self.assertEqual(mobs(self.run_cli({"postprocess": {"safe_radius": 100}}, bom=True)), [])


class StreamsTest(unittest.TestCase):
    """Each tool has its own random stream (postprocess.rng): one tool never moves another."""

    def test_start_room_does_not_move_monsters(self):
        from postprocess.__main__ import run
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "level.txt").write_text(LEVEL, encoding="utf-8")
            mobs = []
            for extra in ({}, {"start": {"kit": [{"item": "bread"}], "map": False}}):
                (d / "adv.yaml").write_text(json.dumps({**DESC, **extra}), encoding="utf-8")
                out, _, _ = run(d / "level.txt", d / "adv.yaml", seed=7)
                mobs.append([m for m in out["markers"] if m.get("kind") == "monster"])
            self.assertTrue(mobs[0])
            self.assertEqual(mobs[0], mobs[1])


if __name__ == "__main__":
    unittest.main()
