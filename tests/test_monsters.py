import random
import unittest

from mcexport.datapack import export_model
from mcexport.mapread import MapData, parse_rows
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from postprocess.mapinfo import analyse
from postprocess.monsters import PlacementError, place_monsters
from rules import RuleContext
from rules.monsters import Monsters

# long hall: '<' on the left, '>' on the right, a side room below through a door, one M anchor
LEVEL = """\
##############################
#<...........................#
#............................#
#...........................>#
###############+##############
          #.........#
          #....M....#
          #.........#
          ###########
"""
ROWS = parse_rows(LEVEL)
M_ANCHOR = {"glyph": "M", "kind": "mob", "x": 15, "y": 6}


def desc(content=(), **top):
    return {"schema_version": 1, "title": "T", "audience": "kids", "content": list(content), **top}


def place(d, markers=(), seed=1, **opt):
    return place_monsters(analyse(ROWS), d, list(markers), random.Random(seed), opt)


def spots(markers):
    return [m for m in markers if m.get("kind") == "monster" and m.get("mob")]


class MapInfoTest(unittest.TestCase):
    def test_analysis(self):
        info = analyse(ROWS)
        self.assertEqual((info.start, info.exit), ((1, 1), (28, 3)))
        self.assertEqual(info.dist[28, 3], 29)
        self.assertIn((15, 1), info.path)
        self.assertNotIn((15, 6), info.path)
        self.assertNotEqual(info.zone[15, 6], info.zone[1, 1])   # the door splits zones
        self.assertNotIn((15, 4), info.zone)                     # doors have no zone
        self.assertEqual(info.openness((5, 2)), 8)
        self.assertEqual(info.wall_sides((1, 1)), ["n", "w"])

    def test_deep_water_is_walkable(self):
        info = analyse(parse_rows("#########\n#<.www.>#\n#########\n"))
        self.assertEqual(info.dist[7, 1], 6)                  # swims across
        self.assertTrue(info.walkable((4, 1)))
        self.assertFalse(info.can_hold_item((4, 1)))
        self.assertTrue(info.can_hold_item((2, 1)))

    def test_no_entrance(self):
        with self.assertRaises(ValueError):
            analyse(["###", "#.#", "###"])


class PlacementTest(unittest.TestCase):
    def test_named_monster_fills_anchor(self):
        e = {"id": "guard", "tool": "monster", "mob": "skeleton", "count": 2, "name": "Bone guard"}
        out, warn = place(desc([e]), [M_ANCHOR])
        m = spots(out)
        self.assertEqual(len(m), 1)
        self.assertEqual((m[0]["x"], m[0]["y"], m[0]["glyph"]), (15, 6, "M"))
        self.assertEqual((m[0]["mob"], m[0]["count"], m[0]["name"], m[0]["source"]),
                         ("minecraft:skeleton", 2, "Bone guard", "guard"))
        self.assertEqual(warn, [])

    def test_side_path(self):
        e = {"id": "g", "tool": "monster", "mob": "zombie", "path": "side"}
        out, _ = place(desc([e]))
        (m,) = spots(out)
        self.assertGreaterEqual(m["y"], 5)          # in the side room, not the hall

    def test_main_path(self):
        e = {"id": "g", "tool": "monster", "mob": "zombie", "path": "main"}
        (m,) = spots(place(desc([e]))[0])
        self.assertIn((m["x"], m["y"]), analyse(ROWS).path)

    def test_safe_radius(self):
        out, _ = place(desc(monsters={"amount": "many", "mobs": ["zombie"]}), seed=3)
        info = analyse(ROWS)
        for m in spots(out):
            self.assertGreaterEqual(info.dist[m["x"], m["y"]], 10)
            self.assertGreater(max(abs(m["x"] - 28), abs(m["y"] - 3)), 1)   # not next to '>'

    def test_spacing_limits_groups(self):
        out, warn = place(desc(monsters={"amount": "many", "mobs": ["zombie"]}))
        pts = [(m["x"], m["y"]) for m in spots(out)]
        for i, a in enumerate(pts):
            for b in pts[i + 1:]:
                self.assertGreaterEqual(max(abs(a[0] - b[0]), abs(a[1] - b[1])), 6)
        self.assertTrue(any("room for" in w for w in warn))

    def test_filler_counts_for_kids(self):
        out, _ = place(desc(monsters={"amount": "few", "mobs": ["spider", "slime"]}))
        self.assertEqual(len(spots(out)), 3)
        for m in spots(out):
            self.assertIn(m["mob"], ("minecraft:spider", "minecraft:slime"))
            self.assertIn(m["count"], (1, 2))

    def test_seeded(self):
        d = desc(monsters={"amount": "few", "mobs": ["spider", "slime"]})
        self.assertEqual(place(d, seed=7)[0], place(d, seed=7)[0])

    def test_required_cannot_place(self):
        e = {"id": "boss_guard", "tool": "monster", "mob": "zombie", "in_room": "boss", "required": True}
        with self.assertRaises(PlacementError):
            place(desc([e]))

    def test_optional_cannot_place(self):
        e = {"id": "g", "tool": "monster", "mob": "zombie", "in_room": "boss"}
        out, warn = place(desc([e]))
        self.assertEqual(spots(out), [])
        self.assertIn("skipped", warn[0])

    def test_unsupported_constraint_warns(self):
        lock = {"id": "red_door", "tool": "colored_lock", "color": "red"}
        e = {"id": "g", "tool": "monster", "mob": "zombie", "behind": "red_door"}
        _, warn = place(desc([lock, e]))
        self.assertTrue(any("'behind' is not supported yet" in w for w in warn))

    def test_input_markers_unchanged(self):
        anchor = dict(M_ANCHOR)
        place(desc([{"id": "g", "tool": "monster", "mob": "zombie"}]), [anchor])
        self.assertEqual(anchor, M_ANCHOR)


