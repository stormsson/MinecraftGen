"""Exporter tests: map -> voxels -> commands, checked with a tiny command interpreter."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from mcexport.__main__ import main
from mcexport.config import datapack_dir
from mcexport.datapack import block_commands, export_model, fixed_origin, pack_mcmeta, split_parts, write_datapack
from mcexport.mapread import MapData, parse_rows, read_map
from mcexport.mesh import boxes
from mcexport.palette import merge_palette
from mcexport.voxels import build_model

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.txt"))
PAL = merge_palette(None)
AIR = "minecraft:air"
OPEN = (AIR, "minecraft:light[level=15]")    # fill_light: invisible light at head height
COORD = r"~(-?\d*)"
CMD = re.compile(rf"^(fill|setblock) {COORD} {COORD} {COORD}(?: {COORD} {COORD} {COORD})? (\S+)$")


def run(commands):
    """Apply fill/setblock lines to a dict world, origin 0. Returns (world, order of writes)."""
    world, order = {}, []
    for cmd in commands:
        if cmd.startswith(("place feature", "summon")):
            continue
        m = CMD.match(cmd)
        assert m, cmd
        nums = [int(v) if v else 0 for v in m.groups()[1:7] if v is not None]
        a = nums[:3]
        b = nums[3:] if len(nums) == 6 else a
        for x in range(a[0], b[0] + 1):
            for y in range(a[1], b[1] + 1):
                for z in range(a[2], b[2] + 1):
                    world[x, y, z] = m.group(8)
                    order.append(((x, y, z), m.group(8)))
    return world, order


def mapdata(text, heights=None):
    rows = parse_rows(text)
    h = [[int(c) for c in ln] for ln in heights.strip("\n").split("\n")] if heights else None
    return MapData(rows=rows, heights=h)


ROOM = """\
#######
#<..~.#
#.ww..+
#..l.>#
#######
"""


class MeshTest(unittest.TestCase):
    def test_exact_cover_and_limit(self):
        vox = {(x, y, z): "a" if (x + z) % 3 else "b" for x in range(9) for y in range(4) for z in range(7)}
        for limit in (1, 5, 32768):
            got = {}
            for a, b, block in boxes(vox, limit):
                vol = (b[0] - a[0] + 1) * (b[1] - a[1] + 1) * (b[2] - a[2] + 1)
                self.assertLessEqual(vol, limit)
                for x in range(a[0], b[0] + 1):
                    for y in range(a[1], b[1] + 1):
                        for z in range(a[2], b[2] + 1):
                            self.assertNotIn((x, y, z), got)
                            got[x, y, z] = block
            self.assertEqual(got, vox)

    def test_merges_solid_block(self):
        vox = {(x, y, z): "s" for x in range(10) for y in range(3) for z in range(4)}
        self.assertEqual(len(list(boxes(vox))), 1)


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.model = build_model(mapdata(ROOM), PAL)
        self.world, self.order = run(c for c, _ in block_commands(self.model, 32768))

    def at(self, x, y, z):
        return self.world.get((x, y, z))

    def test_anchor_is_entrance(self):
        self.assertEqual(self.model.anchor, (1, 1))
        self.assertEqual(self.at(0, -1, 0), "minecraft:emerald_block")
        self.assertEqual(self.at(0, 0, 0), AIR)
        self.assertIn(self.at(0, 1, 0), OPEN)

    def test_commands_reproduce_model(self):
        expect = {**self.model.shell, **self.model.liquids, **self.model.objects, **self.model.doors}
        self.assertEqual(self.world, expect)

    def test_walls_and_ceiling(self):
        h = PAL["interior_height"]
        self.assertEqual(self.at(-1, 0, 0), "minecraft:stone_bricks")       # wall west of '<'
        self.assertEqual(self.at(-1, h, 0), "minecraft:stone_bricks")
        ceil = {self.at(x, h, z) for x in range(0, 5) for z in range(0, 3)}
        self.assertTrue(ceil <= {"minecraft:stone_bricks", "minecraft:glowstone"}, ceil)
        self.assertIn("minecraft:glowstone", ceil)

    def test_fill_light(self):
        lights = [p for p, b in self.model.shell.items() if b == "minecraft:light[level=15]"]
        self.assertTrue(lights)
        s = PAL["fill_light"]["spacing"]
        for i, (x, y, z) in enumerate(lights):
            self.assertEqual(y, 1)                                      # head height, floor at -1
            self.assertEqual(self.model.roles[x, y, z], "air")          # rules may build over it
            for (x2, _, z2) in lights[i + 1:]:
                self.assertGreaterEqual(max(abs(x - x2), abs(z - z2)), s)
        # default spacing 1: a light over every floor column under a ceiling (light 14 at the feet)
        doors = {(x, z) for x, _, z in self.model.doors}
        floors = {(x, z) for (x, y, z), r in self.model.roles.items() if r == "floor" and y == -1} - doors
        self.assertEqual(floors - {(x, z) for x, _, z in lights}, set())
        off = build_model(mapdata(ROOM), merge_palette({"fill_light": None}))
        self.assertFalse([b for b in off.shell.values() if b.startswith("minecraft:light")])
        with self.assertRaises(ValueError):
            merge_palette({"fill_light": {"level": 16, "spacing": 4}})

    def test_door(self):
        # '+' at map (6, 2) -> rel (5, 1); walls north and south, so crossed east-west
        self.assertEqual(self.at(5, 0, 1), "minecraft:oak_door[facing=east,half=lower]")
        self.assertEqual(self.at(5, 1, 1), "minecraft:oak_door[facing=east,half=upper]")
        self.assertEqual(self.at(5, 2, 1), "minecraft:stone_bricks")
        lower = next(i for i, (p, b) in enumerate(self.order) if "half=lower" in b)
        upper = next(i for i, (p, b) in enumerate(self.order) if "half=upper" in b)
        self.assertLess(lower, upper)

    def test_liquids(self):
        self.assertEqual(self.at(3, -1, 0), "minecraft:water")   # '~' depth 1
        self.assertEqual(self.at(3, -2, 0), "minecraft:clay")
        for y in (-1, -2, -3):
            self.assertEqual(self.at(1, y, 1), "minecraft:water")  # 'w' depth 3
        self.assertEqual(self.at(1, -4, 1), "minecraft:clay")
        self.assertEqual(self.at(2, -1, 2), "minecraft:lava")
        self.assertEqual(self.at(2, -2, 2), "minecraft:lava")

    def test_liquids_closed(self):
        for (x, y, z), block in self.world.items():
            if block in ("minecraft:water", "minecraft:lava"):
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = self.at(x + dx, y, z + dz)
                    self.assertNotIn(n, (None, AIR), (x, y, z))
                self.assertNotIn(self.at(x, y - 1, z), (None, AIR))


class OutdoorAndHeightTest(unittest.TestCase):
    def test_outdoor_and_auto_ceiling(self):
        text = ",,,,,\n,<ww,\n,,t,,\n"
        model = build_model(mapdata(text), PAL)
        world, _ = run(c for c, _ in block_commands(model, 32768))
        h = PAL["interior_height"]
        for x in range(-1, 4):
            for z in range(-1, 2):
                if (x, z) != (1, 1):  # the tree
                    self.assertEqual(world.get((x, h, z)), AIR, (x, z))
        self.assertEqual(model.features, [((1, 3, 1), "minecraft:oak")])
        self.assertEqual([world[1, y, 1] for y in range(3)], ["minecraft:oak_log"] * 3)
        cmds = [c for c, _ in block_commands(model, 32768)]
        self.assertEqual(cmds[-1], "setblock ~1 ~2 ~1 minecraft:oak_log")  # after place feature

    def test_liquid_at_edge_is_walled(self):
        model = build_model(mapdata("<~\n"), PAL)
        world, _ = run(c for c, _ in block_commands(model, 32768))
        self.assertEqual(world[1, -1, 0], "minecraft:water")
        self.assertEqual(world[2, -1, 0], "minecraft:stone")

    def test_heights(self):
        text = "#####\n#<..#\n#####\n"
        heights = "00000\n00120\n00000\n"
        model = build_model(mapdata(text, heights), PAL)
        world, _ = run(c for c, _ in block_commands(model, 32768))
        h = PAL["interior_height"]
        self.assertEqual(world[0, -1, 0], "minecraft:emerald_block")
        self.assertEqual(world[1, 0, 0], PAL["glyphs"]["."]["floor"])
        self.assertEqual(world[2, 1, 0], PAL["glyphs"]["."]["floor"])
        self.assertEqual(world[2, 2, 0], AIR)
        # the wall next to the highest cell reaches its ceiling row
        self.assertEqual(world[2, 1 + h + 1, -1], "minecraft:stone_bricks")

    def test_read_sidecar(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.txt"
            p.write_text("###\n#<#\n###\n", encoding="utf-8")
            (Path(d) / "m.height.txt").write_text("000\n030\n000\n", encoding="utf-8")
            m = read_map(p)
            self.assertEqual(m.offset(1, 1), 3)
            (Path(d) / "m.json").write_text(json.dumps({"height_file": "missing.txt"}), encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                read_map(p)

    def test_markers(self):
        model = build_model(mapdata("#######\n#<CMBA#\n#.F...#\n#######\n"), PAL)
        cmds = [c for c, _ in block_commands(model, 32768)]
        world, _ = run(cmds)
        self.assertTrue(world[1, 0, 0].startswith("minecraft:chest[facing=south]{LootTable:"))
        self.assertTrue(world[2, -1, 0].startswith("minecraft:spawner{"))
        self.assertEqual(world[2, 0, 0], AIR)
        self.assertEqual(world[4, 0, 0], "minecraft:enchanting_table")
        self.assertEqual(world[1, 0, 1], "minecraft:water_cauldron[level=3]")
        self.assertEqual(cmds[-1], "summon minecraft:vindicator ~3.5 ~ ~0.5 {PersistenceRequired:1b}")
        self.assertEqual(model.warnings, [])

    def test_unknown_glyph(self):
        model = build_model(mapdata("#####\n#<Q.#\n#####\n"), PAL)
        self.assertTrue(any("Q" in w for w in model.warnings))
        strict = merge_palette({"unknown": None})
        with self.assertRaises(ValueError):
            build_model(mapdata("#<Q#\n"), strict)


class ExampleMapsTest(unittest.TestCase):
    def test_examples(self):
        self.assertTrue(EXAMPLES)
        for path in EXAMPLES:
            with self.subTest(path.name):
                model = build_model(read_map(path), PAL)
                cmds = block_commands(model, 32768)
                world, _ = run(c for c, _ in cmds)
                self.assertEqual(world, {**model.shell, **model.liquids, **model.objects, **model.doors})
                exp = export_model(model, path.stem.lower(), options={"max_commands_per_part": 500})
                parts = [f for f in exp.functions if "/part_" in f.path]
                self.assertEqual(len(parts), exp.parts)
                self.assertTrue(all(len(f.lines) <= 500 for f in parts))
                self.assertEqual(sum(len(f.lines) for f in parts), exp.commands)


class DatapackTest(unittest.TestCase):
    def setUp(self):
        self.model = build_model(mapdata(ROOM), PAL)

    def test_split_parts(self):
        cmds = [(f"c{i}", 10) for i in range(25)]
        self.assertEqual([len(p) for p in split_parts(cmds, 10, 10**6)], [10, 10, 5])
        self.assertEqual([len(p) for p in split_parts(cmds, 100, 50)], [5, 5, 5, 5, 5])
        self.assertEqual(split_parts([], 10, 10), [])

    def test_function_chain(self):
        exp = export_model(self.model, "room", options={"max_commands_per_part": 5})
        names = {f.path: f for f in exp.functions}
        self.assertIn("room", names)
        self.assertGreater(exp.parts, 1)
        for i in range(exp.parts):
            nxt = names[f"room/build_{i}"].lines[-1]
            want = f"mcgen:room/build_{i + 1} 1t" if i + 1 < exp.parts else "function mcgen:room/done"
            self.assertIn(want, nxt)
        self.assertTrue(names["room/wait"].lines[-1].endswith("mcgen:room/build_0"))
        add = [ln for ln in names["room/start"].lines if "forceload add" in ln]
        rem = [ln for ln in names["room/done"].lines if "forceload remove" in ln]
        self.assertEqual(len(add), len(rem))
        self.assertTrue(add)

    def test_front_placement(self):
        exp = export_model(self.model, "room")
        entry = next(f for f in exp.functions if f.path == "room/start").lines
        summons = [ln for ln in entry if "align xyz run summon minecraft:marker" in ln]
        self.assertEqual(len(summons), 4)
        # rebuild the commands as the game would: marker offset + relative coords
        part = next(f for f in exp.functions if f.path == "room/part_0").lines
        cells = run(part)[0]
        xs = [p[0] for p in cells]
        zs = [p[2] for p in cells]
        off = {}
        for ln in summons:
            m = re.search(r"positioned (\S+) ~ (\S+) align", ln)
            off[ln.split("y_rotation=")[1].split("]")[0] if "if entity" in ln else "north"] = tuple(
                int(v[1:] or 0) for v in m.groups())
        dx, dz = off["-45..45"]                       # facing south: dungeon starts 10 blocks ahead
        self.assertEqual(min(zs) + dz, 10)
        self.assertLessEqual(min(xs) + dx, 0)
        self.assertGreaterEqual(max(xs) + dx, 0)
        dx, dz = off["north"]
        self.assertEqual(max(zs) + dz, -10)
        dx, dz = off["45.001..135"]                       # west
        self.assertEqual(max(xs) + dx, -10)
        dx, dz = off["-135..-45.001"]                     # east
        self.assertEqual(min(xs) + dx, 10)

    def test_feet_placement(self):
        exp = export_model(self.model, "room", options={"placement": "feet"})
        entry = next(f for f in exp.functions if f.path == "room/start").lines
        self.assertIn("execute align xyz run summon minecraft:marker ~ ~ ~", "\n".join(entry))

    def test_fixed_placement(self):
        exp = export_model(self.model, "room", options={"placement": "fixed", "origin": [100, 200],
                                                        "player": "thor_82", "rules": ["start_teleport"]})
        names = {f.path: f.lines for f in exp.functions}
        self.assertIn("execute as thor_82 at @s run return run function mcgen:room/go", names["room"])
        go = names["room/go"]
        # home remembered (and kept loaded) before the player moves
        self.assertLess(go.index('summon minecraft:marker ~ ~ ~ {Tags:["mcgen","mcgen.home.room"]}'),
                        go.index("tp @s 100 320 200"))
        self.assertIn("forceload add ~ ~", go)
        self.assertIn("tag @s add mcgen.builder.room", go)
        self.assertEqual(go[-1], "schedule function mcgen:room/arrive 10t")
        arrive = names["room/arrive"]
        self.assertEqual(arrive[0], "execute as @a[tag=mcgen.builder.room,limit=1] positioned 100 0 200 "
                                    "positioned over motion_blocking_no_leaves run tp @s ~ ~ ~")   # on the ground
        self.assertEqual(arrive[1], "execute as @a[tag=mcgen.builder.room,limit=1] at @s run function mcgen:room/start")
        self.assertEqual(arrive[-1], "tag @a remove mcgen.builder.room")
        start = names["room/start"]
        self.assertIn('execute align xyz run summon minecraft:marker ~ ~ ~ {Tags:["mcgen","mcgen.room"]}', start)
        self.assertFalse(any("mcgen.home.room" in ln for ln in start))   # home is set in go
        self.assertIn("function mcgen:room/rules/start", start)
        # same relative build as "feet": the anchor cell at the marker
        feet = export_model(self.model, "room", options={"placement": "feet", "rules": ["start_teleport"]})
        part = lambda e: next(f for f in e.functions if f.path == "room/part_0").lines  # noqa: E731
        self.assertEqual(part(exp), part(feet))
        # the home chunk is unloaded wherever the home marker goes
        unload = "execute at @e[type=minecraft:marker,tag=mcgen.home.room,limit=1] run forceload remove ~ ~"
        for fn in ("room/clear", "room/abort"):
            lines = names[fn]
            i = lines.index("kill @e[type=minecraft:marker,tag=mcgen.home.room]")
            self.assertEqual(lines[i - 1], unload)

    def test_fixed_needs_origin(self):
        self.assertEqual(fixed_origin({"origin": [1, 2, 3]}), (1, 3))     # old [x, y, z]: y ignored
        for bad in (None, [1], [1.5, 2, 3], "1 2 3"):
            with self.assertRaises(ValueError):
                export_model(self.model, "room", options={"placement": "fixed", "origin": bad})

    def test_player(self):
        lines = export_model(self.model, "room").functions[0].lines
        self.assertIn("execute as @s at @s run return run function mcgen:room/start", lines)
        lines = export_model(self.model, "room", options={"player": "thor_82"}).functions[0].lines
        self.assertIn("execute as thor_82 at @s run return run function mcgen:room/start", lines)
        with self.assertRaises(ValueError):
            export_model(self.model, "room", options={"player": "a b"})

    def test_reset(self):
        exp = export_model(self.model, "room", options={"player": "thor_82"})
        names = {f.path: f.lines for f in exp.functions}
        self.assertFalse(any("kill @e[type=minecraft:marker,tag=mcgen.room]" in ln for ln in names["room/done"]))
        self.assertIn("execute as thor_82 at @e[type=minecraft:marker,tag=mcgen.home.room,limit=1] run tp @s ~ ~ ~ ~ ~",
                      names["room/reset"])
        self.assertIn("function mcgen:room/rules/reset", names["room/clear"])
        # clear covers the whole build box: air from feet level up, superflat layers below
        world, _ = run(names["room/clear_blocks"])
        built, _ = run(names["room/part_0"])
        self.assertTrue(set(built) <= set(world))
        self.assertTrue(all(b == "minecraft:air" for (x, y, z), b in world.items() if y >= 0))
        self.assertTrue(all(b == "minecraft:grass_block" for (x, y, z), b in world.items() if y == -1))
        self.assertTrue(all(b == "minecraft:bedrock" for (x, y, z), b in world.items() if y == -4))
        with tempfile.TemporaryDirectory() as d:
            write_datapack(d, [exp])
            text = (Path(d) / "data" / "mcgen" / "function" / "reset.mcfunction").read_text()
            self.assertIn("run function mcgen:room/reset", text)

    def test_pack_mcmeta(self):
        pack = json.loads(pack_mcmeta())["pack"]
        self.assertEqual(pack, {"description": "mcgen dungeons", "min_format": [94, 1], "max_format": [94, 1]})

    def test_write_replaces_stale_parts(self):
        with tempfile.TemporaryDirectory() as d:
            write_datapack(d, [export_model(self.model, "room", options={"max_commands_per_part": 5})])
            fdir = Path(d) / "data" / "mcgen" / "function"
            many = len(list((fdir / "room").glob("part_*.mcfunction")))
            write_datapack(d, [export_model(self.model, "room")])
            self.assertGreater(many, 1)
            self.assertEqual(len(list((fdir / "room").glob("part_*.mcfunction"))), 1)
            self.assertTrue((Path(d) / "pack.mcmeta").exists())


class ConfigTest(unittest.TestCase):
    def test_datapack_dir(self):
        with tempfile.TemporaryDirectory() as d:
            world = Path(d) / "saves" / "Adventure"
            world.mkdir(parents=True)
            cfg = {"minecraft_dir": d, "world": "Adventure"}
            with self.assertRaises(FileNotFoundError):
                datapack_dir(cfg)
            (world / "level.dat").write_bytes(b"")
            self.assertEqual(datapack_dir(cfg), world / "datapacks" / "mcgen")
            self.assertEqual(datapack_dir(cfg, out="x"), Path("x"))
            with self.assertRaises(ValueError):
                datapack_dir({"minecraft_dir": d})

    def test_cli_writes_pack(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.json"
            cfg.write_text(json.dumps({"palette": {"interior_height": 4}}), encoding="utf-8")
            out = Path(d) / "pack"
            self.assertEqual(main([str(EXAMPLES[0]), "--config", str(cfg), "--out", str(out), "--id", "First"]), 0)
            self.assertTrue((out / "data" / "mcgen" / "function" / "first.mcfunction").exists())
            self.assertEqual(main([str(EXAMPLES[0]), "--config", str(cfg)]), 1)  # no world, no --out


if __name__ == "__main__":
    unittest.main()


class ScaleTest(unittest.TestCase):
    """export.scale: one map cell -> s x s blocks; corridors s wide, doors double."""
    TEXT = """\
