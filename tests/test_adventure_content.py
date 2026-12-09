"""Phases (behind / before a lock), bosses, item and loot placement, and localized key texts."""
import random
import unittest

from mcexport.mapread import MapData, parse_rows
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from postprocess.checks import check_level
from postprocess.items import place_items
from postprocess.locks import key_texts, place_locks
from postprocess.mapinfo import analyse
from postprocess.monsters import place_monsters, story_filter
from rules import RuleContext
from rules.locks import key_item
from rules.monsters import Monsters
from rules.objects import chest_items

# three rooms in a row: A (start) | red door | B | blue door | C (exit)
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
LOCKS = [{"kind": "lock", "id": "red_door", "source": "red_door", "x": 10, "y": 3, "color": "red"},
         {"kind": "lock", "id": "blue_door", "source": "blue_door", "x": 20, "y": 3, "color": "blue"}]


def room(c):
    return "A" if c[0] < 10 else "B" if c[0] < 20 else "C"


def desc(content=(), **top):
    return {"schema_version": 1, "title": "T", "audience": "kids", "language": "it",
            "content": list(content), **top}


class StoryFilterTest(unittest.TestCase):
    def cells(self, **e):
        info = analyse(ROWS)
        ok = story_filter(info, LOCKS, {"id": "x", **e}, [])
        return {room(c) for c in info.dist if ok(c) and info.glyph(c) != "+"}

    def test_phases(self):
        self.assertEqual(self.cells(before="red_door"), {"A"})
        self.assertEqual(self.cells(behind="red_door", before="blue_door"), {"B"})
        self.assertEqual(self.cells(behind="blue_door"), {"C"})
        self.assertEqual(self.cells(), {"A", "B", "C"})

    def test_lock_not_placed_is_ignored(self):
        warn = []
        info = analyse(ROWS)
        ok = story_filter(info, [], {"id": "x", "behind": "red_door"}, warn)
        self.assertTrue(ok(info.start))
        self.assertIn("'behind' ignored", warn[0])


class MonsterPhasesTest(unittest.TestCase):
    def place(self, content, seed=1):
        return place_monsters(analyse(ROWS), desc(content), [dict(m) for m in LOCKS], random.Random(seed),
                              {"safe_radius": 3, "spacing": 2})

    def test_monsters_per_phase(self):
        content = [{"id": "a", "tool": "monster", "mob": "zombie", "before": "red_door"},
                   {"id": "b", "tool": "monster", "mob": "skeleton", "behind": "red_door", "before": "blue_door"},
                   {"id": "c", "tool": "monster", "mob": "stray", "behind": "blue_door"}]
        for seed in range(5):
            out, warn = self.place(content, seed)
            self.assertEqual(warn, [])
            where = {m["id"]: room((m["x"], m["y"])) for m in out if m.get("kind") == "monster"}
            self.assertEqual(where, {"a": "A", "b": "B", "c": "C"})

    def test_boss(self):
        special = {"id": "crown", "tool": "special_item", "item": "golden_helmet", "name": "Corona",
                   "lore": ["Il trofeo"], "glint": True, "in": "drop"}
        boss = {"id": "king", "tool": "boss", "mob": "skeleton", "name": "Il Re", "health": 80,
                "behind": "blue_door", "drops": ["crown", {"item": "diamond", "count": 2}]}
        out, warn = self.place([boss, special])
        self.assertEqual(warn, [])
        m = next(m for m in out if m.get("id") == "king")
        self.assertEqual(room((m["x"], m["y"])), "C")
        self.assertEqual((m["kind"], m["count"], m["boss"], m["health"]), ("monster", 1, True, 80))
        crown, diamond = m["drops"]
        self.assertEqual(crown["item"], "minecraft:golden_helmet")
        self.assertEqual(crown["components"]["minecraft:item_name"], "Corona")
        self.assertTrue(crown["components"]["minecraft:enchantment_glint_override"])
        self.assertEqual(diamond, {"item": "minecraft:diamond", "count": 2})


