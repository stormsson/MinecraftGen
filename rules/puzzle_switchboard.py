"""Puzzle type `switchboard`: levers drive lanes of redstone dust into torch AND gates; light the lamp.

Real redstone, all visible. Only the win check is a command: the controller polls the lamp(s).

Layout in template coords (x along the wall to the right, y up from feet level, z toward the player;
the lamp is in the wall at z = -3), lane k at x = 2k:

    z=-3  lamp (in the wall), one per AND group, at x = first M of the group
    z=-2  output wall torch on the bridge stone, pointing at the lamp
    z=-1  bridge: stones x = first M .. last M of the group, dust on top
    z= 0  input block A (stone, torch on top) per lane, block M (stone, dust on top) between lanes
    z=1,2 lane: dust, dust                      (normal: lever ON powers the lane)
          or dust, wall torch on D              (inverted: lever OFF powers the lane)
    z= 3  block D (stone)
    z= 4  lever on D, facing the player

The torch AND (tested in game, 1.21.11): every input block that is powered turns its torch off; the
torches feed the M/bridge dust; when all are off the bridge stone is unpowered and the output torch
lights the lamp. The bridge is the tested dust bridge for 3+ inputs, used for every group, so the
output torch sits on the bridge, away from the lanes. Inverted input: lever -> D -> wall torch ->
dust. OR = several AND groups side by side, each with its own lamp: any lit lamp solves it.

Every block is placed in its settled state for all levers OFF (torches lit or not, dust power), so
nothing changes when the build finishes; the win check also waits 2 s after init.

Params: {"formula": {"op": "and", "lanes": ["A", "!B"]}} or
        {"formula": {"op": "or", "groups": [["A", "!B"], ["C", "!D"]]}}
One lane per lever letter A-D, at most 4 lanes, at least 2 per group. Checked by truth table: at
least one solution, and neither all OFF nor all ON solves it.
"""
from __future__ import annotations

from itertools import product

from .puzzles import Built, Frame, Puzzle, PuzzleType, free, register, rel

STONE = "minecraft:stone"
LAMP = "minecraft:redstone_lamp"
SIGN = "minecraft:oak_wall_sign"
SIGN_TEXT = ("Flip the levers", "to make the", "lamp light up!", "")
LETTERS = "ABCD"
SETTLE = 40         # ticks after init before the lamps are checked
LAMP_Z, TORCH_Z, BRIDGE_Z, ROW_Z, D_Z, LEVER_Z = -3, -2, -1, 0, 3, 4

Lane = tuple[str, bool]         # (letter, inverted)


def parse_formula(f) -> list[list[Lane]] | str:
    """AND groups of lanes, or a string: what is wrong."""
    if not isinstance(f, dict):
        return "formula must be an object"
    if f.get("op") == "and":
        groups = [f.get("lanes")]
    elif f.get("op") == "or":
        groups = f.get("groups")
    else:
        return "formula op must be and / or"
    if not (isinstance(groups, list) and groups and all(isinstance(g, list) for g in groups)):
        return "formula needs lanes (and) or groups (or)"
    out, seen = [], []
    for g in groups:
        if len(g) < 2:
            return "every AND group needs at least 2 lanes"
        lanes = []
        for s in g:
            if not (isinstance(s, str) and s.lstrip("!") in LETTERS and len(s.lstrip("!")) == 1 and s.count("!") <= 1):
                return f"bad lane {s!r}: use A-D, ! for inverted"
            seen.append(s.lstrip("!"))
            lanes.append((s.lstrip("!"), s.startswith("!")))
        out.append(lanes)
    if len(seen) != len(set(seen)):
        return "each lever letter once"
    if len(seen) > 4:
        return "at most 4 lanes"
    return out


def lane_on(lane: Lane, levers: dict[str, bool]) -> bool:
    letter, inv = lane
    return levers[letter] != inv


def lit(groups: list[list[Lane]], levers: dict[str, bool]) -> list[bool]:
    """Lamp per group."""
    return [all(lane_on(ln, levers) for ln in g) for g in groups]