#########
#<.#....#
#..+..C.#
#..#....#
###+#####
  #.#
  ###
"""

    def setUp(self):
        self.model = build_model(mapdata(self.TEXT), PAL, scale=2)
        self.world, _ = run(c for c, _ in block_commands(self.model, 32768))

    def test_size_doubles(self):
        (x0, _, z0), (x1, _, z1) = self.model.bounds()
        self.assertEqual((x1 - x0 + 1, z1 - z0 + 1), (18, 14))

    def test_corridor_two_wide(self):
        # corridor cell (3, 5) -> blocks x 6..7, both air at feet level
        ax, az = self.model.anchor
        for bx in (6, 7):
            self.assertIn(self.world[bx - ax, 1, 10 - az], OPEN)

    def test_double_doors(self):
        ax, az = self.model.anchor
        doors = {(x + ax, z + az): b for (x, y, z), b in self.model.doors.items() if y == 1}
        # '+' at (3, 2): walls N and S, crossed east-west: leaves at x=6, z=4..5
        self.assertIn("facing=east,hinge=left", doors[6, 4])
        self.assertIn("facing=east,hinge=right", doors[6, 5])
        # '+' at (3, 4): walls E and W, crossed north-south: leaves at z=8, x=6..7
        self.assertIn("facing=south,hinge=right", doors[6, 8])
        self.assertIn("facing=south,hinge=left", doors[7, 8])
        self.assertEqual(len(doors), 4)

    def test_marker_once(self):
        chests = [b for b in self.model.objects.values() if "chest" in b]
        self.assertEqual(len(chests), 1)

    def test_scale_one_unchanged(self):
        a = build_model(mapdata(self.TEXT), PAL)
        b = build_model(mapdata(self.TEXT), PAL, scale=1)
        self.assertEqual(a.shell, b.shell)
        self.assertEqual(a.doors, b.doors)

    def test_heights_scaled(self):
        text = "#####\n#<..#\n#####\n"
        heights = "00000\n00110\n00000\n"
        model = build_model(mapdata(text, heights), PAL, scale=2)
        world, _ = run(c for c, _ in block_commands(model, 32768))
        self.assertNotEqual(world.get((4, 0, 0)), AIR)  # cell (3, 1) floor raised by 1 at block x 6
        self.assertEqual(world.get((4, 1, 0)), AIR)
