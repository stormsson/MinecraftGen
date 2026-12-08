import json
import random
import tempfile
import unittest
from pathlib import Path

from mccommon.grid import N8, bfs, walkable
from mcexport.mapread import MapData, parse_rows, read_map
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from postprocess.decoration import DecorError, _reserved, load_rules, place_decoration
from postprocess.mapinfo import analyse
from postprocess.monsters import place_monsters
from postprocess.start_room import place_start_room
from rules import RuleContext
from rules.decor import Decor

ROOT = Path(__file__).resolve().parent.parent
GUERRIERO = ROOT / "examples" / "adventures" / "basic_124_guerriero.txt"
CAVE = ROOT / "examples" / "cellular_1.txt"
DESC = {"schema_version": 1, "title": "T", "audience": "kids", "content": [],
        "monsters": {"amount": "some", "mobs": ["zombie"]}}


def load(path: Path):
    m = read_map(path)
    return m, analyse(m.rows, m.meta)


def dress(path=GUERRIERO, seed=1, theme="dungeon", desc=None, extra=()):
    """First room, monsters, then decoration, as postprocess.run does."""
    m, info = load(path)
    d = desc or DESC
    rng = random.Random(seed)
    markers, _ = place_start_room(info, d, m.meta.get("markers", []), rng)
    markers, _ = place_monsters(info, d, markers, rng, {})
    return info, markers, *place_decoration(info, d, markers, seed, theme, extra)


def decor(markers):
    return [m for m in markers if m.get("kind") == "decor"]


class RulesFilesTest(unittest.TestCase):
    def test_defaults_are_valid(self):
        rules = load_rules()
        names = [r["name"] for r in rules.rooms]
        self.assertEqual(names, sorted(names))
        for want in ("start", "exit", "boss", "plain", "abandoned", "corridor", "water"):
            self.assertIn(want, names)
        self.assertEqual(load_rules().digest, rules.digest)

    def test_broken_ruleset_names_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "oops.yaml").write_text("name: oops\nitems:\n  - {item: dragon_egg}\n", encoding="utf-8")
            with self.assertRaises(DecorError) as e:
                load_rules([d])
            self.assertIn("oops.yaml", str(e.exception))
            self.assertIn("dragon_egg", str(e.exception))

    def test_slot_must_fit_item(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "bad.yaml").write_text("name: bad\nitems:\n  - {item: torch, where: center}\n", encoding="utf-8")
            with self.assertRaises(DecorError):
                load_rules([d])


class PlacementTest(unittest.TestCase):
    def test_same_seed_same_json(self):
        a = dress(seed=3)[2]
        b = dress(seed=3)[2]
        self.assertTrue(decor(a))
        self.assertEqual(json.dumps(a), json.dumps(b))

    def test_other_seed_other_decoration(self):
        self.assertNotEqual(decor(dress(seed=1)[2]), decor(dress(seed=2)[2]))

    def test_other_markers_untouched(self):
        _, before, after, digest = dress(seed=5)
        self.assertEqual(after[:len(before)], before)
        self.assertTrue(all(m.get("kind") == "decor" for m in after[len(before):]))
        self.assertTrue(digest)

    def test_amount_none(self):
        _, before, after, digest = dress(desc={**DESC, "decoration": {"amount": "none"}})
        self.assertEqual(after, before)
        self.assertIsNone(digest)

    def test_amount_scales(self):
        few = len(decor(dress(desc={**DESC, "decoration": {"amount": "few"}})[2]))
        many = len(decor(dress(desc={**DESC, "decoration": {"amount": "many"}})[2]))
        self.assertLess(few, many)

    def test_safety(self):
        for seed in range(1, 6):
            info, before, after, _ = dress(seed=seed)
            reserved = _reserved(info, before)
            ds = decor(after)
            cells = [(m["x"], m["y"]) for m in ds]
            self.assertFalse(set(cells) & reserved, seed)
            for m in ds:
                self.assertIn(info.glyph((m["x"], m["y"])), ".,~w", seed)
            # one item per cell and layer
            layers = [(m["x"], m["y"], "wall" if m["slot"].startswith("wall") else
                       "ceiling" if m["slot"] == "ceiling" else "floor") for m in ds]
            self.assertEqual(len(layers), len(set(layers)), seed)
            blocking = {(m["x"], m["y"]) for m in ds if m["item"] in
                        {"barrel", "bookshelf", "chiseled_bookshelf", "decorated_pot", "hay_bale",
                         "crafting_table", "bone_block", "smoker", "cauldron"}}
            self.assertFalse(blocking & info.path, seed)
            for x, y in blocking:
                self.assertFalse({(x + dx, y + dy) for dx, dy in N8} & blocking, seed)
            reach = set(bfs(info.rows, info.start, walkable, frozenset(blocking)))
            self.assertTrue(set(info.dist) - blocking <= reach, seed)
            for m in ds:   # floor cobwebs only in corners off the path
                if m["item"] == "cobweb" and m["slot"] != "ceiling":
                    self.assertNotIn((m["x"], m["y"]), info.path)

    def test_room_types(self):
        _, _, after, _ = dress(seed=1)
        rooms = {m["room"] for m in decor(after)}
        self.assertIn("start", rooms)
        self.assertIn("corridor", rooms)

    def test_cave_theme(self):
        _, _, after, _ = dress(path=CAVE, theme="cave")
        rooms = {m["room"] for m in decor(after)}
        self.assertTrue(rooms & {"cave", "corridor_cave"}, rooms)
        self.assertFalse(rooms & {"library", "plain", "storage", "abandoned", "crypt"}, rooms)

    def test_rooms_filter(self):
        _, _, after, _ = dress(desc={**DESC, "decoration": {"rooms": ["library"]}})
        generic = {m["room"] for m in decor(after)} - {"start", "exit", "corridor", "water", "storage_small"}
        self.assertEqual(generic, {"library"})

    def test_new_ruleset_without_code(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "everywhere.yaml").write_text(
                "name: everywhere\npriority: 1000\nitems:\n  - {item: lantern, slot: ceiling, count: 1}\n",
                encoding="utf-8")
            _, _, after, digest = dress(extra=[d])
        rooms = {m["room"] for m in decor(after) if m["slot"] != "wall_mid"}
        self.assertIn("everywhere", rooms)
        self.assertNotIn("start", rooms)
        self.assertNotEqual(digest, load_rules().digest)


