"""Puzzles (tool `puzzle`): a key source for a colored lock. The key of a colored door is not lying in
a chest: it is in a **locked chest next to a puzzle**, and the chest unlocks when the puzzle is solved.
Design: docs/design/puzzles/redstone-plan.md.

This rule is a *tool*: it builds what the markers say and decides nothing. Post-processing picks the
room and writes the solution data in `params`. Marker (sidecar JSON, map cell coords):

    {"kind": "puzzle", "type": "lights_out", "color": "red", "x": 12, "y": 4, "wall": "n",
     "chest": [13, 4], "params": {...}}

  x, y    floor cell in front of the puzzle panel; `wall` (n, e, s, w) is the side of that cell
          where the panel is built (in the wall)
  chest   floor cell of the locked key chest
  color   lock color: the chest holds the key of that color (rules.locks.key_item)

Shared parts, built here for every type:
- key chest with a vanilla container lock (an item predicate no item matches); `solved` removes it;
- a controller: repeating command block under the floor in front of the panel, running
  `<dungeon>/rules/puzzles/p<N>/tick` while a player is within 16 blocks. Functions called from it
  run at its position, so every position in them is relative (~) to the controller;
- button input by polling (`#minecraft:buttons[powered=true]` + a rising edge score), no wiring;
- a reset button that puts the start state back, scores on the `mcgen` objective
  (`#<dungeon>.p<N>.<name>`), cleared by on_reset;
- `solved`: unlock the chest, sound, title, particles; input stops.

Types plug in through TYPES (name -> PuzzleType). Tested in game (1.21.11): the lock syntax, button
polling (19 ticks per stone button press), a button toggles only the copper bulb it is on.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .base import Rule, RuleContext, cell_blocks, command_block, floor_blocks, function_name
from .locks import COLORS, key_item

RULE = "puzzles"
WALLS = {"n": (0, -1), "s": (0, 1), "e": (1, 0), "w": (-1, 0)}   # from the cell toward the wall
FACING = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west"}
REACH = 16          # the controller runs only while a player is this close
LOCK_ITEM = "minecraft:structure_void"
RESET_BUTTON = "minecraft:polished_blackstone_button"

TOOL = {
    "name": "puzzle",
    "rule": RULE,
    "params": {"type": "see TYPES", "color": list(COLORS), "wall": list(WALLS)},
    "markers": {"puzzle": "floor cell in front of a wall: {kind: puzzle, type, color, x, y, wall, chest: [x, y], params}"},
    "constraints": [
        "counts as the key of its color in check_access (the puzzle cell must be reachable before the lock)",
        "no plain key marker of the same color is needed",
        "chest cell: walkable floor next to the puzzle, not the puzzle cell",
    ],
}

Pos = tuple[int, int, int]


@dataclass(frozen=True)
class Frame:
    """Block positions around a wall panel. `origin` is the wall block at feet level in the left
    block column of the marker cell, as seen by a player facing the wall. at(r, u, o): r blocks to
    the right along the wall, u up, o out of the wall into the room."""
    origin: Pos
    right: tuple[int, int]
    out: tuple[int, int]

    def at(self, r: int, u: int = 0, o: int = 0) -> Pos:
        x, y, z = self.origin
        return (x + r * self.right[0] + o * self.out[0], y + u, z + r * self.right[1] + o * self.out[1])

    @property
    def facing(self) -> str:
        """Facing of things on the wall face (buttons, signs): into the room."""
        return FACING[self.out]


def make_frame(model, marker: dict, scale: int) -> Frame | None:
    """Frame of a puzzle marker, None if the cell has no floor or `wall` is not n/e/s/w."""
    d = WALLS.get(marker.get("wall"))
    floors = floor_blocks(model, cell_blocks(model, marker, scale))
    if d is None or not floors:
        return None
    right = (-d[1], d[0])
    feet = max(p[1] for p in floors) + 1
    cols = {(p[0], p[2]) for p in floors}
    # the columns touching the wall, then the leftmost one (smallest along `right`)
    edge = max(c[0] * d[0] + c[1] * d[1] for c in cols)
    row = [c for c in cols if c[0] * d[0] + c[1] * d[1] == edge]
    x, z = min(row, key=lambda c: c[0] * right[0] + c[1] * right[1])
    return Frame((x + d[0], feet, z + d[1]), right, (-d[0], -d[1]))


@dataclass
class Built:
    """What a type built, for its functions. Positions are relative to the controller."""
    buttons: list[Pos] = field(default_factory=list)   # input buttons, in press_<i> order
    reset: Pos | None = None                            # reset button
    data: dict = field(default_factory=dict)            # anything else the type needs later
    points: dict = field(default_factory=dict)          # name -> [model positions], made relative too


class PuzzleType:
    """One puzzle type. Subclasses set `name` and implement the methods they need."""
    name = ""

    def check(self, params: dict) -> list[str]:
        """Problems with the params, empty when fine."""
        return []

    def build(self, model, frame: Frame, params: dict, place) -> Built | str:
        """Put the panel into the model. place(pos, block, last=False) puts a block (last=True: in
        fixups, placed after everything, for buttons/levers/dust). Return Built with model
        positions (the rule turns them into controller-relative ones), or a string: why it
        cannot be built here."""
        raise NotImplementedError

    def scores(self, built: Built) -> list[str]:
        """Names of the type's own score holders (reset by on_reset)."""
        return []

    def init(self, p: "Puzzle") -> list[str]:
        """Lines run once, the first tick a player is near (set scores, sequences...)."""
        return []

    def start_state(self, p: "Puzzle") -> list[str]:
        """Lines that put the start state back (reset button)."""
        return []

    def press(self, p: "Puzzle", i: int) -> list[str]:
        """Lines run when input button i is pressed (rising edge)."""
        return []

    def tick(self, p: "Puzzle") -> list[str]:
        """Extra lines each tick, after the buttons (timers, win checks: call p.solved_call)."""
        return []

    def functions(self, p: "Puzzle") -> dict[str, list[str]]:
        """Extra functions of this puzzle, name -> lines (under p<N>/)."""
        return {}


