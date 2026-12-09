"""Puzzle key sources: `colored_lock` keys with `key: {puzzle, difficulty}` (design:
docs/design/puzzles/redstone-plan.md, section 5).

Registered with postprocess.locks.register_key_source("puzzle", ...). The lock placer calls
`place_puzzle` with a KeyRequest in place of a plain key. It picks a room on the start side of the
lock (`req.cells`, best first), writes the solution data from the colored_lock random stream and
the difficulty, and returns the `puzzle` marker for rules/puzzles.py. It returns None when no room
fits: the lock placer then puts a plain key and warns.

Space, in map cells, for export scale 2 and interior_height 3 (the rule checks the blocks again and
warns when a panel does not fit):

  lights_out   2 floor cells along a straight wall ('#' behind both), chest cell in front
  simon        4 floor cells along a straight wall, chest cell in front
  switchboard  n lanes: n cells along a straight wall, 4 rows of floor out from it (the board
               and the row in front of the levers), chest cell beside the lever row

The span is the row of cells against the wall, left to right as the player faces the wall; the
marker cell is its first cell. Every footprint cell is a free room cell of `req.cells`, in one
zone, and the board must not cut any cell off from '<'. Kept away from '<', '>' and the entrance
staircase: their whole zone when it is room-sized (doors split zones; many maps have no doors, and
then one zone is the whole level), else the cells near them. Two puzzles keep apart the same way.
The marker lists its footprint in `cells`, so later steps (monsters, decoration) keep out of it.
"""
from __future__ import annotations

import random

from mccommon.grid import bfs, walkable
from rules.puzzle_lights_out import random_start
from rules.puzzle_simon import random_sequence
from rules.puzzles import TYPES, WALLS

from .locks import KeyRequest, register_key_source
from .mapinfo import Cell
from .start_room import stair_cells

DIFFICULTY = {
    "lights_out": {1: 2, 2: 3, 3: 4},                  # presses from solved
    "simon": {1: (3, 15), 2: (4, 15), 3: (5, 10)},     # sequence length, ticks per step
    "switchboard": {1: 2, 2: 3, 3: 4},                 # lanes
}
SPAN = {"lights_out": 2, "simon": 4}
BOARD_ROWS = 4      # switchboard: rows of floor out from the wall (3 for the board, 1 to stand)
ROOM_ZONE = 200     # a zone up to this many cells is a room (or a few): avoided whole
CLEAR_START = 6     # else: Chebyshev distance kept from '<'
CLEAR_STAIRS = 3    # always: from the entrance staircase cells (it may run through a door)
CLEAR_EXIT = 4      # ... from '>'
CLEAR_PUZZLE = 8    # ... from the cells of another puzzle
CLEAR_START_ROOM = 3  # in the start room, when it is the only area before the door: from '<'


def params_for(kind: str, difficulty: int, rng: random.Random) -> dict:
    """Solution data for a puzzle type at difficulty 1-3."""
    d = DIFFICULTY[kind][max(1, min(3, int(difficulty)))]
    if kind == "lights_out":
        return {"start": random_start(rng, d)}
    if kind == "simon":
        length, step = d
        return {"sequence": random_sequence(rng, length, no_repeat=difficulty <= 1), "step": step}
    letters = "ABCD"[:d]
    if d == 4:                                 # OR of two 2-lane ANDs, one inverted lane each
        groups = []
        for pair in (letters[:2], letters[2:]):
            inv = rng.randrange(2)
            groups.append([("!" if k == inv else "") + c for k, c in enumerate(pair)])
        return {"formula": {"op": "or", "groups": groups}}
    n_inv = 1 if d == 2 else rng.choice((1, 2))
    inv = set(rng.sample(range(d), n_inv))
    return {"formula": {"op": "and", "lanes": [("!" if k in inv else "") + c for k, c in enumerate(letters)]}}


def lanes(params: dict) -> int:
    f = params["formula"]
    return len(f["lanes"]) if f["op"] == "and" else sum(len(g) for g in f["groups"])


def _add(c: Cell, d: tuple[int, int], k: int = 1) -> Cell:
    return (c[0] + d[0] * k, c[1] + d[1] * k)


