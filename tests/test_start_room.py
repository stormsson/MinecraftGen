import random
import unittest

from mcexport.datapack import export_model
from mcexport.mapread import MapData, parse_rows
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from postprocess.mapinfo import analyse
from postprocess.start_room import place_start_room, stair_cells
from rules import RuleContext
from rules.objects import Objects, chest_items, split_page

# start room on the left, a door, a hall to '>'
LEVEL = """\
###################
#.......#.........#
#.......#.........#
#...<...+.......>.#
#.......#.........#
#.......#.........#
###################
"""
ROWS = parse_rows(LEVEL)
BOOK = {"title": "Read me", "author": "Rabbits", "pages": ["Hello hero!", "Find the carrot."]}
KIT = [{"item": "stone_sword"}, {"item": "bread", "count": 5}]


def desc(**top):
    return {"schema_version": 1, "title": "The Golden Carrot", "content": [], **top}


def place(d, markers=(), seed=1):
    return place_start_room(analyse(ROWS), d, list(markers), random.Random(seed))


def by_kind(markers, kind):
    return [m for m in markers if m["kind"] == kind]


class StartRoomPlacementTest(unittest.TestCase):
    def test_book_and_kit_next_to_entrance(self):
        out, warn = place(desc(start={"book": BOOK, "kit": KIT}))
        (book,), (chest,) = by_kind(out, "book"), by_kind(out, "chest")
        info = analyse(ROWS)
        stairs = stair_cells(info)
        for m in (book, chest):
            c = (m["x"], m["y"])
            self.assertLessEqual(info.dist[c], 2)                  # in sight on arrival
            self.assertIn(m["wall"], info.wall_sides(c))
            self.assertNotIn(c, stairs)
        self.assertEqual((book["in"], book["title"], book["pages"]), ("lectern", "Read me", BOOK["pages"]))
        self.assertEqual(chest["items"], [{"item": "minecraft:stone_sword", "count": 1},
                                          {"item": "minecraft:bread", "count": 5}])
        self.assertEqual(chest["refill"], "death")            # always: the kit comes back after a death
        self.assertEqual(warn, [])

    def test_stair_line_kept_clear(self):
        # '<' at (4, 3): open runs north 2, east 3 (door at x 8 stops nothing before it), south 2, west 3
        self.assertEqual(stair_cells(analyse(ROWS)), {(5, 3), (6, 3), (7, 3), (8, 3)})

    def test_corridor_entrance(self):
        rows = parse_rows("##########\n#<.......#\n##########\n")
        out, _ = place_start_room(analyse(rows), desc(start={"book": BOOK, "kit": KIT}), [], random.Random(1))
        cells = sorted((m["x"], m["y"]) for m in out)
        self.assertEqual(cells, [(6, 1), (7, 1)])    # first free wall cells after the stair line

    def test_map_in_kit(self):
        out, _ = place_start_room(analyse(ROWS), desc(start={"kit": KIT}), [], random.Random(1), map_id=100042)
        (chest,) = by_kind(out, "chest")
        self.assertEqual(chest["items"][-1], {"item": "minecraft:filled_map", "count": 1, "components": {
            "minecraft:map_id": 100042, "minecraft:item_name": "Dungeon map"}})

    def test_potions_in_kit(self):
        kit = [{"item": "potion", "potion": "healing", "count": 3}, {"item": "tipped_arrow", "potion": "slowness",
                                                                     "count": 8}]
        out, _ = place(desc(start={"kit": kit}))
        (chest,) = by_kind(out, "chest")
        comps = {"minecraft:potion_contents": {"potion": "minecraft:healing"}}
        self.assertEqual(chest["items"][:3], [{"item": "minecraft:potion", "count": 1, "components": comps}] * 3)
        self.assertEqual(chest["items"][3]["count"], 8)       # arrows stack
        self.assertIn('components:{"minecraft:potion_contents":{"potion":"minecraft:healing"}}',
                      chest_items(chest["items"]))

    def test_book_from_story_intro(self):
        out, _ = place(desc(story={"intro": ["Line one.", "Line two."]}))
        (book,) = by_kind(out, "book")
        self.assertEqual((book["title"], book["pages"]), ("The Golden Carrot", ["Line one. Line two."]))
        self.assertEqual(by_kind(out, "chest"), [])

    def test_nothing_to_place(self):
        self.assertEqual(place(desc()), ([], []))

    def test_avoids_taken_cells(self):
        taken = [{"kind": "x", "x": x, "y": y} for x in range(1, 8) for y in (1, 2, 4, 5)]
        out, _ = place(desc(start={"kit": KIT}), taken)
        (chest,) = by_kind(out, "chest")
        self.assertIn((chest["x"], chest["y"]), ((1, 3), (2, 3), (3, 3)))   # west of '<', off the stairs

    def test_seeded(self):
        d = desc(start={"book": BOOK, "kit": KIT})
        self.assertEqual(place(d, seed=5), place(d, seed=5))

    def test_no_room(self):
        rows = parse_rows("####\n#<.#\n####\n")
        out, warn = place_start_room(analyse(rows), desc(start={"kit": KIT}), [], random.Random(1))
        self.assertEqual(out, [])
        self.assertIn("skipped", warn[0])