TYPES: dict[str, PuzzleType] = {}


def register(t: PuzzleType) -> PuzzleType:
    TYPES[t.name] = t
    return t


@dataclass
class Puzzle:
    """One built puzzle as the functions see it."""
    ctx: RuleContext
    index: int
    type: PuzzleType
    built: Built
    chest: Pos            # relative to the controller
    params: dict

    def fn(self, name: str) -> str:
        return function_name(self.ctx, RULE, f"p{self.index}/{name}")

    def score(self, name: str) -> str:
        """Score holder + objective, e.g. '#dun.p0.done mcgen'."""
        return f"#{self.ctx.ident}.p{self.index}.{name} {self.ctx.namespace}"

    @property
    def solved_call(self) -> str:
        return f"function {self.fn('solved')}"

    def holders(self) -> list[str]:
        own = [f"b{i}" for i in range(len(self.built.buttons))] + (["breset"] if self.built.reset else [])
        return ["done", "init", *own, *self.type.scores(self.built)]


def rel(p: Pos) -> str:
    return " ".join(f"~{n}" if n else "~" for n in p)


def _sub(a: Pos, b: Pos) -> Pos:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _markers(markers) -> list[dict]:
    return [m for m in markers or [] if m.get("kind") == "puzzle"]


def lock_nbt(ctx: RuleContext, index: int) -> str:
    return (f'lock:{{items:"{LOCK_ITEM}",components:{{"minecraft:custom_data":'
            f'{{mcgen_lock:"{ctx.ident}:p{index}"}}}}}}')


def check_marker(m: dict) -> list[str]:
    """Problems with one marker that need no map."""
    where = f"puzzle at ({m.get('x')}, {m.get('y')})"
    out = []
    t = TYPES.get(m.get("type"))
    if t is None:
        out.append(f"{where}: unknown type {m.get('type')!r} (known: {', '.join(sorted(TYPES)) or 'none'})")
    if m.get("color") not in COLORS:
        out.append(f"{where}: color {m.get('color')!r}, use {', '.join(COLORS)}")
    if m.get("wall") not in WALLS:
        out.append(f"{where}: wall {m.get('wall')!r}, use n, e, s, w")
    ch = m.get("chest")
    if not (isinstance(ch, (list, tuple)) and len(ch) == 2):
        out.append(f"{where}: chest must be a cell [x, y]")
    elif list(ch) == [m.get("x"), m.get("y")]:
        out.append(f"{where}: chest on the puzzle cell")
    if t is not None:
        out += [f"{where}: {p}" for p in t.check(m.get("params") or {})]
    return out


