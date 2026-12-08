"""Rule objects (tools `book`, `chest`): furniture with content, from post-processing markers.

Markers (sidecar JSON, map cell coords):
  {"kind": "book", "x": 3, "y": 1, "in": "lectern", "wall": "n", "title": "...", "author": "...", "pages": ["..."]}
  {"kind": "chest", "x": 4, "y": 1, "wall": "n", "items": [{"item": "minecraft:bread", "count": 5}]}

`wall` is the side of the cell with a wall: the block goes against it and faces away from it.
A book `in: chest` is a chest holding the book. Chest markers without `items` (plain `C` anchors)
are left to the exporter's default loot chest.
All blocks go into the model, so the normal build places them and reset clears them.

A chest with `"refill": "death"` (the start kit) is refilled when a player dies:
- on_start adds a deathCount objective, mcgen.deaths.<dungeon>;
- under the chest, a repeating command block rewrites the chest items when any player has a
  death, then a chain block resets the scores. Leftovers are replaced, so the kit never doubles;
- a second repeating block sets the spawn point of a player who comes near the chest to the
  entrance marker of start_teleport (once per player: tag mcgen.spawn.<dungeon>);
- on_reset puts the spawn point back where the player stands (at home after a reset), removes the
  tag and the objective.
"""
from __future__ import annotations

from .base import Rule, RuleContext

AWAY = {"n": "south", "s": "north", "e": "west", "w": "east"}
PAGE_CHARS = 200   # a book page shows about 14 lines of 19 characters
MAX_SLOTS = 27

TOOL = {
    "name": "book",
    "rule": "objects",
    "params": {"in": ["lectern", "chest"], "title": "max 32 chars", "pages": "list of text"},
    "markers": {
        "book": "floor cell next to a wall: {kind: book, x, y, in, wall, title, author, pages}",
        "chest": "floor cell next to a wall: {kind: chest, x, y, wall, items: [{item, count}]}",
    },
    "constraints": ["one block per cell", "chest: max 27 stacks"],
}


def snbt_str(text: str) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def split_page(text: str, size: int = PAGE_CHARS) -> list[str]:
    """Long text over several pages, cut at spaces."""
    pages, cur = [], ""
    for word in str(text).split(" "):
        if cur and len(cur) + 1 + len(word) > size:
            pages.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    return pages + [cur] if cur or not pages else pages


def book_item(m: dict, slot: int | None = None) -> str:
    pages = [p for page in m.get("pages", []) for p in split_page(page)]
    content = (f'title:{snbt_str(str(m.get("title", "Book"))[:32])},author:{snbt_str(m.get("author", "Unknown"))},'
               f'pages:[{",".join(snbt_str(p) for p in pages)}]')
    slot_part = f"Slot:{slot}b," if slot is not None else ""
    return (f'{{{slot_part}id:"minecraft:written_book",count:1,'
            f'components:{{"minecraft:written_book_content":{{{content}}}}}}}')


def _snbt(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, dict):
        return "{" + ",".join(f'"{k}":{_snbt(x)}' for k, x in v.items()) + "}"
    return snbt_str(v)


def chest_items(items: list[dict]) -> str:
    """Stacks: {item, count, components?}. components: {"minecraft:map_id": 5, ...}."""
    out = []
    for i, s in enumerate(items[:MAX_SLOTS]):
        item = s["item"] if ":" in s["item"] else f"minecraft:{s['item']}"
        comps = f",components:{_snbt(s['components'])}" if s.get("components") else ""
        out.append(f'{{Slot:{i}b,id:"{item}",count:{max(1, min(int(s.get("count", 1)), 64))}{comps}}}')
    return ",".join(out)