class ItemsTest(unittest.TestCase):
    def place(self, d, seed=1):
        return place_items(analyse(ROWS), d, [dict(m) for m in LOCKS], random.Random(seed))

    def test_entries_in_their_phase(self):
        content = [
            {"id": "sword", "tool": "special_item", "item": "iron_sword", "name": "Spada", "lore": ["Per te"],
             "before": "red_door"},
            {"id": "arrows", "tool": "item", "item": "arrow", "count": 32, "in": "barrel",
             "behind": "red_door", "before": "blue_door"},
            {"id": "book2", "tool": "book", "title": "Fase 2", "pages": ["Ciao"], "in": "lectern",
             "behind": "red_door", "before": "blue_door"},
        ]
        out, warn = self.place(desc(content))
        self.assertEqual(warn, [])
        by_id = {m["id"]: m for m in out if m.get("source") in ("sword", "arrows", "book2")}
        self.assertEqual({k: room((m["x"], m["y"])) for k, m in by_id.items()}, {"sword": "A", "arrows": "B", "book2": "B"})
        self.assertEqual(by_id["sword"]["items"][0]["components"]["minecraft:item_name"], "Spada")
        self.assertEqual(by_id["arrows"]["container"], "barrel")
        self.assertEqual(by_id["arrows"]["items"], [{"item": "minecraft:arrow", "count": 32}])
        self.assertEqual(by_id["book2"]["kind"], "book")
        for m in by_id.values():
            self.assertIn(m["wall"], analyse(ROWS).wall_sides((m["x"], m["y"])))
        self.assertEqual(check_level(ROWS, out + [{"kind": "key", "x": 5, "y": 5, "color": "red"},
                                                   {"kind": "key", "x": 15, "y": 5, "color": "blue"}]), [])

    def test_loot_filler(self):
        loot = {"amount": "few", "items": [{"item": "bread", "count": 3}, {"item": "potion", "potion": "healing"},
                                           {"item": "torch", "count": 8}]}
        out, warn = self.place(desc(loot=loot))
        chests = [m for m in out if m.get("source") == "loot"]
        self.assertEqual(len(chests), 3)
        for c in chests:
            self.assertTrue(2 <= len(c["items"]) <= 3)
        self.assertEqual(out, self.place(desc(loot=loot))[0])          # seeded

    def test_required_without_cell_fails(self):
        from postprocess.monsters import PlacementError
        e = {"id": "x", "tool": "item", "item": "stone", "in_room": "treasure", "required": True}
        with self.assertRaises(PlacementError):
            self.place(desc([e]))


class KeyTextTest(unittest.TestCase):
    def test_language_defaults_and_own_words(self):
        self.assertEqual(key_texts("red", {}, "it"), {"name": "Chiave rossa", "lore": ["Apre la porta rossa"]})
        self.assertEqual(key_texts("blue", {}, "en"), {"name": "Blue key", "lore": ["Opens the blue door"]})
        self.assertEqual(key_texts("yellow", {"name": "Chiave Gialla", "lore": ["Più su"]}, "it"),
                         {"name": "Chiave Gialla", "lore": ["Più su"]})

    def test_key_markers_carry_the_texts(self):
        d = desc([{"id": "red_door", "tool": "colored_lock", "color": "red", "required": True,
                   "key": {"spare": True}}])
        out, _ = place_locks(analyse(ROWS), d, [], random.Random(1))
        keys = [m for m in out if m["kind"] == "key"]
        self.assertEqual(len(keys), 2)
        self.assertTrue(all(k["name"] == "Chiave rossa" for k in keys))

    def test_rule_writes_accents_and_quotes(self):
        ctx = RuleContext("lv", "mcgen", (0, 0, 0))
        item = key_item(ctx, "yellow", {"name": 'La "Chiave" d\'oro', "lore": ["Apre la porta più alta"]})
        self.assertIn('"minecraft:item_name":{text:"La \\"Chiave\\" d\'oro",color:"yellow"}', item)
        self.assertIn('{text:"Apre la porta più alta",color:"gray",italic:false}', item)
        json_ctx = RuleContext("lv", "mcgen", (0, 0, 0), options={"locks_text": "json"})
        item = key_item(json_ctx, "red", {"name": "Chiave d'oro", "lore": ["Più"]})
        self.assertIn('"minecraft:item_name":\'{"text":"Chiave d\\\'oro","color":"red"}\'', item)
        self.assertIn('Più', item)


class RuleNbtTest(unittest.TestCase):
    def test_boss_health_and_drop(self):
        model = build_model(MapData(rows=ROWS), merge_palette(None), scale=1)
        drop = {"item": "minecraft:golden_helmet", "count": 1,
                "components": {"minecraft:item_name": "Corona", "minecraft:lore": [{"text": "è", "italic": False}]}}
        marker = {"kind": "monster", "id": "king", "x": 25, "y": 2, "mob": "minecraft:skeleton", "count": 1,
                  "name": "Il Re", "boss": True, "health": 80, "drops": [drop, {"item": "diamond"}]}
        Monsters().transform(model, RuleContext("lv", "mcgen", (0, 0, 0), markers=[marker], options={"scale": 1}))
        (_, nbt), = model.summons
        self.assertIn('attributes:[{id:"minecraft:max_health",base:80.0}],Health:80.0f', nbt)
        self.assertIn('mainhand:{id:"minecraft:bow",count:1}', nbt)
        self.assertIn('offhand:{id:"minecraft:golden_helmet",count:1,components:{"minecraft:item_name":"Corona",'
                      '"minecraft:lore":[{"text":"è","italic":false}]}}', nbt)
        self.assertIn("drop_chances:{mainhand:0.0f,offhand:2.0f}", nbt)
        self.assertTrue(any("drops only its first stack" in w for w in model.warnings))

    def test_chest_components_lists(self):
        out = chest_items([{"item": "bow", "components": {"minecraft:lore": ["a", "b"],
                                                          "minecraft:enchantment_glint_override": True}}])
        self.assertIn('"minecraft:lore":["a","b"]', out)
        self.assertIn('"minecraft:enchantment_glint_override":true', out)


if __name__ == "__main__":
    unittest.main()
