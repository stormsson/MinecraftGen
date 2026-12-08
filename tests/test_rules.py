import unittest

from mcexport.datapack import export_model
from mcexport.palette import merge_palette
from mcexport.voxels import build_model
from rules import RuleContext, collect
from rules.start_teleport import StartTeleport
from tests.test_export import ROOM, mapdata


class RulesTest(unittest.TestCase):
    def test_unknown_rule(self):
        with self.assertRaises(ValueError):
            collect(["nope"], RuleContext("x", "mcgen", (0, 0, 0)))

    def test_start_teleport_lines(self):
        ctx = RuleContext("room", "mcgen", (-3, 0, 4))
        start = StartTeleport().on_start(ctx)
        self.assertIn("kill @e[type=minecraft:marker,tag=mcgen.dest.room]", start)
        self.assertIn("kill @e[type=minecraft:marker,tag=mcgen.pad.room]", start)
        self.assertTrue(any('command_block[facing=down]{Command:"clear @p"}' in ln for ln in start))
        self.assertTrue(any('chain_command_block[facing=down]{Command:"tp @p @e[type=minecraft:marker,'
                            'tag=mcgen.dest.room,limit=1]",auto:1b}' in ln for ln in start))
        self.assertTrue(all("positioned ^ ^ ^5" in ln for ln in start[6:10]))
        self.assertIn('summon minecraft:marker ~ ~ ~ {Tags:["mcgen","mcgen.lobby.room"]}', start)
        keep = StartTeleport().on_start(RuleContext("room", "mcgen", (0, 0, 0), options={"start_clear_inventory": False}))
        self.assertFalse(any("clear @p" in ln for ln in keep))
        self.assertTrue(any('command_block{Command:"tp @p' in ln for ln in keep))
        reset = StartTeleport().on_reset(ctx)
        self.assertIn("kill @e[type=minecraft:marker,tag=mcgen.lobby.room]", reset)
        self.assertIn("execute at @e[type=minecraft:marker,tag=mcgen.pad.room] run setblock ~ ~-2 ~ minecraft:dirt", reset)
        self.assertIn("execute at @e[type=minecraft:marker,tag=mcgen.pad.room] run setblock ~ ~-1 ~ minecraft:grass_block", reset)
        built = StartTeleport().on_built(ctx)
        self.assertEqual(built, ['summon minecraft:marker ~-2.5 ~ ~4.5 {Tags:["mcgen","mcgen.dest.room"]}'])

    def test_victory_at_exit(self):
        model = build_model(mapdata(ROOM), merge_palette(None))
        exit_ = next((x, y) for y, row in enumerate(ROOM.splitlines()) for x, g in enumerate(row) if g == ">")
        marker = {"kind": "exit", "x": exit_[0], "y": exit_[1], "title": "Victory!", "lines": ["Well done!"]}
        ctx = RuleContext("room", "mcgen", (0, 0, 0), markers=[marker], options={"scale": 1})
        StartTeleport().transform(model, ctx)
        blocks = sorted(((p, b) for p, b in model.objects.items() if "command_block" in b), key=lambda pb: -pb[0][1])
        self.assertEqual(len(blocks), 5)   # subtitle, title, ending text, sound, teleport
        self.assertIn("repeating_command_block", blocks[0][1])
        self.assertTrue(all("conditional=true" in b for _, b in blocks[1:]))
        self.assertIn("positioned ~ ~2 ~", blocks[0][1])
        self.assertIn("positioned ~ ~6 ~", blocks[4][1])
        self.assertIn("tp @s @e[type=minecraft:marker,tag=mcgen.lobby.room,limit=1]", blocks[4][1])
        self.assertIn("Well done!", blocks[2][1])
        self.assertEqual(len({(p[0], p[2]) for p, _ in blocks}), 1)   # one column under the exit
        # no exit marker: nothing
        model2 = build_model(mapdata(ROOM), merge_palette(None))
        StartTeleport().transform(model2, RuleContext("room", "mcgen", (0, 0, 0)))
        self.assertFalse(any("command_block" in b for b in model2.objects.values()))

    def test_exporter_calls_hooks(self):
        model = build_model(mapdata(ROOM), merge_palette(None))
        funcs = {f.path: f.lines for f in export_model(model, "room").functions}
        self.assertIn("function mcgen:room/rules/start", funcs["room/start"])
        self.assertLess(funcs["room/start"].index("function mcgen:room/rules/start"),
                        funcs["room/start"].index("schedule function mcgen:room/wait 1t"))
        self.assertIn("run function mcgen:room/rules/built", funcs["room/done"][0])
        self.assertTrue(funcs["room/done"][1].startswith("forceload remove") or "forceload remove" in funcs["room/done"][1])

    def test_no_rules(self):
        model = build_model(mapdata(ROOM), merge_palette(None))
        funcs = {f.path: f.lines for f in export_model(model, "room", options={"rules": []}).functions}
        self.assertNotIn("room/rules/start", funcs)
        self.assertFalse(any("rules" in ln for ln in funcs["room/done"]))