def footprint(kind: str, cell: Cell, wall: str, params: dict) -> tuple[list[Cell], list[Cell], list[Cell]]:
    """(span cells against the wall, other floor cells used, chest candidates best first)."""
    d = WALLS[wall]
    right, out = (-d[1], d[0]), (-d[0], -d[1])
    if kind == "switchboard":
        k = lanes(params)
        span = [_add(cell, right, i) for i in range(k)]
        rows = [_add(c, out, j) for j in range(1, BOARD_ROWS) for c in span]
        last = _add(span[0], out, BOARD_ROWS - 1)
        chest = [_add(last, right, k), _add(last, right, -1)] + [_add(c, out, BOARD_ROWS) for c in span]
        return span, rows, chest
    k = SPAN[kind]
    span = [_add(cell, right, i) for i in range(k)]
    mid = sorted(range(k), key=lambda i: abs(i - (k - 1) / 2))
    return span, [], [_add(span[i], out) for i in mid]


def _cheb(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def keep_away(info, markers: list[dict], start_room: bool = False) -> tuple[set[int], list[tuple[Cell, int]]]:
    """(zones to avoid whole, (cell, radius) to keep away from): '<' and its staircase, '>', other
    puzzles. `start_room`: the start room is the only area before the door, so it is allowed, with
    CLEAR_START_ROOM cells kept from '<'."""
    zones: set[int] = set()
    near: list[tuple[Cell, int]] = []

    def avoid(cells, radius: int, whole_zone: bool = True) -> None:
        for c in cells:
            z = info.zone.get(c)
            if whole_zone and z is not None and len(info.zone_cells.get(z, ())) <= ROOM_ZONE:
                zones.add(z)
            near.append((c, radius))
    if start_room:
        near.append((info.start, CLEAR_START_ROOM))
    else:
        avoid([info.start], CLEAR_START)
    avoid(stair_cells(info), CLEAR_STAIRS, whole_zone=False)
    if info.exit is not None:
        avoid([info.exit], CLEAR_EXIT)
    for m in markers:
        if m.get("kind") == "puzzle":
            avoid([tuple(c) for c in m.get("cells", ())] or [(m["x"], m["y"])], CLEAR_PUZZLE)
    return zones, near


def only_start_room(req: KeyRequest) -> bool:
    """Every free cell before the door is in the start zone (the first door shuts the start room)."""
    z = req.info.zone.get(req.info.start)
    return z is not None and all(req.info.zone.get(c) == z for c in req.cells)


def _candidates(req: KeyRequest, kind: str, params: dict):
    info = req.info
    free = {c: i for i, c in enumerate(req.cells)}
    banned_zones, near = keep_away(info, req.markers, only_start_room(req))
    ok = {c for c in free if info.zone.get(c) not in banned_zones and all(_cheb(c, p) > r for p, r in near)}
    reach = set(bfs(info.rows, info.start, walkable))
    for cell in req.cells:
        zone = info.zone.get(cell)
        if cell not in ok or zone is None:
            continue
        for wall, d in WALLS.items():
            span, used, chests = footprint(kind, cell, wall, params)
            if any(c not in ok or info.zone.get(c) != zone for c in span + used):
                continue
            if any(info.glyph(_add(c, d)) != "#" for c in span):
                continue
            chest = next((c for c in chests if c in ok and info.zone.get(c) == zone
                          and c not in span and c not in used), None)
            if chest is None:
                continue
            if used:                           # the board must not cut the room in two
                closed = set(used)
                if set(bfs(info.rows, info.start, walkable, closed)) != reach - closed:
                    continue
            yield free[cell], cell, wall, span + used, chest


def place_puzzle(req: KeyRequest) -> dict | None:
    """The `puzzle` marker for a colored_lock key with `puzzle`, or None (no room fits)."""
    kind = req.source.get("puzzle")
    if kind not in TYPES or kind not in DIFFICULTY:
        return None
    params = params_for(kind, req.source.get("difficulty", 1), req.rng)
    if TYPES[kind].check(params):
        return None
    best = min(_candidates(req, kind, params), default=None)
    if best is None:
        return None
    _, (x, y), wall, cells, chest = best
    return {"kind": "puzzle", "id": f"{req.entry['id']}_puzzle", "source": req.entry["id"], "type": kind,
            "color": req.color, "x": x, "y": y, "wall": wall, "chest": list(chest), "params": params,
            "difficulty": req.source.get("difficulty", 1),
            "cells": sorted([list(c) for c in cells] + [list(chest)])}


register_key_source("puzzle", place_puzzle)
