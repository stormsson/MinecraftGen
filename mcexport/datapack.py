"""Voxel model -> .mcfunction files (ADR 0003).

Function layout for dungeon <id>, namespace mcgen:
  <id>              entry: runs <id>/start as the configured player (default: whoever runs it)
  <id>/start        marker in front of / at the player, forceload, start waiting
  <id>/wait         re-schedules itself until every chunk is loaded (timeout -> <id>/fail)
  <id>/build_N      runs part_N at the marker, schedules build_N+1 one tick later
  <id>/part_N       the fill/setblock lines, relative to the marker
  <id>/done, fail   unforce chunks, remove the marker, report in chat
"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from rules import RuleContext, collect, collect_functions, transform

from . import NAMESPACE
from .manifest import manifest_path, read_manifest, update_manifest, write_manifest
from .mesh import boxes
from .voxels import Model

FORCELOAD_TILE = 240   # blocks; worst case 16x16 = 256 chunks, the forceload limit per command
WAIT_TICKS = 5
WAIT_TRIES = 120       # ~30 s
FRONT_GAP = 10         # blocks between the player and the dungeon with placement "front"

DEFAULT_EXPORT = {
    "anchor": "entrance",            # map cell whose floor sets the build level (and position, with "feet")
    "scale": 2,                      # blocks per map cell along X and Z: 2 makes every corridor 2 wide, doors double
    "placement": "front",            # "front": whole dungeon FRONT_GAP blocks in front of the player; "feet": anchor at feet;
                                     # "fixed": anchor at export.origin [x, z] (world coords), player teleported there
    "origin": None,                  # with "fixed": world x, z of the anchor cell's north-west block; the level is
                                     # the ground there, found at build time ([x, y, z] accepted, y ignored)
    "player": "@s",                  # who the build is placed around: "@s" (whoever runs it) or a player name
    "rules": ["underground", "materials", "start_teleport"],  # orchestration rules (package rules/)
    "underground": "auto",           # underground rule: auto (maps without open sky), true, false
    "cover": 2,                      # underground rule: ground blocks between dungeon top and surface
    "world_min_y": -64,              # underground rule: lowest buildable y
    "theme": "auto",                 # materials rule: auto (from generator), dungeon, cave, fortress, nature
    # terrain put back by reset, from the block under the player's feet downwards (default superflat)
    "ground": ["minecraft:grass_block", "minecraft:dirt", "minecraft:dirt", "minecraft:bedrock"],
    "fill_limit": 32768,             # gamerule commandModificationBlockLimit (default 32768)
    "max_commands_per_part": 2000,   # one part per tick; must stay far below maxCommandChainLength
    "max_blocks_per_part": 131072,   # spreads big builds over more ticks
    "pack_format": [94, 1],          # data pack format of Minecraft Java 1.21.11, the only target
}


def dungeon_id(name: str) -> str:
    ident = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
    if not ident:
        raise ValueError(f"cannot make a function name from {name!r}")
    if ident == "reset":
        raise ValueError("'reset' is reserved: rename the map or pass --id")
    return ident


def rel(n: int) -> str:
    return "~" if n == 0 else f"~{n}"


def pos(p: tuple[int, int, int]) -> str:
    return " ".join(rel(v) for v in p)


@dataclass
class Function:
    path: str          # relative to data/mcgen/function, without .mcfunction
    lines: list[str] = field(default_factory=list)

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


@dataclass
class Export:
    ident: str
    functions: list[Function]
    commands: int
    blocks: int
    parts: int
    size: tuple[int, int, int]
    warnings: list[str]
    source: str = ""
    placement: str = "front"
    origin: tuple[int, int] | None = None   # export.origin (x, z) with placement "fixed"
    # area the build and its reset touch, relative to the origin marker (y 0 = the anchor's feet level)
    box: tuple[tuple[int, int, int], tuple[int, int, int]] | None = None


def block_commands(model: Model, fill_limit: int) -> list[tuple[str, int]]:
    """(command, block count) in build order: shell, liquids, objects, doors, features, summons."""
    out: list[tuple[str, int]] = []
    for layer in (model.shell, model.liquids, model.objects, model.doors):
        for a, b, block in boxes(layer, fill_limit):
            n = (b[0] - a[0] + 1) * (b[1] - a[1] + 1) * (b[2] - a[2] + 1)
            out.append((f"setblock {pos(a)} {block}" if n == 1 else f"fill {pos(a)} {pos(b)} {block}", n))
    for p, feature in model.features:
        out.append((f"place feature {feature} {pos(p)}", 1))
    for p, block in model.fixups.items():
        out.append((f"setblock {pos(p)} {block}", 1))
    for (x, y, z), entity in model.summons:
        ident, _, nbt = entity.partition("{")
        out.append((f"summon {ident} ~{x + 0.5:g} {rel(y)} ~{z + 0.5:g}" + (f" {{{nbt}" if nbt else ""), 1))
    return out


def split_parts(cmds: list[tuple[str, int]], max_cmds: int, max_blocks: int) -> list[list[str]]:
    parts: list[list[str]] = [[]]
    blocks = 0
    for cmd, n in cmds:
        if parts[-1] and (len(parts[-1]) >= max_cmds or blocks + n > max_blocks):
            parts.append([])
            blocks = 0
        parts[-1].append(cmd)
        blocks += n
    return parts if parts[0] else []


def _tiles(lo: int, hi: int) -> list[tuple[int, int]]:
    return [(a, min(a + FORCELOAD_TILE - 1, hi)) for a in range(lo, hi + 1, FORCELOAD_TILE)]


def _samples(lo: int, hi: int) -> list[int]:
    pts = list(range(lo, hi + 1, 16))
    if pts[-1] != hi:
        pts.append(hi)
    return pts


def fixed_origin(opt: dict) -> tuple[int, int]:
    """(x, z) from export.origin: [x, z] or [x, y, z] (y ignored: the ground level is found in game)."""
    o = opt.get("origin")
    if not (isinstance(o, (list, tuple)) and len(o) in (2, 3) and all(isinstance(v, int) for v in o)):
        raise ValueError(f'placement "fixed" needs export.origin = [x, z] (whole numbers), got {o!r}')
    return o[0], o[-1]


def _summon_marker(placement: str, bounds, tags: str, gap: int = FRONT_GAP) -> list[str]:
    """Marker = origin of all relative coordinates. With "front", one line per facing (yaw).
    With "fixed", the player already stands on the origin (see <id>/go and arrive)."""
    summon = f"summon minecraft:marker ~ ~ ~ {tags}"
    if placement in ("feet", "fixed"):
        return [f"execute align xyz run {summon}"]
    (x0, _, z0), (x1, _, z1) = bounds
    # yaw: south 0, west 90, north +-180, east -90. Box edge nearest to the player sits FRONT_GAP blocks away.
    sides = [
        ("-45..45", 0, gap - z0),         # south: near edge is z0
        ("45.001..135", -gap - x1, 0),        # west: near edge is x1
        ("-135..-45.001", gap - x0, 0),       # east: near edge is x0
    ]
    lines = [f"execute if entity @s[y_rotation={r}] positioned {rel(dx)} ~ {rel(dz)} align xyz run {summon}"
             for r, dx, dz in sides]
    lines.append(f"execute unless entity @s[y_rotation=-135..135] positioned ~ ~ {rel(-gap - z1)} align xyz run {summon}")
    return lines


def export_model(model: Model, ident: str, source: str = "", options: dict | None = None,
                 markers: list[dict] | None = None, meta: dict | None = None) -> Export:
    opt = {**DEFAULT_EXPORT, **(options or {})}
    ns = NAMESPACE
    fn = f"{ns}:{ident}"
    sel = f"@e[type=minecraft:marker,tag={ns}.{ident},limit=1]"
    at = f"execute at {sel} run"
    holder = f"#{ident}"

    placement = opt["placement"]
    if placement not in ("front", "feet", "fixed"):
        raise ValueError(f"unknown placement {placement!r} (front, feet, fixed)")
    origin = fixed_origin(opt) if placement == "fixed" else None
    rule_names = list(opt.get("rules") or [])
    info = dict(meta or {})
    base_ctx = dict(ident=ident, namespace=ns, markers=list(markers or []), ground=list(opt["ground"]),
                    seed=int(info.get("seed", 0)), generator=str(info.get("generator", "")), options=opt)
    if rule_names:
        model = model.translated(0, 0)  # rules may change it: work on a copy
        transform(rule_names, model, RuleContext(anchor=(0, 0, 0), **base_ctx))
    anchor = (0, model.anchor_y, 0)  # anchor cell (feet level) relative to the origin marker
    if placement == "front":
        b = model.bounds() or ((0, 0, 0), (0, 0, 0))
        # origin at the box centre keeps the marker close to the player
        anchor = (-((b[0][0] + b[1][0]) // 2), model.anchor_y, -((b[0][2] + b[1][2]) // 2))
        model = model.translated(anchor[0], anchor[2])
    cmds = block_commands(model, int(opt["fill_limit"]))
    parts = split_parts(cmds, int(opt["max_commands_per_part"]), int(opt["max_blocks_per_part"]))
    bounds = model.bounds() or ((0, 0, 0), (0, 0, 0))
    (x0, y0, z0), (x1, y1, z1) = bounds
    x0, z0, x1, z1 = min(x0, 0), min(z0, 0), max(x1, 0), max(z1, 0)  # the marker's chunk too
    xt, zt = _tiles(x0, x1), _tiles(z0, z1)
    force = [f"{at} forceload add {rel(a)} {rel(c)} {rel(b)} {rel(d)}" for a, b in xt for c, d in zt]
    unforce = [f.replace("forceload add", "forceload remove") for f in force]

    funcs: list[Function] = []
    player = str(opt["player"]).strip()
    if not player or " " in player:
        raise ValueError(f"player must be a name or selector without spaces, got {player!r}")
    who = "you" if player == "@s" else player
    where = {"front": f"{FRONT_GAP} blocks in front of {who}, floor level with the feet",
             "feet": f"with the anchor cell (default: entrance '<') at the feet of {who}",
             "fixed": f"with the anchor cell at x z {origin}, on the ground; {who} is teleported there first"}[placement]
    funcs.append(Function(ident, [
        f"# Build dungeon {ident} from {source or 'map'}: /function {fn}",
        f"# Built {where}.",
        f"# Size {x1 - x0 + 1}x{y1 - y0 + 1}x{z1 - z0 + 1} (x y z), {len(cmds)} commands in {len(parts)} parts.",
        f"execute as {player} at @s run return run function {fn}/{'go' if origin else 'start'}",
        f'tellraw @a "{ns}: player {player} not found, {ident} not built"',
    ]))
    home = f"{ns}.home.{ident}"
    home_lines = [
        f"kill @e[type=minecraft:marker,tag={home}]",
        f'summon minecraft:marker ~ ~ ~ {{Tags:["{ns}","{home}"]}}',
        f"tp @e[type=minecraft:marker,tag={home},limit=1] ~ ~ ~ ~ ~",
    ]
    if origin:
        # remember home (kept loaded, reset teleports back there), go high above the spot (never into
        # a wall), and once the chunks have loaded, stand on the ground there and build
        builder = f"{ns}.builder.{ident}"
        sel_b = f"@a[tag={builder},limit=1]"
        funcs.append(Function(f"{ident}/go", [
            *home_lines,
            "forceload add ~ ~",
            f"tag @s add {builder}",
            f"tp @s {origin[0]} 320 {origin[1]}",
            "effect give @s minecraft:slow_falling 3 0 true",
            f'tellraw @a "{ns}: going to the build spot of {ident}..."',
            f"schedule function {fn}/arrive 10t",
        ]))
        funcs.append(Function(f"{ident}/arrive", [
            f"execute as {sel_b} positioned {origin[0]} 0 {origin[1]} positioned over motion_blocking_no_leaves "
            f"run tp @s ~ ~ ~",
            f"execute as {sel_b} at @s run function {fn}/start",
            f"effect clear @a[tag={builder}] minecraft:slow_falling",
            f"tag @a remove {builder}",
        ]))
    entry = Function(f"{ident}/start", [
        f"kill @e[type=minecraft:marker,tag={ns}.{ident}]",
        *([] if origin else home_lines),
        *_summon_marker(placement, bounds, f'{{Tags:["{ns}","{ns}.{ident}"]}}'),
        *force,
        f"scoreboard objectives add {ns} dummy",
        f"scoreboard players set {holder} {ns} 0",
        f'tellraw @a "{ns}: building {ident}, {len(parts)} parts..."',
        f"schedule function {fn}/wait 1t",
    ])
    funcs.append(entry)

    if rule_names:
        ctx = RuleContext(anchor=anchor, model=model, **base_ctx)
        hooks = collect(rule_names, ctx)
        if hooks["start"]:
            funcs.append(Function(f"{ident}/rules/start", hooks["start"]))
            entry.lines.insert(-1, f"function {fn}/rules/start")
        if hooks["check"]:
            funcs.append(Function(f"{ident}/rules/check", hooks["check"]))
        if hooks["built"]:
            funcs.append(Function(f"{ident}/rules/built", hooks["built"]))
        if hooks["reset"]:
            funcs.append(Function(f"{ident}/rules/reset", hooks["reset"]))
        for path, lines in collect_functions(rule_names, ctx).items():
            funcs.append(Function(f"{ident}/rules/{path}", lines))

    wait = Function(f"{ident}/wait", [
        f'execute unless entity {sel} run return run tellraw @a "{ns}: {ident} marker is gone, run /function {fn} again"',
        f"scoreboard players add {holder} {ns} 1",
        f"execute if score {holder} {ns} matches {WAIT_TRIES}.. run return run function {fn}/fail",
    ])
    for sx in _samples(x0, x1):
        for sz in _samples(z0, z1):
            wait.lines.append(
                f"execute at {sel} unless loaded {rel(sx)} ~ {rel(sz)} run return run schedule function {fn}/wait {WAIT_TICKS}t"
            )
    if any(f.path == f"{ident}/rules/check" for f in funcs):
        fail = f"#{ident}.fail {ns}"
        wait.lines += [
            f"scoreboard players set {fail} 0",
            f"{at} function {fn}/rules/check",
            f"execute if score {fail} matches 1.. run return run function {fn}/abort",
        ]
    wait.lines.append(f"function {fn}/build_0" if parts else f"function {fn}/done")
    funcs.append(wait)

    for i, lines in enumerate(parts):
        funcs.append(Function(f"{ident}/part_{i}", lines))
        nxt = f"schedule function {fn}/build_{i + 1} 1t" if i + 1 < len(parts) else f"function {fn}/done"
        funcs.append(Function(f"{ident}/build_{i}", [f"{at} function {fn}/part_{i}", nxt]))

    # the origin marker stays after the build: reset needs it
    cleanup = [*unforce, f"scoreboard players reset {holder} {ns}"]
    has = {f.path for f in funcs}
    built = [f"{at} function {fn}/rules/built"] if f"{ident}/rules/built" in has else []
    funcs.append(Function(f"{ident}/done", [*built, *cleanup, f'tellraw @a "{ns}: {ident} built"']))
    funcs.append(Function(f"{ident}/fail", [
        *cleanup, f'tellraw @a "{ns}: {ident} failed, chunks did not load in time"'
    ]))
    funcs.append(Function(f"{ident}/abort", [  # a rule check said no: undo the start, build nothing
        *([f"function {fn}/rules/reset"] if f"{ident}/rules/reset" in has else []),
        *cleanup,
        f"scoreboard players reset #{ident}.fail {ns}",
        f"kill @e[type=minecraft:marker,tag={ns}.{ident}]",
        f"kill @e[type=minecraft:marker,tag={ns}.home.{ident}]",
        f'tellraw @a "{ns}: {ident} not built"',
    ]))

    # reset: player back home now, clear the box a few ticks later (chunks load meanwhile)
    funcs.append(Function(f"{ident}/reset", [
        f'execute unless entity {sel} run return run tellraw @a "{ns}: {ident} is not built, nothing to reset"',
        f"execute as {player} at @e[type=minecraft:marker,tag={home},limit=1] run tp @s ~ ~ ~ ~ ~",
        *force,
        f'tellraw @a "{ns}: resetting {ident}..."',
        f"schedule function {fn}/clear 5t",
    ]))
    ground = list(opt["ground"])
    (cx0, cy0, cz0), (cx1, cy1, cz1) = bounds
    if model.features:  # trees grow past the box: up to ~10 above the feature, leaves 3 out
        top = max(p[1] for p, _ in model.features) + 10
        cx0, cz0, cx1, cz1, cy1 = cx0 - 3, cz0 - 3, cx1 + 3, cz1 + 3, max(cy1, top)
    cy0, cy1 = min(cy0, -len(ground)), max(cy1, 0)
    clear_vox = {}
    for y in range(cy0, cy1 + 1):
        block = "minecraft:air" if y >= 0 else ground[min(-y - 1, len(ground) - 1)]
        for x in range(cx0, cx1 + 1):
            for z in range(cz0, cz1 + 1):
                clear_vox[x, y, z] = block
    clear = [f"fill {pos(a)} {pos(b)} {blk}" for a, b, blk in boxes(clear_vox, int(opt["fill_limit"]))]
    funcs.append(Function(f"{ident}/clear_blocks", clear))
    funcs.append(Function(f"{ident}/clear", [
        f"execute unless entity {sel} run return 0",
        f"{at} function {fn}/clear_blocks",
        *([f"function {fn}/rules/reset"] if f"{ident}/rules/reset" in has else []),
        *unforce,
        f"kill @e[type=minecraft:marker,tag={ns}.{ident}]",
        f"kill @e[type=minecraft:marker,tag={home}]",
        f'tellraw @a "{ns}: {ident} reset"',
    ]))

    if origin:  # the home chunk stays loaded until the home marker goes
        unload = f"execute at @e[type=minecraft:marker,tag={home},limit=1] run forceload remove ~ ~"
        for f in funcs:
            for i in reversed(range(len(f.lines))):
                if f.lines[i] == f"kill @e[type=minecraft:marker,tag={home}]":
                    f.lines.insert(i, unload)

    return Export(
        ident=ident, functions=funcs, commands=len(cmds), blocks=sum(n for _, n in cmds),
        parts=len(parts), size=(x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1), warnings=list(model.warnings),
        source=source, placement=placement, origin=origin, box=((cx0, cy0, cz0), (cx1, cy1, cz1)),
    )


def pack_mcmeta(opt: dict | None = None) -> str:
    """Pinned to one game version: min_format = max_format = export.pack_format ([major, minor])."""
    o = {**DEFAULT_EXPORT, **(opt or {})}
    fmt = [int(n) for n in o["pack_format"]]
    pack = {"description": "mcgen dungeons", "min_format": fmt, "max_format": fmt}
    return json.dumps({"pack": pack}, indent=2) + "\n"


def function_dir(out_dir: str | Path) -> Path:
    return Path(out_dir) / "data" / NAMESPACE / "function"


def write_reset(fdir: Path) -> Path:
    """mcgen:reset: runs <id>/reset for every dungeon folder of the pack whose origin marker exists."""
    ids = sorted(d.name for d in fdir.iterdir() if d.is_dir() and (d / "reset.mcfunction").exists())
    reset = fdir / "reset.mcfunction"
    reset.write_text("\n".join([
        "# Reset every built dungeon of this pack: player back to the start spot, area cleared.",
        *(f"execute if entity @e[type=minecraft:marker,tag={NAMESPACE}.{i}] run function {NAMESPACE}:{i}/reset"
          for i in ids),
    ]) + "\n", encoding="utf-8", newline="\n")
    return reset


def write_datapack(out_dir: str | Path, exports: list[Export], options: dict | None = None) -> list[Path]:
    """Write pack.mcmeta and the functions. Replaces only the files of the exported dungeons.
    Rewrites mcgen:reset, which resets every dungeon of the pack that is still built, and puts
    the exported dungeons' entries in the manifest (mcexport.manifest), keeping the others."""
    out = Path(out_dir)
    fdir = function_dir(out)
    fdir.mkdir(parents=True, exist_ok=True)
    (out / "pack.mcmeta").write_text(pack_mcmeta(options), encoding="utf-8", newline="\n")
    written = [out / "pack.mcmeta"]
    for exp in exports:
        sub = fdir / exp.ident
        if sub.exists():
            shutil.rmtree(sub)
        for f in exp.functions:
            p = fdir / f"{f.path}.mcfunction"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f.text(), encoding="utf-8", newline="\n")
            written.append(p)
    written.append(write_reset(fdir))
    opt = {**DEFAULT_EXPORT, **(options or {})}
    written.append(update_manifest(out, exports, int(opt["scale"])))
    return written


