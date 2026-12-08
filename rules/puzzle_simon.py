"""Puzzle type `simon`: four colored pads in the wall flash a sequence, the player repeats it.

Rounds: round 1 shows the first step, round 2 the first two... Repeat the whole sequence in the last
round to solve it. A wrong press buzzes and shows the same round again (no full restart). The gold
start button starts at round 1; it also works as the reset.

Wall panel (Frame coords): pads at right 0, 2, 4, 6, eye height (up 1), a stone button on each; the
start button on a gold block at right 3, feet height; a sign above it at right 3, head height, if
there is room. 7 blocks of wall: a 4-cell span at scale 2.

Params: {"sequence": [0-3, ...], "step": 15}. sequence: pad indexes, 1 to 8 steps. step: ticks per
shown step (6 to 40, default 15). Playback and input run on the controller tick with a timer score,
no `schedule`. A flash is the pad swapped to a sea lantern (the button stays on it) plus a note.
"""
from __future__ import annotations

import random

from .puzzles import RESET_BUTTON, Built, Frame, Puzzle, PuzzleType, free, register, rel

PADS = ("minecraft:red_concrete", "minecraft:blue_concrete", "minecraft:yellow_concrete", "minecraft:green_concrete")
PITCH = (0.7, 0.9, 1.1, 1.3)
FLASH = "minecraft:sea_lantern"
BUTTON = "minecraft:stone_button"
START_BLOCK = "minecraft:gold_block"
SIGN = "minecraft:oak_wall_sign"
SIGN_TEXT = ("Press the gold", "button, watch,", "then repeat!", "")
PAD_R = (0, 2, 4, 6)
START_R = 3
MAX_LEN = 8
PAUSE = 20          # ticks before a round is shown
NEAR = "@a[distance=..16]"

# state: 0 idle (waiting for start), 1 showing the round, 2 player input
HOLDERS = ("state", "round", "pos", "timer", "cur", "flash", "len", "step", "on")


def random_sequence(rng: random.Random, length: int, no_repeat: bool = False) -> list[int]:
    out: list[int] = []
    while len(out) < length:
        v = rng.randrange(4)
        if no_repeat and out and out[-1] == v:
            continue
        out.append(v)
    return out


