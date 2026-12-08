"""Pack manifest, --list, --prune and the overlap warning. Every pack goes to a temp folder."""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from mcexport.__main__ import main
from mcexport.manifest import MANIFEST

ROOM = """\
#######
#<....#
#.....#
#######
"""


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.out = self.dir / "pack"
        self.fdir = self.out / "data" / "mcgen" / "function"
        for name in ("alpha", "beta"):
            (self.dir / f"{name}.txt").write_text(ROOM, encoding="utf-8")
        (self.dir / "alpha.json").write_text('{"generator": "test", "seed": 1}', encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def config(self, **export):
        path = self.dir / f"config_{len(list(self.dir.glob('config_*')))}.json"
        path.write_text(json.dumps({"export": {"rules": [], "scale": 1, **export}}), encoding="utf-8")
        return path

    def run_cli(self, *args, config=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([*args, "--config", str(config or self.config()), "--out", str(self.out)])
        return code, out.getvalue(), err.getvalue()

    def export(self, *names, **export):
        code, out, err = self.run_cli(*(str(self.dir / f"{n}.txt") for n in names), config=self.config(**export))
        self.assertEqual(code, 0, err)
        return out, err

    def manifest(self):
        data = json.loads((self.out / MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(data["format"], 1)
        return {e["id"]: e for e in data["dungeons"]}

    def test_entry_fields(self):
        self.export("alpha", "beta", placement="fixed", origin=[100, 200], scale=1)
        a = self.manifest()["alpha"]
        self.assertEqual(set(a), {"id", "placement", "origin", "size", "box", "source", "source_sha256",
                                  "exported_at", "scale"})
        self.assertEqual((a["placement"], a["origin"], a["scale"]), ("fixed", [100, 200], 1))
        self.assertEqual(a["source"], (self.dir / "alpha.txt").resolve().as_posix())
        h = hashlib.sha256()
        for f in ("alpha.txt", "alpha.json"):
            h.update(f"\0{f}\0".encode())
            h.update((self.dir / f).read_bytes())
        self.assertEqual(a["source_sha256"], h.hexdigest())
        self.assertTrue(a["exported_at"].endswith("Z"))
        # anchor '<' is at map cell (1, 1): the walls start one block west and north of the origin
        self.assertEqual((a["box"]["x"], a["box"]["z"]), ([99, 105], [199, 202]))
        self.assertEqual(a["size"][0], 7)
        self.assertLessEqual(a["box"]["y_rel"][0], -1)

    def test_relative_placement_has_no_box(self):
        self.export("alpha")
        a = self.manifest()["alpha"]
        self.assertEqual((a["placement"], a["origin"], a["box"]), ("front", None, None))
        self.assertEqual(len(a["size"]), 3)

    def test_reexport_replaces_entry(self):
        self.export("alpha", "beta")
        before = self.manifest()
        (self.dir / "alpha.txt").write_text(ROOM.replace("#.....#", "#..<..#").replace("#<", "#."),
                                            encoding="utf-8")
        self.export("alpha", placement="feet")
        after = self.manifest()
        self.assertEqual(set(after), {"alpha", "beta"})
        self.assertEqual(after["beta"], before["beta"])
        self.assertEqual(after["alpha"]["placement"], "feet")
        self.assertNotEqual(after["alpha"]["source_sha256"], before["alpha"]["source_sha256"])

    def test_list(self):
        self.export("alpha", placement="fixed", origin=[10, 20])
        self.export("beta")
        (self.fdir / "old.mcfunction").write_text("say hi\n", encoding="utf-8")   # exported before manifests
        code, out, _ = self.run_cli("--list")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertIn("3 dungeon(s)", lines[0])
        self.assertTrue(lines[1].strip().startswith("alpha: fixed, origin [10, 20], x 9..15 z 19..22"))
        self.assertIn("beta: front, relative to the player", lines[2])
        self.assertIn("alpha.txt", lines[1])
        self.assertEqual(lines[3].strip(), "old: unknown (exported before manifests)")
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main(["--list", str(self.dir / "alpha.txt"), "--out", str(self.out)])
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main(["--out", str(self.out)])    # no maps, no --list

    def test_prune(self):
        self.export("alpha", "beta")
        code, out, _ = self.run_cli("--prune", "alpha")
        self.assertEqual(code, 0)
        self.assertIn("/reload", out)
        self.assertFalse((self.fdir / "alpha.mcfunction").exists())
        self.assertFalse((self.fdir / "alpha").exists())
        self.assertTrue((self.fdir / "beta.mcfunction").exists())
        self.assertTrue((self.fdir / "beta" / "reset.mcfunction").exists())
        self.assertEqual(set(self.manifest()), {"beta"})
        reset = (self.fdir / "reset.mcfunction").read_text(encoding="utf-8")
        self.assertIn("mcgen:beta/reset", reset)
        self.assertNotIn("alpha", reset)

    def test_prune_unknown_id_fails(self):
        self.export("alpha")
        code, _, err = self.run_cli("--prune", "alpha", "nope")
        self.assertEqual(code, 1)
        self.assertIn("nope", err)
        self.assertTrue((self.fdir / "alpha.mcfunction").exists())   # nothing removed
        self.assertIn("alpha", self.manifest())
        self.assertEqual(self.run_cli("--prune", "reset")[0], 1)

    def test_overlap_warning(self):
        self.export("alpha", placement="fixed", origin=[0, 0])
        _, err = self.export("beta", placement="fixed", origin=[3, 2])
        self.assertIn("overlap", err)
        self.assertIn("beta (x 2..8 z 1..4) overlaps alpha (x -1..5 z -1..2)", err)
        _, err = self.export("beta", placement="fixed", origin=[100, 0])
        self.assertNotIn("overlap", err)
        _, err = self.export("alpha", placement="fixed", origin=[0, 0])  # re-export: not against itself
        self.assertNotIn("overlap", err)
        _, err = self.export("beta", placement="feet")    # relative builds have no box
        self.assertNotIn("overlap", err)

    def test_overlap_in_one_export(self):
        _, err = self.export("alpha", "beta", placement="fixed", origin=[0, 0])
        self.assertIn("alpha (x -1..5 z -1..2) overlaps beta (x -1..5 z -1..2), both in this export", err)


if __name__ == "__main__":
    unittest.main()