def pack_ids(out_dir: str | Path) -> set[str]:
    """Dungeon ids that have functions in the pack: <id>.mcfunction or an <id>/ folder."""
    fdir = function_dir(out_dir)
    if not fdir.is_dir():
        return set()
    ids = {p.stem for p in fdir.glob("*.mcfunction")} | {d.name for d in fdir.iterdir() if d.is_dir()}
    return ids - {"reset"}


def prune_datapack(out_dir: str | Path, ids: list[str]) -> list[Path]:
    """Remove dungeons from the pack: their functions and manifest entries; rewrites mcgen:reset.
    Every id must be in the pack (functions or manifest entry), else nothing is removed."""
    out = Path(out_dir)
    entries = read_manifest(out)
    have = pack_ids(out)
    unknown = [i for i in ids if i not in have and i not in entries]
    if unknown:
        raise ValueError(f"not in {out}: {', '.join(unknown)} (see --list)")
    fdir = function_dir(out)
    removed: list[Path] = []
    for i in dict.fromkeys(ids):
        for p in (fdir / f"{i}.mcfunction", fdir / i):
            if p.is_dir():
                shutil.rmtree(p)
                removed.append(p)
            elif p.exists():
                p.unlink()
                removed.append(p)
        entries.pop(i, None)
    if fdir.is_dir():
        write_reset(fdir)
    if entries or manifest_path(out).exists():
        write_manifest(out, entries)
    return removed