class MonstersRuleTest(unittest.TestCase):
    def model(self, markers, scale=1):
        model = build_model(MapData(rows=ROWS), merge_palette(None), scale=scale)
        Monsters().transform(model, RuleContext("lv", "mcgen", (0, 0, 0), markers=markers,
                                                options={"scale": scale}))
        return model

    def test_spawner_removed(self):
        plain = build_model(MapData(rows=ROWS), merge_palette(None))
        self.assertTrue(any("spawner" in b for b in plain.shell.values()))
        m = self.model([M_ANCHOR])
        self.assertFalse(any("spawner" in b for b in m.shell.values()))
        self.assertEqual(m.summons, [])

    def test_summons(self):
        marker = {**M_ANCHOR, "kind": "monster", "mob": "minecraft:skeleton", "count": 2, "name": 'Bob "B"'}
        m = self.model([marker], scale=2)
        self.assertEqual(len(m.summons), 2)
        (p1, e1), (p2, _) = m.summons
        self.assertNotEqual(p1, p2)                    # spread over the cell's blocks
        self.assertTrue(e1.startswith("minecraft:skeleton{PersistenceRequired:1b"))
        self.assertIn('Tags:["mcgen","mcgen.mob.lv"]', e1)
        self.assertIn('CustomName:"Bob \\"B\\"",CustomNameVisible:1b', e1)

    def test_count_capped(self):
        marker = {"kind": "monster", "x": 20, "y": 2, "mob": "slime", "count": 50}
        m = self.model([marker])
        self.assertEqual(len(m.summons), 5)
        self.assertIn("Size:1", m.summons[0][1])

    def test_reset_kills_tagged(self):
        ctx = RuleContext("lv", "mcgen", (0, 0, 0))
        self.assertEqual(Monsters().on_reset(ctx), ["kill @e[tag=mcgen.mob.lv]"])
        self.assertEqual(Monsters().on_start(ctx), Monsters().on_reset(ctx))

    def test_exporter_with_other_rules(self):
        marker = {**M_ANCHOR, "kind": "monster", "mob": "minecraft:zombie", "count": 1}
        model = build_model(MapData(rows=ROWS), merge_palette(None), scale=2)
        exp = export_model(model, "lv", markers=[marker],
                           options={"rules": ["underground", "materials", "start_teleport", "locks", "monsters"]})
        lines = [ln for f in exp.functions for ln in f.lines]
        self.assertTrue(any(ln.startswith("summon minecraft:zombie") for ln in lines))
        self.assertFalse(any("spawner" in ln for ln in lines))
        self.assertTrue(any("kill @e[tag=mcgen.mob.lv]" in ln for ln in lines))


if __name__ == "__main__":
    unittest.main()