class Simon(PuzzleType):
    name = "simon"

    def check(self, params: dict) -> list[str]:
        out = []
        s = params.get("sequence")
        if not (isinstance(s, list) and 1 <= len(s) <= MAX_LEN and all(v in (0, 1, 2, 3) for v in s)):
            out.append(f"simon: sequence must be a list of 1 to {MAX_LEN} pads 0-3")
        step = params.get("step", 15)
        if not (isinstance(step, int) and 6 <= step <= 40):
            out.append("simon: step must be 6 to 40 ticks")
        return out

    def build(self, model, frame: Frame, params: dict, place) -> Built | str:
        need = [(r, 1) for r in PAD_R] + [(START_R, 0)]
        for r, u in need:
            if model.roles.get(frame.at(r, u)) != "wall":
                return f"needs a wall 7 blocks wide (no wall at right {r}, up {u})"
            if not free(model, frame.at(r, u, 1)):
                return f"needs free space in front of the panel (blocked at right {r}, up {u})"
        facing = frame.facing
        buttons, pads = [], []
        for i, r in enumerate(PAD_R):
            pads.append(frame.at(r, 1))
            place(frame.at(r, 1), PADS[i])
            b = frame.at(r, 1, 1)
            place(b, f"{BUTTON}[face=wall,facing={facing}]", last=True)
            buttons.append(b)
        place(frame.at(START_R, 0), START_BLOCK)
        start = frame.at(START_R, 0, 1)
        place(start, f"{RESET_BUTTON}[face=wall,facing={facing}]", last=True)
        if model.roles.get(frame.at(START_R, 2)) == "wall" and free(model, frame.at(START_R, 2, 1)):
            text = ",".join(f'"{t}"' for t in SIGN_TEXT)
            place(frame.at(START_R, 2, 1), f"{SIGN}[facing={facing}]{{front_text:{{messages:[{text}]}}}}", last=True)
        return Built(buttons, start, points={"pads": pads})

    def scores(self, built: Built) -> list[str]:
        return [*HOLDERS, *(f"s{k}" for k in range(MAX_LEN))]

    # helpers -------------------------------------------------------------------------------------
    @staticmethod
    def _set(p: Puzzle, name: str, v: int) -> str:
        return f"scoreboard players set {p.score(name)} {v}"

    @staticmethod
    def _if(p: Puzzle, name: str, rng: str) -> str:
        return f"if score {p.score(name)} matches {rng}"

    def _load_cur(self, p: Puzzle, index: str) -> list[str]:
        """cur = s[index score]."""
        n = len(p.params["sequence"])
        return [f"execute {self._if(p, index, str(k))} run scoreboard players operation "
                f"{p.score('cur')} = {p.score(f's{k}')}" for k in range(n)]

    def _light(self, p: Puzzle, i: int) -> list[str]:
        pad = rel(p.built.points["pads"][i])
        return [f"setblock {pad} {FLASH}",
                f"playsound minecraft:block.note_block.harp master {NEAR} {pad} 1 {PITCH[i]}"]

    # hooks ---------------------------------------------------------------------------------------
    def init(self, p: Puzzle) -> list[str]:
        seq = p.params["sequence"]
        return [*(self._set(p, f"s{k}", v) for k, v in enumerate(seq)),
                self._set(p, "len", len(seq)),
                self._set(p, "step", p.params.get("step", 15)),
                self._set(p, "on", max(2, p.params.get("step", 15) * 2 // 3)),
                self._set(p, "state", 0), self._set(p, "flash", 0),
                f"function {p.fn('off')}"]

    def start_state(self, p: Puzzle) -> list[str]:
        """The start button: round 1, shown after a short pause."""
        return [f"function {p.fn('off')}", self._set(p, "round", 1), *self._replay(p)]

    def _replay(self, p: Puzzle) -> list[str]:
        return [self._set(p, "pos", 0), self._set(p, "timer", -PAUSE), self._set(p, "state", 1)]

    def press(self, p: Puzzle, i: int) -> list[str]:
        return [f"execute unless score {p.score('state')} matches 2 run return 0",
                f"function {p.fn('off')}", *self._light(p, i), self._set(p, "flash", 6),
                *self._load_cur(p, "pos"),
                f"execute {self._if(p, 'cur', str(i))} run return run function {p.fn('good')}",
                f"function {p.fn('bad')}"]

    def tick(self, p: Puzzle) -> list[str]:
        s1 = self._if(p, "state", "1")
        timer, on, step = p.score("timer"), p.score("on"), p.score("step")
        return [
            # showing: light the step at timer 1, all off at `on`, next step at `step`
            f"execute {s1} run scoreboard players add {timer} 1",
            f"execute {s1} {self._if(p, 'timer', '1')} run function {p.fn('show')}",
            f"execute {s1} if score {timer} = {on} run function {p.fn('off')}",
            f"execute {s1} if score {timer} >= {step} run function {p.fn('next')}",
            # input: a pressed pad flashes for a few ticks
            f"execute {self._if(p, 'flash', '1')} run function {p.fn('off')}",
            f"execute {self._if(p, 'flash', '1..')} run scoreboard players remove {p.score('flash')} 1",
        ]

    def functions(self, p: Puzzle) -> dict[str, list[str]]:
        off = [f"setblock {rel(pad)} {PADS[i]}" for i, pad in enumerate(p.built.points["pads"])]
        show = [*self._load_cur(p, "pos"),
                *(f"execute {self._if(p, 'cur', str(i))} run function {p.fn(f'light_{i}')}" for i in range(4))]
        nxt = [self._set(p, "timer", 0),
               f"scoreboard players add {p.score('pos')} 1",
               f"execute if score {p.score('pos')} >= {p.score('round')} run function {p.fn('your_turn')}"]
        your_turn = [self._set(p, "state", 2), self._set(p, "pos", 0)]
        good = [f"scoreboard players add {p.score('pos')} 1",
                f"execute if score {p.score('pos')} < {p.score('round')} run return 0",
                # round done
                f"scoreboard players add {p.score('round')} 1",
                f"execute if score {p.score('round')} > {p.score('len')} run function {p.fn('off')}",
                f"execute if score {p.score('round')} > {p.score('len')} run return run {p.solved_call}",
                f"playsound minecraft:entity.experience_orb.pickup master {NEAR} ~ ~3 ~ 1 1",
                *self._replay(p)]
        bad = [f"playsound minecraft:block.note_block.bass master {NEAR} ~ ~3 ~ 1 0.5",
               f"playsound minecraft:entity.villager.no master {NEAR} ~ ~3 ~ 1 1",
               *self._replay(p)]
        out = {"off": off, "show": show, "next": nxt, "your_turn": your_turn, "good": good, "bad": bad}
        for i in range(4):
            out[f"light_{i}"] = self._light(p, i)
        return out


register(Simon())
