"""Puzzle type `lights_out`: a 3x3 grid of copper bulbs in the wall, a button on each.

A press toggles that bulb and its up/down/left/right neighbors. Light them all to solve it.

The pressed bulb toggles by itself (real redstone: the button powers the bulb it is on, tested in
game, 1.21.11); `press_<i>` toggles only the neighbors, by command. The bulbs are the state.
Bulbs are set with their current `powered` kept, so a bulb whose own button is still down does not
toggle again when a command touches it.

Params: {"start": [9 x 0/1]}, row by row from the top left as the player faces the wall, 1 = lit.
Post-processing makes it with `start_from_presses` (k distinct presses from all lit), so it is
always solvable in k presses.
"""
from __future__ import annotations

import random

from .puzzles import RESET_BUTTON, Built, Frame, Puzzle, PuzzleType, register, rel

N = 3
BULB = "minecraft:waxed_copper_bulb"
BUTTON = "minecraft:stone_button"
SIGN = "minecraft:oak_wall_sign"
SIGN_TEXT = ("Each button", "flips its lamp", "and the lamps", "next to it")
TMP = "tmp"     # score holder name for the toggle


def neighbors(i: int) -> list[int]:
    """Up, down, left, right of grid index i (row by row, top left first)."""
    r, c = divmod(i, N)
    out = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        rr, cc = r + dr, c + dc
        if 0 <= rr < N and 0 <= cc < N:
            out.append(rr * N + cc)
    return out


def press_pattern(start: list[int], i: int) -> list[int]:
    """The grid after pressing button i."""
    out = list(start)
    for j in (i, *neighbors(i)):
        out[j] ^= 1
    return out


def start_from_presses(presses) -> list[int]:
    """All lit, then the given presses (a press is its own inverse: same presses solve it)."""
    grid = [1] * (N * N)
    for i in presses:
        grid = press_pattern(grid, i)
    return grid


def random_start(rng: random.Random, k: int) -> list[int]:
    """k distinct random presses from solved, never already solved."""
    while True:
        grid = start_from_presses(rng.sample(range(N * N), k))
        if not all(grid):
            return grid


def _lit(v) -> str:
    return "true" if v else "false"


class LightsOut(PuzzleType):
    name = "lights_out"

    def check(self, params: dict) -> list[str]:
        s = params.get("start")
        if not (isinstance(s, list) and len(s) == N * N and all(v in (0, 1) for v in s)):
            return ["lights_out: start must be a list of 9 values 0/1"]
        if all(s):
            return ["lights_out: start is already solved"]
        return []

    def build(self, model, frame: Frame, params: dict, place) -> Built | str:
        cells = [(c, N - 1 - r) for r in range(N) for c in range(N)]   # (right, up) per index
        for c, u in cells:
            if model.roles.get(frame.at(c, u)) != "wall":
                return f"needs a wall {N} blocks wide and {N} high (no wall at right {c}, up {u})"
            if not _free(model, frame.at(c, u, 1)):
                return f"needs free space in front of the panel (blocked at right {c}, up {u})"
        sides = [r for r in (N, -1) if model.roles.get(frame.at(r, 1)) == "wall" and _free(model, frame.at(r, 1, 1))]
        if not sides:
            return "no wall next to the panel for the reset button"
        facing = frame.facing
        buttons = []
        for (c, u), v in zip(cells, params["start"]):
            place(frame.at(c, u), f"{BULB}[lit={_lit(v)},powered=false]")
            b = frame.at(c, u, 1)
            place(b, f"{BUTTON}[face=wall,facing={facing}]", last=True)
            buttons.append(b)
        reset = frame.at(sides[0], 1, 1)
        place(reset, f"{RESET_BUTTON}[face=wall,facing={facing}]", last=True)
        if len(sides) > 1:
            text = ",".join(f'"{t}"' for t in SIGN_TEXT)
            place(frame.at(sides[1], 1, 1), f"{SIGN}[facing={facing}]{{front_text:{{messages:[{text}]}}}}", last=True)
        return Built(buttons, reset, {"out": list(frame.out)})

    def scores(self, built: Built) -> list[str]:
        return [TMP]

    def _bulbs(self, p: Puzzle) -> list[str]:
        """Bulb positions relative to the controller: a bulb is the block behind its button."""
        return [rel(b) for b in _behind(p)]

    def start_state(self, p: Puzzle) -> list[str]:
        lines = []
        for pos, v in zip(self._bulbs(p), p.params["start"]):
            for pw in ("true", "false"):
                lines.append(f"execute if block {pos} {BULB}[powered={pw}] run "
                             f"setblock {pos} {BULB}[lit={_lit(v)},powered={pw}]")
        return lines

    def init(self, p: Puzzle) -> list[str]:
        return self.start_state(p)

    def press(self, p: Puzzle, i: int) -> list[str]:
        bulbs = self._bulbs(p)
        t = p.score(TMP)
        lines = []
        for j in neighbors(i):
            pos = bulbs[j]
            lines.append(f"execute store success score {t} if block {pos} {BULB}[lit=true]")
            for was, now in ((1, "false"), (0, "true")):
                for pw in ("true", "false"):
                    lines.append(f"execute if score {t} matches {was} if block {pos} {BULB}[powered={pw}] run "
                                 f"setblock {pos} {BULB}[lit={now},powered={pw}]")
        return lines

    def tick(self, p: Puzzle) -> list[str]:
        cond = " ".join(f"if block {pos} {BULB}[lit=true]" for pos in self._bulbs(p))
        return [f"execute {cond} run {p.solved_call}"]


def _free(model, p) -> bool:
    return model.roles.get(p) in (None, "air") and p not in model.objects and p not in model.fixups


def _behind(p: Puzzle) -> list[tuple[int, int, int]]:
    """Controller-relative bulb positions: one block behind each button, into the wall."""
    ox, oz = p.built.data["out"]
    return [(b[0] - ox, b[1], b[2] - oz) for b in p.built.buttons]


register(LightsOut())