if __name__ == "__main__":
    unittest.main()


class MaterialsTest(unittest.TestCase):
    def build(self, text, generator="basic", seed=1, theme="auto"):
        from rules.materials import Materials
        model = build_model(mapdata(text), merge_palette(None))
        ctx = RuleContext("room", "mcgen", (0, 0, 0), seed=seed, generator=generator, options={"theme": theme})
        Materials().transform(model, ctx)
        return model

    def test_theme_choice(self):
        from rules.materials import theme_for
        ctx = lambda g, t="auto": RuleContext("r", "mcgen", (0, 0, 0), generator=g, options={"theme": t})  # noqa: E731
        self.assertEqual(theme_for(ctx("basic_lava")), "dungeon")
        self.assertEqual(theme_for(ctx("cave_pools_water")), "cave")
        self.assertEqual(theme_for(ctx("chaotic_city")), "fortress")
        self.assertEqual(theme_for(ctx("forest_prefabs")), "nature")
        self.assertEqual(theme_for(ctx("basic", "cave")), "cave")
        with self.assertRaises(ValueError):
            theme_for(ctx("basic", "lava_land"))

    def test_deterministic_and_varied(self):
        a = self.build(ROOM * 1, seed=7)
        b = self.build(ROOM * 1, seed=7)
        self.assertEqual(a.shell, b.shell)
        from rules.materials import THEMES
        walls = {a.shell[p] for p, r in a.roles.items() if r == "wall"}
        self.assertTrue(walls <= {blk for blk, _ in THEMES["dungeon"]["wall"]} | {
            "minecraft:polished_andesite", "minecraft:chiseled_stone_bricks"})

    def test_accents_and_untouched(self):
        m = self.build(ROOM)
        # base course: wall block at y=0 next to the room
        self.assertEqual(m.shell[-1, 0, 0], "minecraft:polished_andesite")
        self.assertEqual(m.shell[0, -1, 0], "minecraft:emerald_block")  # entrance floor untouched
        self.assertTrue(all(m.shell[p] == "minecraft:glowstone" for p, r in m.roles.items() if r == "light"))
        # inner corner of the room (wall block at -1,-1): both visible neighbours, above the base course
        self.assertEqual(m.shell[0, 1, -1], "minecraft:chiseled_stone_bricks")
        self.assertEqual(m.shell[-1, 1, 0], "minecraft:chiseled_stone_bricks")
        self.assertNotEqual(m.shell[1, 1, -1], "minecraft:chiseled_stone_bricks")

    def test_exporter_runs_transform(self):
        model = build_model(mapdata(ROOM), merge_palette(None))
        plain = export_model(model, "room", options={"rules": []})
        styled = export_model(model, "room", options={"rules": ["materials"]}, meta={"seed": 3, "generator": "maze"})
        self.assertNotEqual(plain.functions, styled.functions)
        self.assertEqual(model.shell[-1, 0, 0], "minecraft:stone_bricks")  # caller's model not changed