def solutions(groups: list[list[Lane]]) -> list[dict[str, bool]]:
    letters = [ln[0] for g in groups for ln in g]
    out = []
    for vals in product((False, True), repeat=len(letters)):
        levers = dict(zip(letters, vals))
        if any(lit(groups, levers)):
            out.append(levers)
    return out


def layout(groups: list[list[Lane]]) -> dict[tuple[int, int, int], tuple[str, str, dict]]:
    """Template blocks for all levers OFF: pos -> (kind, layer, info). kind: stone, lamp, torch,
    wall_torch, dust, lever; layer: obj (blocks) or fix (placed last)."""
    out: dict = {}
    letters_off = {ln[0]: False for g in groups for ln in g}
    k = 0
    lamps = []
    for g in groups:
        first = k
        group_on = False                # bridge powered = some input torch lit
        for ln in g:
            x = 2 * k
            powered = lane_on(ln, letters_off)
            out[x, 0, ROW_Z] = ("stone", "obj", {})
            out[x, 1, ROW_Z] = ("torch", "fix", {"lit": not powered})
            group_on |= not powered
            out[x, 0, D_Z] = ("stone", "obj", {})
            out[x, 0, LEVER_Z] = ("lever", "fix", {"facing": "south"})
            if ln[1]:
                out[x, 0, 2] = ("wall_torch", "fix", {"facing": "north", "lit": True})
                out[x, 0, 1] = ("dust", "fix", {})
            else:
                out[x, 0, 2] = ("dust", "fix", {})
                out[x, 0, 1] = ("dust", "fix", {})
            k += 1
        last = k - 1
        for x in range(2 * first + 1, 2 * last):
            if x % 2:
                out[x, 0, ROW_Z] = ("stone", "obj", {})
                out[x, 1, ROW_Z] = ("dust", "fix", {})
            out[x, 0, BRIDGE_Z] = ("stone", "obj", {})
            out[x, 1, BRIDGE_Z] = ("dust", "fix", {})
        m = 2 * first + 1
        out[m, 0, TORCH_Z] = ("wall_torch", "fix", {"facing": "north", "lit": not group_on})
        out[m, 0, LAMP_Z] = ("lamp", "obj", {"lit": not group_on})
        lamps.append(m)
    _wire(out)
    return out


def _wire(out: dict) -> None:
    """Dust connections and power for the placed (all OFF) state."""
    dirs = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
    opposite = {"north": "south", "south": "north", "east": "west", "west": "east"}
    dust = [p for p, v in out.items() if v[0] == "dust"]
    for p in dust:
        sides = set()
        for name, (dx, dz) in dirs.items():
            n = out.get((p[0] + dx, p[1], p[2] + dz))
            if n and n[0] in ("dust", "torch", "wall_torch", "lever"):
                sides.add(name)
        if len(sides) == 1:
            sides.add(opposite[next(iter(sides))])
        out[p][2]["sides"] = sides
    # power: 15 next to a lit torch, minus 1 per dust step
    power = {p: 0 for p in dust}
    frontier = []
    for p in dust:
        for dx, dz in dirs.values():
            n = out.get((p[0] + dx, p[1], p[2] + dz))
            if n and n[0] in ("torch", "wall_torch") and n[2]["lit"]:
                power[p] = 15
                frontier.append(p)
    while frontier:
        p = frontier.pop()
        for dx, dz in dirs.values():
            q = (p[0] + dx, p[1], p[2] + dz)
            if q in power and power[q] < power[p] - 1:
                power[q] = power[p] - 1
                frontier.append(q)
    for p in dust:
        out[p][2]["power"] = power[p]