class ObjectsRuleTest(unittest.TestCase):
    def model(self, markers, scale=1):
        model = build_model(MapData(rows=ROWS), merge_palette(None), scale=scale)
        Objects().transform(model, RuleContext("lv", "mcgen", (0, 0, 0), markers=markers, options={"scale": scale}))
        return model

    def test_lectern_with_book(self):
        m = {"kind": "book", "x": 2, "y": 1, "in": "lectern", "wall": "n", **BOOK, "title": 'A "quoted" title'}
        model = self.model([m])
        # '<' at (4, 3): cell (2, 1) -> (-2, 0, -2), one block above the floor
        block = model.objects[-2, 0, -2]
        self.assertTrue(block.startswith("minecraft:lectern[facing=south,has_book=true]{Book:{"))
        self.assertIn('"minecraft:written_book_content":{title:"A \\"quoted\\" title",author:"Rabbits"', block)
        self.assertIn('pages:["Hello hero!","Find the carrot."]', block)
        self.assertNotIn((-2, 0, -2), model.shell)

    def test_chest_with_kit_against_wall(self):
        m = {"kind": "chest", "x": 7, "y": 4, "wall": "e", "items": KIT}
        model = self.model([m], scale=2)
        chests = {p: b for p, b in model.objects.items() if b.startswith("minecraft:chest")}
        ((p, block),) = chests.items()
        self.assertEqual(p[0], 7 * 2 - 4 * 2 + 1)        # east block of the 2x2 cell
        self.assertIn("[facing=west]", block)
        self.assertIn('{Slot:0b,id:"minecraft:stone_sword",count:1},{Slot:1b,id:"minecraft:bread",count:5}', block)

    def test_refill_on_death(self):
        m = {"kind": "chest", "x": 2, "y": 1, "wall": "n", "items": KIT, "refill": "death"}
        model = self.model([m])
        chest = (-2, 0, -2)
        self.assertTrue(model.objects[chest].startswith("minecraft:chest"))
        cbs = [model.objects[-2, y, -2] for y in (-2, -3, -4, -5)]
        self.assertTrue(cbs[0].startswith("minecraft:repeating_command_block[facing=down]{Command:'"))
        self.assertIn("execute if entity @a[scores={mcgen.deaths.lv=1..}] run data merge block ~ ~2 ~ "
                      '{Items:[{Slot:0b,id:"minecraft:stone_sword",count:1}', cbs[0])
        self.assertIn("conditional=true", cbs[1])
        self.assertIn("scoreboard players reset @a[scores={mcgen.deaths.lv=1..}] mcgen.deaths.lv", cbs[1])
        self.assertIn("at @e[type=minecraft:marker,tag=mcgen.dest.lv,limit=1] run spawnpoint @s ~ ~ ~", cbs[2])
        self.assertIn("tag @a[distance=..6,tag=!mcgen.spawn.lv] add mcgen.spawn.lv", cbs[3])
        for p in [(-2, y, -2) for y in (-2, -3, -4, -5)]:
            self.assertNotIn(p, model.shell)
        ctx = RuleContext("lv", "mcgen", (0, 0, 0), markers=[m])
        self.assertEqual(Objects().on_start(ctx), ["scoreboard objectives add mcgen.deaths.lv deathCount",
                                                   "scoreboard players reset * mcgen.deaths.lv"])
        self.assertEqual(Objects().on_reset(ctx), ["execute as @a[tag=mcgen.spawn.lv] at @s run spawnpoint @s ~ ~ ~",
                                                   "tag @a remove mcgen.spawn.lv",
                                                   "scoreboard objectives remove mcgen.deaths.lv"])

    def test_no_refill_no_hooks(self):
        ctx = RuleContext("lv", "mcgen", (0, 0, 0), markers=[{"kind": "chest", "x": 2, "y": 1, "items": KIT}])
        self.assertEqual((Objects().on_start(ctx), Objects().on_reset(ctx)), ([], []))

    def test_quotes_in_refill_command(self):
        m = {"kind": "chest", "x": 2, "y": 1, "wall": "n", "refill": "death",
             "items": [{"item": "bread", "components": {"minecraft:item_name": "Bob's bread"}}]}
        cb = self.model([m]).objects[-2, -2, -2]
        self.assertIn("Bob\\'s bread", cb)

    def test_book_in_chest(self):
        model = self.model([{"kind": "book", "x": 2, "y": 1, "in": "chest", "wall": "n", **BOOK}])
        self.assertIn('Items:[{Slot:13b,id:"minecraft:written_book"', model.objects[-2, 0, -2])

    def test_plain_chest_anchor_ignored(self):
        plain = build_model(MapData(rows=ROWS), merge_palette(None))
        self.assertEqual(self.model([{"kind": "chest", "glyph": "C", "x": 2, "y": 1}]).objects, plain.objects)

    def test_split_page(self):
        pages = split_page("word " * 100, size=50)
        self.assertTrue(all(len(p) <= 50 for p in pages))
        self.assertEqual(" ".join(pages).split(), ["word"] * 100)
        self.assertEqual(split_page(""), [""])

    def test_exporter_with_other_rules(self):
        out, _ = place(desc(start={"book": BOOK, "kit": KIT}))
        model = build_model(MapData(rows=ROWS), merge_palette(None), scale=2)
        exp = export_model(model, "lv", markers=out, options={
            "rules": ["underground", "materials", "start_teleport", "locks", "monsters", "objects"]})
        lines = [ln for f in exp.functions for ln in f.lines]
        self.assertTrue(any("minecraft:lectern[" in ln for ln in lines))
        self.assertTrue(any('id:"minecraft:stone_sword"' in ln for ln in lines))


if __name__ == "__main__":
    unittest.main()