class UndergroundTest(unittest.TestCase):
    def model(self, text=ROOM, **opts):
        from rules.underground import Underground
        model = build_model(mapdata(text), merge_palette(None))
        Underground().transform(model, RuleContext("room", "mcgen", (0, 0, 0), options=opts))
        return model

    def test_shift_and_stairs(self):
        m = self.model()
        top = max(y for (x, y, z), r in m.roles.items() if r not in ("stair", "air"))
        self.assertEqual(top, -3)  # cover 2: surface block (-1) and one more (-2) above the top
        shift = m.notes["underground"]["shift"]
        self.assertEqual(m.anchor_y, -shift)
        self.assertEqual(m.shell[0, -1 - shift, 0], "minecraft:emerald_block")
        stairs = sorted((p, b) for p, b in m.shell.items() if "stairs" in b)
        self.assertEqual(len(stairs), shift)
        (x, y, z), block = stairs[-1]
        self.assertEqual(y, -1)  # last step at the surface
        self.assertIn("facing=east", block)  # most open floor east of '<' in ROOM
        for (sx, sy, sz), _ in stairs:  # headroom above every step
            for yy in range(sy + 1, sy + 4):
                self.assertEqual(m.shell[sx, yy, sz], "minecraft:air")

    def test_stairs_as_wide_as_scale(self):
        from rules.underground import Underground
        model = build_model(mapdata(ROOM), merge_palette(None), scale=2)
        Underground().transform(model, RuleContext("room", "mcgen", (0, 0, 0)))
        shift = model.notes["underground"]["shift"]
        stairs = sorted(p for p, b in model.shell.items() if "stairs" in b)
        self.assertEqual(len(stairs), 2 * shift)
        self.assertEqual({z for _, _, z in stairs}, {0, 1})  # both rows of the 2x2 '<'
        self.assertEqual(min(x for x, _, _ in stairs), 2)    # first step right after the '<' cell
        ctx = RuleContext("room", "mcgen", (0, model.anchor_y, 0), model=model)
        self.assertEqual(StartTeleport().on_built(ctx),
                         [f'summon minecraft:marker ~1 ~{model.anchor_y} ~1 {{Tags:["mcgen","mcgen.dest.room"]}}'])

    def test_stairs_do_not_go_through_doors(self):
        # east of '<' is a door, then a long corridor; south is a short open room
        from rules.underground import Underground
        text = "#########\n#<+.....#\n#.#######\n#.#\n###\n"
        m = build_model(mapdata(text), merge_palette(None))
        walls = {p for p, r in m.roles.items() if r == "wall"}   # door lintels are walls already
        Underground().transform(m, RuleContext("room", "mcgen", (0, 0, 0)))
        self.assertNotEqual(m.notes["underground"]["stairs"], "east")
        shift = m.notes["underground"]["shift"]
        walls = {(x, y - shift, z) for x, y, z in walls}
        supports = [p for p, b in m.shell.items()
                    if b == "minecraft:stone_bricks" and m.roles[p] == "wall" and p not in walls]
        door_cols = {(x, z) for x, _, z in m.doors}
        self.assertFalse(any((x, z) in door_cols and y > min(yy for _, yy, _ in m.doors) - 1
                             for x, y, z in supports))
        self.assertTrue(m.doors)  # the door is still there

    def test_surface_maps_stay(self):
        m = self.model(",,,,\n,<,,\n,,,,\n")
        self.assertNotIn("underground", m.notes)
        self.assertNotIn("underground", self.model(underground=False).notes)

    def test_check_and_abort(self):
        model = build_model(mapdata(ROOM), merge_palette(None))
        funcs = {f.path: f.lines for f in export_model(model, "room", options={"rules": ["underground"]}).functions}
        check = funcs["room/rules/check"]
        self.assertTrue(any("if block" in ln and "minecraft:water" in ln for ln in check))
        self.assertTrue(any("Pos[1]" in ln for ln in check))
        self.assertIn("execute if score #room.fail mcgen matches 1.. run return run function mcgen:room/abort",
                      funcs["room/wait"])
        self.assertLess(funcs["room/wait"].index("execute if score #room.fail mcgen matches 1.. run return run function mcgen:room/abort"),
                        funcs["room/wait"].index("function mcgen:room/build_0"))
        self.assertIn("kill @e[type=minecraft:marker,tag=mcgen.room]", funcs["room/abort"])