class Switchboard(PuzzleType):
    name = "switchboard"

    def check(self, params: dict) -> list[str]:
        groups = parse_formula(params.get("formula"))
        if isinstance(groups, str):
            return [f"switchboard: {groups}"]
        sols = solutions(groups)
        letters = [ln[0] for g in groups for ln in g]
        out = []
        if not sols:
            out.append("switchboard: no lever setting lights a lamp")
        if any(lit(groups, {c: False for c in letters})):
            out.append("switchboard: all levers OFF already solves it")
        if any(lit(groups, {c: True for c in letters})):
            out.append("switchboard: all levers ON solves it")
        return out

    def build(self, model, frame: Frame, params: dict, place) -> Built | str:
        groups = parse_formula(params["formula"])
        blocks = layout(groups)

        def at(x, y, z):
            return frame.at(x, y, z - LAMP_Z)

        names = _directions(frame)
        width = max(x for x, _, _ in blocks) + 1
        for (x, y, z), (kind, _, _) in blocks.items():
            p = at(x, y, z)
            if kind == "lamp":
                if model.roles.get(p) != "wall":
                    return f"needs a wall {width} blocks wide (no wall at right {x})"
            elif not free(model, p):
                return f"needs a clear floor {width} x {LEVER_Z - LAMP_Z} blocks in front of the wall (blocked at right {x}, out {z - LAMP_Z})"
            elif y == 0 and model.roles.get(at(x, -1, z)) != "floor":
                return f"needs floor under the board (none at right {x}, out {z - LAMP_Z})"
        for x in range(0, width, 2):            # room to stand at the levers
            if not free(model, at(x, 0, LEVER_Z + 1)):
                return f"needs room in front of the levers (blocked at right {x})"
        lamps, levers = [], []
        for (x, y, z), (kind, layer, info) in blocks.items():
            p = at(x, y, z)
            place(p, _block(kind, info, names), last=layer == "fix")
            if kind == "lamp":
                lamps.append(p)
            elif kind == "lever":
                levers.append(p)
        for r in (-1, width):
            if model.roles.get(frame.at(r, 1)) == "wall" and free(model, frame.at(r, 1, 1)):
                text = ",".join(f'"{t}"' for t in SIGN_TEXT)
                place(frame.at(r, 1, 1), f"{SIGN}[facing={frame.facing}]{{front_text:{{messages:[{text}]}}}}", last=True)
                break
        return Built([], None, points={"lamps": lamps, "levers": levers})

    def scores(self, built: Built) -> list[str]:
        return ["wait"]

    def init(self, p: Puzzle) -> list[str]:
        return [f"scoreboard players set {p.score('wait')} {SETTLE}"]

    def tick(self, p: Puzzle) -> list[str]:
        wait = p.score("wait")
        lines = [f"execute if score {wait} matches 1.. run scoreboard players remove {wait} 1"]
        for lamp in p.built.points["lamps"]:
            lines.append(f"execute if score {wait} matches 0 if block {rel(lamp)} {LAMP}[lit=true] run {p.solved_call}")
        return lines


def _directions(frame: Frame) -> dict[str, str]:
    """Template direction -> world facing name."""
    from .puzzles import FACING
    r, o = frame.right, frame.out
    return {"east": FACING[r], "west": FACING[(-r[0], -r[1])],
            "south": FACING[o], "north": FACING[(-o[0], -o[1])]}


def _block(kind: str, info: dict, names: dict[str, str]) -> str:
    def b(v) -> str:
        return "true" if v else "false"
    if kind == "stone":
        return STONE
    if kind == "lamp":
        return f"{LAMP}[lit={b(info['lit'])}]"
    if kind == "torch":
        return f"minecraft:redstone_torch[lit={b(info['lit'])}]"
    if kind == "wall_torch":
        return f"minecraft:redstone_wall_torch[facing={names[info['facing']]},lit={b(info['lit'])}]"
    if kind == "lever":
        return f"minecraft:lever[face=wall,facing={names[info['facing']]},powered=false]"
    sides = {names[d] for d in info["sides"]}
    conn = ",".join(f"{d}={'side' if d in sides else 'none'}" for d in ("north", "east", "south", "west"))
    return f"minecraft:redstone_wire[{conn},power={info['power']}]"


register(Switchboard())