def _cmd(text: str) -> str:
    """A command as a single-quoted SNBT string."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _refills(ctx: RuleContext) -> bool:
    return any(m.get("kind") == "chest" and m.get("refill") == "death" for m in ctx.markers or [])


class Objects(Rule):
    name = "objects"

    def on_start(self, ctx: RuleContext) -> list[str]:
        if not _refills(ctx):
            return []
        obj = ctx.tag("deaths")
        return [f"scoreboard objectives add {obj} deathCount", f"scoreboard players reset * {obj}"]

    def on_reset(self, ctx: RuleContext) -> list[str]:
        if not _refills(ctx):
            return []
        tag = ctx.tag("spawn")
        return [f"execute as @a[tag={tag}] at @s run spawnpoint @s ~ ~ ~",
                f"tag @a remove {tag}",
                f"scoreboard objectives remove {ctx.tag('deaths')}"]

    def transform(self, model, ctx: RuleContext) -> None:
        s = int((ctx.options or {}).get("scale", 1))
        for m in ctx.markers or []:
            kind = m.get("kind")
            if kind == "book":
                facing = AWAY.get(m.get("wall"), "south")
                if m.get("in", "lectern") == "chest":
                    block = f"minecraft:chest[facing={facing}]{{Items:[{book_item(m, 13)}]}}"
                else:
                    block = f"minecraft:lectern[facing={facing},has_book=true]{{Book:{book_item(m)},Page:0}}"
            elif kind == "chest" and m.get("items"):
                if len(m["items"]) > MAX_SLOTS:
                    model.warnings.append(f"objects: chest at ({m['x']}, {m['y']}) has more than {MAX_SLOTS} stacks")
                facing = AWAY.get(m.get("wall"), "south")
                block = f"minecraft:chest[facing={facing}]{{Items:[{chest_items(m['items'])}]}}"
            else:
                continue
            p = self._put(model, m, s, block)
            if p and kind == "chest" and m.get("refill") == "death":
                self._refill(model, ctx, p, chest_items(m["items"]))

    @staticmethod
    def _put(model, m: dict, s: int, block: str) -> tuple | None:
        ax, az = model.anchor
        x0, z0 = int(m["x"]) * s - ax, int(m["y"]) * s - az
        cells = {(x0 + dx, z0 + dz) for dx in range(s) for dz in range(s)}
        floors = [p for p, r in model.roles.items() if (p[0], p[2]) in cells and r in ("floor", "ground", "mark")]
        if not floors:
            model.warnings.append(f"objects: no floor at ({m['x']}, {m['y']})")
            return None
        # the block against the wall: smallest z for a north wall, largest x for an east wall...
        key = {"n": lambda p: (p[2], p[0]), "s": lambda p: (-p[2], p[0]),
               "w": lambda p: (p[0], p[2]), "e": lambda p: (-p[0], p[2])}.get(m.get("wall"), lambda p: (p[2], p[0]))
        x, fy, z = min(floors, key=key)
        p = (x, fy + 1, z)
        if p in model.objects:
            model.warnings.append(f"objects: {m['kind']} at ({m['x']}, {m['y']}) replaces {model.objects[p]}")
        model.shell.pop(p, None)
        model.roles.pop(p, None)
        model.objects[p] = block
        return p

    @staticmethod
    def _refill(model, ctx: RuleContext, chest: tuple, items: str) -> None:
        """Command blocks below the chest floor: refill on death, spawn point at the entrance."""
        x, cy, z = chest
        obj, tag = ctx.tag("deaths"), ctx.tag("spawn")
        dest = f"@e[type=minecraft:marker,tag={ctx.tag('dest')},limit=1]"
        dead = f"@a[scores={{{obj}=1..}}]"
        chain = [
            ("repeating_command_block", "", f"execute if entity {dead} run data merge block ~ ~2 ~ {{Items:[{items}]}}"),
            ("chain_command_block", ",conditional=true", f"scoreboard players reset {dead} {obj}"),
            ("repeating_command_block", "",
             f"execute as @a[distance=..6,tag=!{tag}] at {dest} run spawnpoint @s ~ ~ ~"),
            ("chain_command_block", ",conditional=true", f"tag @a[distance=..6,tag=!{tag}] add {tag}"),
        ]
        for i, (block, cond, cmd) in enumerate(chain):
            p = (x, cy - 2 - i, z)        # floor is cy - 1; the first block is just under it
            model.shell.pop(p, None)
            model.roles.pop(p, None)
            model.objects[p] = f"minecraft:{block}[facing=down{cond}]{{Command:{_cmd(cmd)},auto:1b,TrackOutput:0b}}"
