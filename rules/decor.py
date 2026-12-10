"""Rule decor (tool `decor`): decorative blocks from post-processing markers.

Markers (sidecar JSON, map cell coords), written by postprocess/decoration.py:
  {"kind": "decor", "x": 12, "y": 7, "item": "barrel", "block": "minecraft:barrel[facing=up]",
   "slot": "floor_wall", "wall": "n", "room": "storage"}

The marker carries the final block state, so this rule decides nothing but the block position
inside the cell. That choice is a crc32 hash of (map seed, cell), like the materials rule.
Slots (interior 3 blocks high):
  floor_wall  on the floor, against the `wall` side     floor      on the floor, any block
  wall_mid    on the wall face, 2nd air block up         wall_high  on the wall face, top air block
  ceiling     top air block, under a ceiling block (never under a light or open sky)
  water       on the water surface
All blocks go into the model (objects layer), so the normal build places them and reset clears them.
A block that would replace anything but air is skipped.
"""
from __future__ import annotations

import zlib

from .base import Rule, RuleContext, cell_blocks, floor_blocks, floor_index

TOOL = {
    "name": "decor",
    "rule": "decor",
    "params": {"item": "catalog name", "block": "block state", "slot": "floor_wall, floor, wall_mid, wall_high, "
               "ceiling, water", "wall": "n, e, s, w", "height": "1-2"},
    "markers": {"decor": "{kind: decor, x, y, item, block, slot, wall?, height?, room}"},
    "constraints": ["placed by postprocess/decoration.py, which keeps paths open"],
}

# the block row against a wall: smallest z for a north wall, largest x for an east wall...
AGAINST = {"n": lambda p: p[2], "s": lambda p: -p[2], "w": lambda p: p[0], "e": lambda p: -p[0]}


def _hash(seed: int, m: dict) -> int:
    return zlib.crc32(f"{seed}:decor:{m['x']}:{m['y']}:{m.get('slot', '')}".encode())


def _top_air(roles: dict, x: int, fy: int, z: int) -> int:
    y = fy + 1
    while roles.get((x, y + 1, z)) == "air":
        y += 1
    return y


class Decor(Rule):
    name = "decor"

    def transform(self, model, ctx: RuleContext) -> None:
        s = int((ctx.options or {}).get("scale", 1))
        index = None        # decorations only take air voxels: the floors stay put, one index serves all
        for m in ctx.markers or []:
            if m.get("kind") != "decor" or not m.get("block"):
                continue
            if index is None:
                index = floor_index(model)
            spots = self._spots(model, m, s, index)
            if not spots:
                continue
            x, y, z = spots[_hash(ctx.seed, m) % len(spots)]
            cells = [(x, y + k, z) for k in range(int(m.get("height", 1)))]
            if not all(model.roles.get(p) == "air" and p not in model.objects and p not in model.doors
                       for p in cells):
                continue
            for p in cells:
                model.shell.pop(p, None)
                model.roles.pop(p, None)
                model.objects[p] = m["block"]

    @staticmethod
    def _spots(model, m: dict, s: int, index: dict | None = None) -> list[tuple[int, int, int]]:
        """Candidate block positions (sorted) for the marker's slot."""
        cols = cell_blocks(model, m, s)
        slot = m.get("slot", "floor_wall")
        roles = model.roles
        if slot == "water":
            tops: dict[tuple[int, int], int] = {}
            for (x, y, z) in model.liquids:
                if (x, z) in cols and "water" in model.liquids[x, y, z]:
                    tops[x, z] = max(y, tops.get((x, z), y))
            return sorted((x, y + 1, z) for (x, z), y in tops.items())
        floors = floor_blocks(model, cols, index)
        if not floors:
            return []
        wall = m.get("wall")
        if wall in AGAINST and slot != "floor":
            key = AGAINST[wall]
            best = min(key(p) for p in floors)
            floors = [p for p in floors if key(p) == best]
        out = []
        for x, fy, z in floors:
            top = _top_air(roles, x, fy, z)
            if slot in ("floor_wall", "floor"):
                y = fy + 1
            elif slot == "wall_mid":
                y = min(fy + 2, top)
            elif slot == "wall_high":
                y = top
            elif slot == "ceiling":
                if roles.get((x, top + 1, z)) != "ceiling":
                    continue
                y = top
            else:
                continue
            out.append((x, y, z))
        return sorted(out)