ROOM = """\
#######
#.....#
#.<...#
#.....#
#######
"""


def mapdata(text):
    rows = parse_rows(text)
    return MapData(rows=rows, meta={}, name="room")


class DecorRuleTest(unittest.TestCase):
    def build(self, markers, scale=2):
        model = build_model(mapdata(ROOM), merge_palette(None), "entrance", scale)
        ctx = RuleContext("room", "mcgen", (0, 0, 0), markers=markers, seed=7, options={"scale": scale})
        Decor().transform(model, ctx)
        return model

    def placed(self, model, block):
        return sorted(p for p, b in model.objects.items() if b == block)

    def test_floor_wall_against_wall(self):
        block = "minecraft:barrel[facing=up]"
        model = self.build([{"kind": "decor", "x": 4, "y": 1, "item": "barrel", "block": block,
                             "slot": "floor_wall", "wall": "n"}])
        (x, y, z), = self.placed(model, block)
        self.assertEqual(model.roles.get((x, y, z - 1)), "wall")    # north of it is the wall
        self.assertIn(model.roles.get((x, y - 1, z)), ("floor", "mark"))

    def test_wall_mid_and_height(self):
        torch = "minecraft:wall_torch[facing=south]"
        shelf = "minecraft:bookshelf"
        model = self.build([
            {"kind": "decor", "x": 4, "y": 1, "item": "torch", "block": torch, "slot": "wall_mid", "wall": "n"},
            {"kind": "decor", "x": 1, "y": 3, "item": "bookshelf", "block": shelf, "slot": "floor_wall",
             "wall": "s", "height": 2}])
        (tx, ty, tz), = self.placed(model, torch)
        self.assertEqual(model.roles.get((tx, ty - 2, tz)), "floor")
        shelves = self.placed(model, shelf)
        self.assertEqual(len(shelves), 2)
        self.assertEqual(shelves[1][1] - shelves[0][1], 1)

    def test_ceiling(self):
        web = "minecraft:cobweb"
        model = self.build([{"kind": "decor", "x": 3, "y": 3, "item": "cobweb", "block": web, "slot": "ceiling"}])
        (x, y, z), = self.placed(model, web)
        self.assertEqual(model.roles.get((x, y + 1, z)), "ceiling")
        self.assertEqual(model.roles.get((x, y - 3, z)), "floor")    # 3 air blocks: above the player's head

    def test_never_replaces(self):
        chest = "minecraft:chest"
        model = build_model(mapdata(ROOM), merge_palette(None), "entrance", 1)
        model.objects[(2, 0, -1)] = chest                            # cell (4, 1) at scale 1
        ctx = RuleContext("room", "mcgen", (0, 0, 0), seed=7, options={"scale": 1}, markers=[
            {"kind": "decor", "x": 4, "y": 1, "item": "barrel", "block": "minecraft:barrel", "slot": "floor_wall",
             "wall": "n"}])
        Decor().transform(model, ctx)
        self.assertEqual(model.objects[(2, 0, -1)], chest)
        self.assertNotIn("minecraft:barrel", model.objects.values())

    def test_deterministic(self):
        ms = [{"kind": "decor", "x": 4, "y": 3, "item": "skull", "block": "minecraft:skeleton_skull",
               "slot": "floor_wall", "wall": "s"}]
        self.assertEqual(self.build(ms).objects, self.build(ms).objects)


if __name__ == "__main__":
    unittest.main()