class Puzzles(Rule):
    name = RULE

    def transform(self, model, ctx: RuleContext) -> None:
        s = int((ctx.options or {}).get("scale", 1))
        built_all = []
        for i, m in enumerate(_markers(ctx.markers)):
            problems = check_marker(m)
            if problems:
                model.warnings += [f"puzzles: {p}" for p in problems]
                continue
            frame = make_frame(model, m, s)
            if frame is None:
                model.warnings.append(f"puzzles: puzzle at ({m['x']}, {m['y']}) has no floor")
                continue
            if model.roles.get(frame.at(0)) != "wall":
                model.warnings.append(f"puzzles: puzzle at ({m['x']}, {m['y']}) has no wall on its {m['wall']} side")
                continue
            chest_cell = {"x": m["chest"][0], "y": m["chest"][1]}
            chest_floor = floor_blocks(model, cell_blocks(model, chest_cell, s))
            if not chest_floor:
                model.warnings.append(f"puzzles: chest cell {list(m['chest'])} has no floor")
                continue
            placed: dict[Pos, tuple[str, bool]] = {}

            def place(p: Pos, block: str, last: bool = False) -> None:
                placed[p] = (block, last)

            built = TYPES[m["type"]].build(model, frame, m.get("params") or {}, place)
            if isinstance(built, str):
                model.warnings.append(f"puzzles: puzzle at ({m['x']}, {m['y']}): {built}")
                continue
            controller = frame.at(0, -2, 1)
            x, fy, z = chest_floor[0]
            chest = (x, fy + 1, z)
            if chest in placed or controller in placed:
                model.warnings.append(f"puzzles: puzzle at ({m['x']}, {m['y']}): chest or controller inside the panel")
                continue
            for p, (block, last) in placed.items():
                _put(model, p, block, last)
            facing = frame.facing
            _put(model, chest, f"minecraft:chest[facing={facing}]{{{lock_nbt(ctx, i)},"
                               f"Items:[{key_item(ctx, m['color'], m)}]}}")
            tick = function_name(ctx, RULE, f"p{i}/tick")
            _put(model, controller, command_block(
                "repeating_command_block", "up", f"execute if entity @a[distance=..{REACH}] run function {tick}",
                auto=True))
            built_all.append({
                "index": i, "type": m["type"], "params": m.get("params") or {},
                "chest": _sub(chest, controller),
                "buttons": [_sub(b, controller) for b in built.buttons],
                "reset": _sub(built.reset, controller) if built.reset else None,
                "data": built.data,
                "points": {k: [_sub(q, controller) for q in v] for k, v in built.points.items()},
            })
        if built_all:
            model.notes[RULE] = built_all

    def _puzzles(self, ctx: RuleContext) -> list[Puzzle]:
        notes = getattr(ctx.model, "notes", None) or {}
        return [Puzzle(ctx, n["index"], TYPES[n["type"]],
                       Built(n["buttons"], n["reset"], n["data"], n.get("points", {})), n["chest"], n["params"])
                for n in notes.get(RULE, [])]

    def functions(self, ctx: RuleContext) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for p in self._puzzles(ctx):
            pre = f"p{p.index}/"
            out[pre + "tick"] = tick_lines(p)
            for i in range(len(p.built.buttons)):
                out[pre + f"press_{i}"] = p.type.press(p, i)
            out[pre + "init"] = [f"scoreboard players set {p.score('init')} 1", *p.type.init(p)]
            out[pre + "reset"] = p.type.start_state(p)
            out[pre + "solved"] = solved_lines(p)
            out.update({pre + k: v for k, v in p.type.functions(p).items()})
        return out

    def on_reset(self, ctx: RuleContext) -> list[str]:
        return [f"scoreboard players reset {p.score(h)}" for p in self._puzzles(ctx) for h in p.holders()]


def tick_lines(p: Puzzle) -> list[str]:
    """Runs at the controller: guard, first-time init, rising edge per button, then the type's tick."""
    lines = [
        f"execute if score {p.score('done')} matches 1 run return 0",
        f"execute unless score {p.score('init')} matches 1 run function {p.fn('init')}",
    ]
    buttons = [(f"b{i}", b, f"press_{i}") for i, b in enumerate(p.built.buttons)]
    if p.built.reset:
        buttons.append(("breset", p.built.reset, "reset"))
    for name, b, fn in buttons:
        pressed = f"if block {rel(b)} #minecraft:buttons[powered=true]"
        lines += [
            f"execute {pressed} unless score {p.score(name)} matches 1 run function {p.fn(fn)}",
            f"execute store success score {p.score(name)} {pressed}",
        ]
    return lines + p.type.tick(p)


def solved_lines(p: Puzzle) -> list[str]:
    near = f"@a[distance=..{REACH}]"
    return [
        f"scoreboard players set {p.score('done')} 1",
        f"data remove block {rel(p.chest)} lock",
        f"playsound minecraft:ui.toast.challenge_complete master {near}",
        f'title {near} title {{"text":"Solved!","color":"gold"}}',
        f'title {near} subtitle {{"text":"The chest is open","color":"yellow"}}',
        f"execute positioned {rel(p.chest)} run particle minecraft:happy_villager ~0.5 ~1 ~0.5 0.4 0.4 0.4 0 30",
    ]


def free(model, p: Pos) -> bool:
    """An open block of the room: air, nothing placed there."""
    return model.roles.get(p) in (None, "air") and p not in model.objects and p not in model.fixups


def _put(model, p: Pos, block: str, last: bool = False) -> None:
    model.shell.pop(p, None)
    model.roles.pop(p, None)
    model.objects.pop(p, None)
    model.fixups.pop(p, None)
    (model.fixups if last else model.objects)[p] = block


from . import puzzle_lights_out, puzzle_simon, puzzle_switchboard  # noqa: E402,F401  (register the types)
