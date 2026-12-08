import unittest

from mcexport.mapread import parse_rows
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from postprocess.description import validate_description
from postprocess.mapinfo import analyse
from postprocess.special_rooms import exit_marker, place_forge
from rules import RuleContext
from rules.monsters import Monsters
from rules.objects import Objects
from tests.test_export import mapdata

# start room, corridor, a side room (forge candidate), the exit room
LEVEL = """\
#####################
#.....#.....#.......#
#..<..+.....+.......#
#.....#.....#.......#
#####+#######..>....#
#.......#   #.......#
#.......#   #########
#.......#
#########
"""
ROWS = parse_rows(LEVEL)


def desc(**top):
    return validate_description({"schema_version": 1, "title": "Forge test", **top})


class ExitMarkerTest(unittest.TestCase):
    def test_default_and_story_ending(self):
        info = analyse(ROWS)
        m = exit_marker(info, desc())
        self.assertEqual((m["kind"], m["x"], m["y"], m["title"]), ("exit", 15, 4, "Victory!"))
        self.assertNotIn("lines", m)
        m = exit_marker(info, desc(language="it", story={"ending": ["Bravo!"]}))
        self.assertEqual((m["title"], m["lines"]), ("Vittoria!", ["Bravo!"]))

    def test_no_exit(self):
        self.assertIsNone(exit_marker(analyse(parse_rows("#####\n#.<.#\n#####\n")), desc()))


class ForgeTest(unittest.TestCase):
    def test_only_when_asked(self):
        out, warn = place_forge(analyse(ROWS), desc(), [], 1)
        self.assertEqual((out, warn), ([], []))

    def test_forge_room(self):
        info = analyse(ROWS)
        out, warn = place_forge(info, desc(rooms=["forge"]), [], 1)
        self.assertEqual(warn, [])
        kinds = sorted(m["kind"] for m in out)
        self.assertEqual(kinds, ["chest", "crafting_table", "furnace"])
        zones = {info.zone[(m["x"], m["y"])] for m in out}
        self.assertEqual(len(zones), 1)
        self.assertNotIn(info.zone[info.start], zones)
        self.assertNotIn(info.zone[info.exit], zones)
        furnace = next(m for m in out if m["kind"] == "furnace")
        self.assertEqual(furnace["fuel"], {"item": "minecraft:coal", "count": 8})
        box = next(m for m in out if m["kind"] == "chest")
        self.assertEqual((box["container"], box["name"]), ("barrel", "Materials box"))
        self.assertIn({"item": "minecraft:raw_iron", "count": 6}, box["items"])
        for m in out:
            self.assertIn(m["wall"], info.wall_sides((m["x"], m["y"])))
        self.assertEqual(out, place_forge(info, desc(rooms=["forge"]), [], 1)[0])   # seeded

    def test_avoids_taken_cells_and_rooms_with_monsters(self):
        info = analyse(ROWS)
        mob = {"kind": "monster", "x": 3, "y": 6, "mob": "minecraft:zombie", "count": 1}
        for seed in range(5):
            out, _ = place_forge(info, desc(rooms=["forge"]), [mob], seed)
            self.assertNotIn(info.zone[3, 6], {info.zone[(m["x"], m["y"])] for m in out[1:]})

    def test_no_room(self):
        rows = parse_rows("#######\n#.<.>.#\n#######\n")
        out, warn = place_forge(analyse(rows), desc(rooms=["forge"]), [], 1)
        self.assertEqual(out, [])
        self.assertIn("forge", warn[0])

    def test_schema_rejects_unknown_room(self):
        from postprocess.description import DescriptionError
        with self.assertRaises(DescriptionError):
            desc(rooms=["kitchen"])


class ObjectsBuildTest(unittest.TestCase):
    def test_furnace_table_and_named_barrel(self):
        text = "#####\n#<..#\n#...#\n#####\n"
        model = build_model(mapdata(text), merge_palette(None))
        markers = [
            {"kind": "furnace", "x": 2, "y": 1, "wall": "n", "fuel": {"item": "minecraft:coal", "count": 8}},
            {"kind": "crafting_table", "x": 3, "y": 1, "wall": "n"},
            {"kind": "chest", "x": 3, "y": 2, "wall": "s", "container": "barrel", "name": "Materials box",
             "items": [{"item": "minecraft:stick", "count": 8}]},
        ]
        Objects().transform(model, RuleContext("t", "mcgen", (0, 0, 0), markers=markers))
        blocks = sorted(model.objects.values())
        self.assertIn('minecraft:barrel[facing=north]{CustomName:"Materials box",'
                      'Items:[{Slot:0b,id:"minecraft:stick",count:8}]}', blocks)
        self.assertIn("minecraft:crafting_table", blocks)
        self.assertIn('minecraft:furnace[facing=south]{Items:[{Slot:1b,id:"minecraft:coal",count:8}]}', blocks)


class WeaponTest(unittest.TestCase):
    def test_archers_get_a_bow(self):
        text = "#####\n#<..#\n#...#\n#####\n"
        model = build_model(mapdata(text), merge_palette(None))
        markers = [{"kind": "monster", "x": 2, "y": 2, "mob": "minecraft:skeleton", "count": 1},
                   {"kind": "monster", "x": 3, "y": 2, "mob": "minecraft:zombie", "count": 1}]
        Monsters().transform(model, RuleContext("t", "mcgen", (0, 0, 0), markers=markers))
        mobs = dict((e.split("{")[0], e) for _, e in model.summons)
        self.assertIn('equipment:{mainhand:{id:"minecraft:bow",count:1}}', mobs["minecraft:skeleton"])
        self.assertIn("drop_chances:{mainhand:0.0f}", mobs["minecraft:skeleton"])
        self.assertNotIn("equipment", mobs["minecraft:zombie"])


if __name__ == "__main__":
    unittest.main()
