"""Lock and key placement ("mission graph"): `colored_lock` entries become `lock` and `key` markers.

Algorithm (docs/post-processing/locks.md, after docs/design/puzzles/generation.md):

1. Gates: sets of at most MAX_GATE_DOORS door cells ('+') that together cut '<' from '>' (a cut
   of the zone graph, whose edges are doors; see `gates`). A single door on the critical path
   that is a cut edge is the simplest gate. DCSS layouts have loops, so a lock often closes two
   or three doors at once, all of its color.
2. Order the entries: `behind: X` puts an entry's gate after X's gate, `before: X` before it.
   Gates are drawn with the tool's random stream, disjoint and deeper and deeper (walk distance
   from '<'), so the story order holds.
3. Keys, closest lock first: the key goes on the start side, i.e. in the cells the simulated
   player reaches with the keys placed so far (postprocess.checks.walk): its own door and every
   later door are still locked. The key's own words narrow the cells: `behind` / `before` a lock,
   `near` an entry, `in_room` a prefab tag, `path`, `distance`. With none, a dead-end-ish cell
   off the critical path, far from its door, is preferred.
4. `key.spare: true` adds a second key of the color on the start side, nearest to '<'.
5. Exit-room fallback: when no chain of gates fits and the deepest entry is required, that one
   entry may lock the exit room instead (`exit_room`: the fewest door cells, in openings of 1-3 cells
   between walls, that enclose '>'), with a warning. The other entries still need real gates,
   shallower than the exit room.

Hand-placed markers win: a color that already has a `lock` marker in the sidecar is left alone
(its key too), and hand-placed locks stay closed until the walk finds their key.

Key sources other than a plain key (`key.puzzle`): the puzzle thread owns them. This module
only offers the extension point, KEY_SOURCES: register a function for a source name and it is
called in place of the plain key with a KeyRequest; it returns the marker to add, of the agreed
shape {kind: "puzzle", type, color, x, y, wall, chest: [x, y], params} (a puzzle counts as a key
of its color in the walk and in rules.locks.check_access), or None to fall back to a plain key.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable

from mccommon.grid import BLOCKED, DOOR, bfs, walkable

from .checks import walk
from .mapinfo import ROOM_OPENNESS, Cell, MapInfo
from .monsters import PlacementError
from .start_room import stair_cells

TOOL = "colored_lock"
NEAR = 6            # `near`: at most this many cells (Chebyshev) from the target
MAX_GATE_DOORS = 3  # doors one lock may close together (all of its color)
MIN_SIDE = 12       # key cells (room floor) a gate leaves on its start side, at least

# default key texts per language (`key.name`, `key.lore` override them); rules.locks shows them
KEY_TEXT = {
    "en": {"name": "{Color} key", "lore": "Opens the {color} door",
           "colors": {"red": "red", "blue": "blue", "yellow": "yellow", "green": "green"}},
    "it": {"name": "Chiave {color}", "lore": "Apre la porta {color}",
           "colors": {"red": "rossa", "blue": "blu", "yellow": "gialla", "green": "verde"}},
}


def key_texts(color: str, key: dict, language: str = "en") -> dict:
    """{name, lore} of a key: the entry's own `name` and `lore`, else the language default
    ("Chiave rossa", "Apre la porta rossa")."""
    t = KEY_TEXT.get(language, KEY_TEXT["en"])
    word = t["colors"].get(color, color)
    name = key.get("name") or t["name"].format(color=word, Color=word.capitalize())
    lore = list(key.get("lore") or [t["lore"].format(color=word)])
    return {"name": name, "lore": lore}


@dataclass
class KeyRequest:
    """What a key-source placer gets (KEY_SOURCES)."""
    info: MapInfo
    entry: dict                  # the colored_lock entry of the description
    color: str
    source: dict                 # entry["key"]: the key's own words (puzzle, difficulty, ...)
    cells: list[Cell]            # free floor cells where the key may go, best first
    markers: list[dict]          # markers placed so far (read only)
    rng: random.Random           # the colored_lock stream


KeyPlacer = Callable[[KeyRequest], "dict | None"]
KEY_SOURCES: dict[str, KeyPlacer] = {}


def register_key_source(name: str, placer: KeyPlacer) -> None:
    """Let `key: {<name>: ...}` entries get their key from `placer` (e.g. "puzzle")."""
    KEY_SOURCES[name] = placer


def _cheb(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


Gate = tuple[Cell, ...]   # the cells one lock closes (doors, or passage cells that become doors)


def doorway(info: MapInfo, c: Cell) -> bool:
    """A cell that is or can become a door: '+', or a floor cell in a 1-wide passage (walls '#' on
    two opposite sides, walkable on the other two), so a door block fits between walls."""
    g = info.glyph(c)
    if g == DOOR:
        return True
    if g not in ".,":
        return False
    x, y = c
    wall = lambda p: info.glyph(p) == "#"   # noqa: E731
    ns = wall((x, y - 1)) and wall((x, y + 1)) and info.walkable((x - 1, y)) and info.walkable((x + 1, y))
    we = wall((x - 1, y)) and wall((x + 1, y)) and info.walkable((x, y - 1)) and info.walkable((x, y + 1))
    return ns or we


def gates(info: MapInfo, closed: set[Cell] = frozenset(), max_doors: int = MAX_GATE_DOORS,
          avoid: set[Cell] = frozenset()) -> list[Gate]:
    """Cell sets that cut '<' from '>', at most `max_doors` cells, nearest to '<' first.

    Doorways (`doorway`: doors and 1-wide passage cells) split the reachable cells into areas; a
    run of adjacent doorway cells (a corridor) is one edge of the area graph, and one of its cells
    is enough to close it. Grow a region from the exit's area, one neighbouring area at a time
    (the farthest from '<' first), never taking the start's area: after each step, the corridors
    on the region's border separate '<' from '>'. Borders of at most `max_doors` corridors are
    gates (one cell each: an existing door if the corridor has one, else its middle cell); the
    regions are nested, so the gates come from the exit backward. `closed`: cells locked by hand
    (they count as walls). `avoid`: cells a gate must not use."""
    if info.exit is None or info.exit not in info.dist:
        return []
    cells = [c for c in info.dist if c not in closed]
    ways = {c for c in cells if doorway(info, c) and c not in (info.start, info.exit)}
    area: dict[Cell, int] = {}
    for c in sorted(cells, key=lambda c: (c[1], c[0])):
        if c in area or c in ways:
            continue
        aid = len(set(area.values()))
        for cc in bfs(info.rows, c, walkable, closed | ways):
            area[cc] = aid
    runs: list[tuple[list[Cell], set[int]]] = []            # corridor cells, areas at its ends
    seen: set[Cell] = set()
    for w in sorted(ways, key=lambda c: (c[1], c[0])):
        if w in seen:
            continue
        run, todo, touch = [w], [w], set()
        seen.add(w)
        while todo:
            x, y = todo.pop()
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n in area:
                    touch.add(area[n])
                elif n in ways and n not in seen:
                    seen.add(n)
                    run.append(n)
                    todo.append(n)
        runs.append((sorted(run, key=lambda c: (info.dist[c], c)), touch))
    if info.start not in area or info.exit not in area or area[info.start] == area[info.exit]:
        return []
    start_a, exit_a = area[info.start], area[info.exit]
    area_dist: dict[int, int] = {}
    for c, a in area.items():
        area_dist[a] = min(area_dist.get(a, info.dist[c]), info.dist[c])

    def pick(run: list[Cell]) -> Cell | None:
        ok = [c for c in run if c not in avoid]
        doors = [c for c in ok if info.glyph(c) == DOOR]
        return doors[0] if doors else (ok[len(ok) // 2] if ok else None)

    region, out = {exit_a}, []
    while True:
        border = [r for r in runs if r[1] & region and r[1] - region]
        if border and len(border) <= max_doors:
            gate = tuple(sorted(pick(run) for run, _ in border)) if all(pick(run) for run, _ in border) else None
            if gate and gate not in out:
                out.append(gate)
        nexts = {a for _, t in border for a in t} - region - {start_a}
        if not nexts:
            break
        region.add(max(nexts, key=lambda a: (area_dist.get(a, 0), -a)))
    return sorted(out, key=lambda g: (min(info.dist[c] for c in g), g))


def _order(entries: list[dict]) -> list[dict]:
    """Entries in an order where `before` comes first and `behind` after (stable otherwise).
    cross_check already rejected loops."""
    ids = {e["id"] for e in entries}
    after: dict[str, set[str]] = {e["id"]: set() for e in entries}   # id -> ids that must come first
    for e in entries:
        if e.get("behind") in ids:
            after[e["id"]].add(e["behind"])
        if e.get("before") in ids:
            after[e["before"]].add(e["id"])
    out: list[dict] = []
    todo = list(entries)
    while todo:
        ready = next((e for e in todo if after[e["id"]] <= {o["id"] for o in out}), todo[0])
        out.append(ready)
        todo.remove(ready)
    return out


def _chain(entries: list[dict], cands: list[Gate], depth, rng: random.Random,
           budget: int = 20000) -> list[Gate] | None:
    """One gate per entry, in entry order: each deeper than the one before and sharing no cell
    with it. Depth-first, options in random order (`distance: close|far` and `near` sort them
    instead). None when there is no such chain (or the search budget runs out)."""
    count = [0]

    def options(e: dict, after: list[Gate]) -> list[Gate]:
        last = depth(after[-1]) if after else -1
        used = {c for g in after for c in g}
        opts = [g for g in cands if depth(g) > last and not used & set(g)]
        rng.shuffle(opts)
        if e.get("distance") in ("close", "far"):
            opts.sort(key=depth, reverse=e["distance"] == "far")
        near = next((g for x, g in zip(entries, after) if x["id"] == e.get("near")), None)
        if near is not None:
            opts.sort(key=lambda g: min(_cheb(a, b) for a in g for b in near) > NEAR)
        return opts

    def dfs(after: list[Gate]) -> list[Gate] | None:
        if len(after) == len(entries):
            return after
        for g in options(entries[len(after)], after):
            count[0] += 1
            if count[0] > budget:
                return None
            found = dfs(after + [g])
            if found is not None:
                return found
        return None
    return dfs([])


def _thirds(cells: list[Cell], key, distance: str | None) -> list[Cell]:
    if not distance or len(cells) < 3:
        return cells
    ordered = sorted(cells, key=lambda c: (key(c), c))
    third = max(1, len(ordered) // 3)
    return ordered[:third] if distance == "close" else ordered[-third:]


def place_locks(info: MapInfo, desc: dict, markers: list[dict], rng: random.Random,
                avoid: set[Cell] = frozenset()) -> tuple[list[dict], list[str]]:
    """Returns (markers with lock and key markers added, warnings). Raises PlacementError for a
    required entry that cannot be placed."""
    out = [dict(m) for m in markers]
    warnings: list[str] = []
    entries = [e for e in desc.get("content", []) if e["tool"] == TOOL]
    hand = {m.get("color") for m in out if m.get("kind") == "lock"}
    for e in [e for e in entries if e["color"] in hand]:
        warnings.append(f"{e['id']}: the sidecar already has a {e['color']} lock, kept as placed by hand")
    entries = _order([e for e in entries if e["color"] not in hand])
    if not entries:
        return out, warnings

    def fail(e: dict, msg: str) -> None:
        if e.get("required"):
            raise PlacementError(f"{e['id']}: {msg}")
        warnings.append(f"{e['id']}: {msg}, skipped")

    # 1-2. gates
    hand_locks = {(m["x"], m["y"]) for m in out if m.get("kind") == "lock"}
    near_start = {c for c in info.dist if _cheb(c, info.start) <= 1}
    taken0 = {(m["x"], m["y"]) for m in out}
    cands = gates(info, hand_locks, avoid=near_start | stair_cells(info) | taken0)
    key_cells = {c for c in info.dist if c not in taken0 and info.glyph(c) in ".," and info.openness(c) >= ROOM_OPENNESS}
    # a gate needs room for keys on its start side, and something worth locking behind it
    cands = [g for g in cands
             if MIN_SIDE <= len(key_cells & set(bfs(info.rows, info.start, walkable, hand_locks | set(g))))
             <= len(key_cells) - MIN_SIDE // 2]

    def depth(g: Gate) -> int:
        return min(info.dist[d] for d in g)
    chosen: dict[str, Gate] = {}
    todo = list(entries)
    while todo:
        chain = _chain(todo, cands, depth, rng)
        if chain is not None:
            chosen = {e["id"]: g for e, g in zip(todo, chain)}
            break
        fb = exit_room_fallback(info, todo, cands, depth, rng, hand_locks, near_start | stair_cells(info) | taken0,
                                key_cells)
        if fb is not None:
            chosen, note = fb
            warnings.append(note)
            break
        optional = [e for e in todo if not e.get("required")]
        drop = optional[-1] if optional else todo[-1]
        if not exit_room(info, hand_locks, near_start | stair_cells(info) | taken0, key_cells):
            why = (f"; the exit has no closable enclosure either (no cut of up to {EXIT_ROOM_DOORS} door cells "
                   f"in openings between walls around '>')")
        elif len(todo) > 1:
            why = ("; the exit room can be locked for one lock only, and the locks before it have no "
                   "chokepoint shallower than the exit room")
        else:
            why = ""
        fail(drop, f"no set of up to {MAX_GATE_DOORS} doors cuts '<' from '>' for the {drop['color']} lock "
                   f"(deeper than the locks before it){why}")
        todo.remove(drop)
    for e in entries:
        for k, d in enumerate(chosen.get(e["id"], ())):
            out.append({"kind": "lock", "id": e["id"] if k == 0 else f"{e['id']}_{k + 1}", "source": e["id"],
                        "x": d[0], "y": d[1], "color": e["color"]})

    # 3-4. keys, nearest lock first
    taken = {(m["x"], m["y"]) for m in out} | set(avoid) | stair_cells(info) | {info.start}
    if info.exit:
        taken.add(info.exit)
    for (x, y) in [c for c in info.dist if info.glyph(c) == DOOR]:      # keep doors passable
        taken |= {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)}
    for e in sorted((e for e in entries if e["id"] in chosen), key=lambda e: depth(chosen[e["id"]])):
        key = e.get("key") or {}
        reach = walk(info.rows, out).seen
        cells = [c for c in reach if c not in taken and info.glyph(c) in ".,"
                 and info.openness(c) >= ROOM_OPENNESS]
        cells = _key_filter(info, out, cells, key, chosen, warnings, f"{e['id']}.key")
        if not cells:
            fail(e, f"no free cell for the {e['color']} key on the start side of its door")
            out = [m for m in out if not (m.get("kind") == "lock" and m.get("source") == e["id"])]  # no key, no lock
            continue
        prev = bfs(info.rows, chosen[e["id"]][0], walkable, set(_locked(out)))
        from_door: dict[Cell, int] = {}
        for c, p in prev.items():               # BFS order: parents come first
            from_door[c] = 0 if p is None else from_door[p] + 1
        # off the critical path first, then far from the door (more exploring)
        cells.sort(key=lambda c: (c in info.path, -from_door.get(c, 0), c))
        cell = rng.choice(cells[:max(1, len(cells) // 4)]) if not key.get("distance") else rng.choice(cells)
        marker = None
        source = next((name for name in key if name in KEY_SOURCES or name == "puzzle"), None)
        if source in KEY_SOURCES:
            marker = KEY_SOURCES[source](KeyRequest(info, e, e["color"], key, [cell] + [c for c in cells if c != cell],
                                                    out, rng))
            if marker is None:
                warnings.append(f"{e['id']}: no room fits a {key[source]!r} {source} here: a plain key instead")
        elif source is not None:
            warnings.append(f"{e['id']}: no placer for key source {source!r} yet: a plain key instead")
        if marker is None:
            marker = {"kind": "key", "id": f"{e['id']}_key", "source": e["id"], "x": cell[0], "y": cell[1],
                      "color": e["color"]}
        marker.update(key_texts(e["color"], key, desc.get("language", "en")))
        out.append(marker)
        taken.add((marker["x"], marker["y"]))
        taken |= {tuple(c) for c in marker.get("cells", ())}     # a puzzle's panel, board and chest
        if key.get("spare"):
            spare = sorted((c for c in cells if c not in taken), key=lambda c: (info.dist[c], c))
            if spare:
                out.append({"kind": "key", "id": f"{e['id']}_spare_key", "source": e["id"],
                            "x": spare[0][0], "y": spare[0][1], "color": e["color"],
                            **key_texts(e["color"], key, desc.get("language", "en"))})
                taken.add(spare[0])
            else:
                warnings.append(f"{e['id']}: no free cell for the spare key")
    return out, warnings


def _locked(markers: list[dict]) -> dict[Cell, dict]:
    return {(m["x"], m["y"]): m for m in markers if m.get("kind") == "lock"}


def _key_filter(info: MapInfo, markers: list[dict], cells: list[Cell], key: dict,
                chosen: dict[str, Gate], warn: list[str], where: str) -> list[Cell]:
    """The key's own placement words. `behind` and `before` are the story order: hard. `near`,
    `in_room`, `path`, `distance` are wishes: when one leaves no cell it is dropped, with a
    warning (a map without a treasure room still gets its key)."""
    def soft(word: str, keep: list[Cell]) -> list[Cell]:
        if keep or not cells:
            return keep
        warn.append(f"{where}: no free cell fits {word}: {key[word]!r}, ignored")
        return cells
    def side(lock_id: str) -> set[Cell] | None:
        """Cells reachable with lock `lock_id` closed (None: that lock was not placed)."""
        if lock_id not in chosen:
            return None
        closed = set(_locked(markers)) | set(chosen[lock_id])
        return set(bfs(info.rows, info.start, walkable, closed))
    if key.get("behind"):
        s = side(key["behind"])
        if s is not None:
            cells = [c for c in cells if c not in s]
    if key.get("before"):
        s = side(key["before"])
        if s is not None:
            cells = [c for c in cells if c in s]
    near = key.get("near")
    if near:
        targets = list(chosen.get(near, ())) or [(m["x"], m["y"]) for m in markers if m.get("id") == near]
        if targets:
            cells = soft("near", [c for c in cells if min(_cheb(c, t) for t in targets) <= NEAR])
    if key.get("in_room"):
        cells = soft("in_room", [c for c in cells if info.in_prefab(c, key["in_room"])])
    if key.get("path") == "main":
        cells = soft("path", [c for c in cells if c in info.path])
    elif key.get("path") == "side":
        cells = soft("path", [c for c in cells if c not in info.path])
    return _thirds(cells, lambda c: info.dist[c], key.get("distance"))


# ---------------------------------------------------------------- exit-room fallback

EXIT_ROOM_DOORS = 9      # at most this many door cells close the exit room


def openings(info: MapInfo, avoid: set[Cell] = frozenset()) -> list[Gate]:
    """Straight openings of 1-3 floor cells with a wall, tree or lava at both ends, crossed by the passage
    (walkable on both sides of every cell): where a row of door leaves fits. Wider than a
    `doorway`, so caves and open layouts have some too."""
    out = []
    for c in info.dist:
        for dx, dy in ((1, 0), (0, 1)):
            x, y = c
            if info.glyph((x - dx, y - dy)) not in BLOCKED:
                continue                                  # the run starts right after a wall
            run = []
            while len(run) <= 3 and info.glyph((x, y)) in ".,+" and (x, y) not in avoid:
                run.append((x, y))
                x, y = x + dx, y + dy
            if not 1 <= len(run) <= 3 or info.glyph((x, y)) not in BLOCKED:
                continue
            px, py = dy, dx                               # across the run
            if all(info.walkable((a + px, b + py)) and info.walkable((a - px, b - py)) for a, b in run):
                out.append(tuple(run))
    return out



def exit_room(info: MapInfo, closed: set[Cell], avoid: set[Cell], key_cells: set[Cell]) -> Gate | None:
    """The door cells that close the smallest enclosure around '>': a minimum cut between '>' and
    '<' through `openings` cells only (at most EXIT_ROOM_DOORS of them), the one nearest '>'. The
    start side must keep MIN_SIDE key cells. None when there is no such cut."""
    cache = info.__dict__.setdefault("_exit_room", {})
    k = (frozenset(closed), frozenset(avoid))
    if k not in cache:
        cache[k] = _exit_cut(info, set(closed), avoid, key_cells)
    return cache[k]


def _exit_cut(info: MapInfo, closed: set[Cell], avoid: set[Cell], key_cells: set[Cell]) -> Gate | None:
    if info.exit is None or info.exit not in info.dist:
        return None
    from_start = bfs(info.rows, info.start, walkable, closed)
    if info.exit not in from_start:
        return None
    dist: dict[Cell, int] = {}
    for c, p in from_start.items():
        dist[c] = 0 if p is None else dist[p] + 1
    cuttable = {c for o in openings(info, avoid) for c in o} - {info.start, info.exit}
    # cut '>' from a ball around '<' that shrinks: the first small cut found closes the smallest
    # enclosure around '>' (the min cut nearest '>')
    radius = 6
    while radius < dist[info.exit]:
        near_start = {c for c, d in dist.items() if d <= dist[info.exit] - radius}
        gate = _min_cut(set(dist), cuttable, info.exit, near_start)
        if gate:
            start_side = bfs(info.rows, info.start, walkable, closed | set(gate))
            if info.exit not in start_side and len(key_cells & set(start_side)) >= MIN_SIDE:
                return gate
        radius = radius * 4 // 3 + 1
    return None


def _min_cut(cells: set[Cell], cuttable: set[Cell], src_cell: Cell, sinks: set[Cell]) -> Gate | None:
    """A minimum vertex cut (unit capacities, only `cuttable` cells) between `src_cell` and every
    cell of `sinks`, the one nearest the source; None if it needs more than EXIT_ROOM_DOORS cells.
    Max flow with augmenting paths over cells split in (c, 0) -> (c, 1)."""
    flow: dict[tuple, int] = {}

    def residual(u, v) -> bool:
        if u[0] == v[0]:                                   # the inner edge of one cell, or its reverse
            if u[1] == 0:
                return u[0] not in cuttable or flow.get((u, v), 0) < 1
            return flow.get((v, u), 0) > 0
        if u[1] == 1:                                      # out -> next cell in: unbounded
            return True
        return flow.get((v, u), 0) > 0                     # in <- previous cell out, reversed

    def step(u):
        (x, y), side = u
        yield ((x, y), 1 - side)
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in cells:
                yield (n, 1 - side)

    src = (src_cell, 1)

    def reach():
        prev = {src: None}
        todo = [src]
        for u in todo:
            for v in step(u):
                if v not in prev and residual(u, v):
                    prev[v] = u
                    if v[1] == 0 and v[0] in sinks:
                        return prev, v
                    todo.append(v)
        return prev, None

    for _ in range(EXIT_ROOM_DOORS + 1):
        prev, end = reach()
        if end is None:
            break
        v = end
        while prev[v] is not None:
            u = prev[v]
            if flow.get((v, u), 0) > 0:
                flow[(v, u)] -= 1
            else:
                flow[(u, v)] = flow.get((u, v), 0) + 1
            v = u
    else:
        return None                                        # more than EXIT_ROOM_DOORS cells
    if end is not None:
        return None
    return tuple(sorted(c for c in cuttable if (c, 0) in prev and (c, 1) not in prev))



def exit_room_fallback(info: MapInfo, todo: list[dict], cands: list[Gate], depth, rng: random.Random,
                       closed: set[Cell], avoid: set[Cell], key_cells: set[Cell]):
    """When no chain of gates fits: the last entry in story order, if required, locks the exit
    room; the entries before it take real gates shallower than that. Returns ({id: gate}, warning)
    or None. Only one entry ever uses it."""
    last = todo[-1]
    if not last.get("required"):
        return None
    room = exit_room(info, closed, avoid, key_cells)
    if room is None:
        return None
    sub = [g for g in cands if depth(g) < depth(room) and not set(g) & set(room)]
    chain = _chain(todo[:-1], sub, depth, rng)
    if chain is None:
        return None
    chosen = {e["id"]: g for e, g in zip(todo[:-1], chain)}
    chosen[last["id"]] = room
    return chosen, (f"{last['id']}: no chokepoint between '<' and '>', the {last['color']} lock closes the exit "
                    f"room instead ({len(room)} door cells)")
