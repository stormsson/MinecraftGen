"""Adventure description: load a YAML file, check it against the JSON Schema, then run the
cross-checks a schema cannot express (unique ids, references, lock order, kid-safe mobs).

    from postprocess import load_description
    desc = load_description("examples/adventures/golden_carrot.yaml")

Every problem is collected; DescriptionError carries the full list in `.problems`.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from rules.locks import TOOL as LOCKS

SCHEMA_PATH = Path(__file__).parent / "schema" / "adventure.schema.json"

# mobs allowed with audience: kids. Weak or slow, nothing that destroys blocks or one-shots.
KID_MOBS = frozenset({
    "zombie", "husk", "drowned", "skeleton", "stray", "spider", "cave_spider",
    "slime", "silverfish", "zombie_villager", "pillager", "vindicator",
})
MAX_LOCKS = LOCKS["max_per_level"]  # one per color
LOCK_TOOL = LOCKS["name"]           # "colored_lock"
REF_FIELDS = ("near", "behind", "before")


class DescriptionError(ValueError):
    def __init__(self, source: str, problems: list[str]):
        self.source = source
        self.problems = problems
        super().__init__(f"{source}: {len(problems)} problem(s)\n" + "\n".join(f"  - {p}" for p in problems))


@lru_cache(maxsize=1)
def schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def load_description(path: str | Path) -> dict:
    """Read and check a description file. Returns the parsed dict with defaults filled."""
    import yaml

    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise DescriptionError(str(path), [f"YAML: {e}"]) from e
    return validate_description(data, source=str(path))


def validate_description(data: Any, source: str = "<description>") -> dict:
    """Check a parsed description. Raises DescriptionError with every problem found."""
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(schema())
    problems = [_schema_message(e) for e in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))]
    if problems:  # cross-checks assume a well-formed document
        raise DescriptionError(source, problems)
    problems = cross_check(data)
    if problems:
        raise DescriptionError(source, problems)
    return _with_defaults(data)


def _schema_message(err) -> str:
    where = "/".join(str(p) for p in err.absolute_path) or "(top)"
    return f"{where}: {err.message}"


def _mob(name: str) -> str:
    return name.removeprefix("minecraft:")


def cross_check(data: dict) -> list[str]:
    problems: list[str] = []
    content = data.get("content", [])
    by_id: dict[str, dict] = {}
    for e in content:
        if e["id"] in by_id:
            problems.append(f"content: duplicate id '{e['id']}'")
        by_id[e["id"]] = e

    locks = [e for e in content if e["tool"] == LOCK_TOOL]
    if len(locks) > MAX_LOCKS:
        problems.append(f"content: {len(locks)} colored locks, max {MAX_LOCKS}")
    seen_colors: dict[str, dict] = {}
    for lock in locks:
        other = seen_colors.setdefault(lock["color"], lock)
        if other is not lock:
            problems.append(f"{lock['id']}: color {lock['color']} already used by '{other['id']}'")

    dropped: set[str] = set()
    for e in content:
        _check_refs(e["id"], e, by_id, problems)
        if e["tool"] == LOCK_TOOL and "key" in e:
            _check_refs(f"{e['id']}.key", e["key"], by_id, problems, own_lock=e["id"])
            key = e["key"]
            if key.get("puzzle") and key.get("spare"):
                problems.append(f"{e['id']}.key: spare and puzzle together (the puzzle is the only key source)")
            if "difficulty" in key and not key.get("puzzle"):
                problems.append(f"{e['id']}.key: difficulty needs a puzzle")
        if e.get("behind") and e.get("behind") == e.get("before"):
            problems.append(f"{e['id']}: behind and before the same lock '{e['behind']}'")
        for drop in e.get("drops", []):
            if isinstance(drop, str):
                target = by_id.get(drop)
                if target is None:
                    problems.append(f"{e['id']}: drop '{drop}' is not a content id")
                elif target["tool"] != "special_item":
                    problems.append(f"{e['id']}: drop '{drop}' must be a special_item, not {target['tool']}")
                else:
                    dropped.add(drop)

    for e in content:
        if e["tool"] == "special_item" and e.get("in") == "drop" and e["id"] not in dropped:
            problems.append(f"{e['id']}: in: drop, but no boss drops it")
        if e["id"] in dropped and e.get("in") != "drop":
            problems.append(f"{e['id']}: dropped by a boss, so it needs in: drop")
        if e["id"] in dropped and any(k in e for k in (*REF_FIELDS, "in_room", "path", "distance")):
            problems.append(f"{e['id']}: dropped by a boss, so it takes no placement constraints")

    problems += _lock_cycles(locks)

    if data.get("audience", "kids") == "kids":
        mobs = [("monsters.mobs", m) for m in data.get("monsters", {}).get("mobs", [])]
        mobs += [(e["id"], e["mob"]) for e in content if "mob" in e]
        for where, mob in mobs:
            if _mob(mob) not in KID_MOBS:
                problems.append(f"{where}: mob '{mob}' is not kid-friendly (allowed: {', '.join(sorted(KID_MOBS))})")
    return problems


def _check_refs(where: str, entry: dict, by_id: dict[str, dict], problems: list[str],
                own_lock: str | None = None) -> None:
    """own_lock: set for a key; the key may be near or before its door, never behind it."""
    for field in REF_FIELDS:
        ref = entry.get(field)
        if ref is None:
            continue
        target = by_id.get(ref)
        if target is None:
            problems.append(f"{where}: {field} '{ref}' is not a content id")
        elif own_lock is None and ref == where:
            problems.append(f"{where}: {field} refers to itself")
        elif own_lock is not None and ref == own_lock and field == "behind":
            problems.append(f"{where}: a key cannot be behind its own door")
        elif field in ("behind", "before") and target["tool"] != LOCK_TOOL:
            problems.append(f"{where}: {field} '{ref}' must be a {LOCK_TOOL}, not {target['tool']}")


def _lock_cycles(locks: list[dict]) -> list[str]:
    """A lock behind B, B behind A: no order can open them."""
    after = {lock["id"]: lock.get("behind") for lock in locks}
    problems = []
    for start in after:
        seen, cur = [], start
        while cur in after and cur not in seen:
            seen.append(cur)
            cur = after[cur]
        if cur == start and len(seen) > 1 and start == min(seen):  # report each loop once
            problems.append(f"{start}: locks behind each other in a loop: {' -> '.join(seen + [start])}")
    return problems


def _with_defaults(data: dict) -> dict:
    out = dict(data)
    out.setdefault("language", "en")
    out.setdefault("audience", "kids")
    out.setdefault("content", [])
    entries = []
    for e in out["content"]:
        e = dict(e)
        e.setdefault("required", False)
        tool = e["tool"]
        if tool in ("monster", "item"):
            e.setdefault("count", 1)
        if tool in ("item", "special_item"):
            e.setdefault("in", "chest")
        if tool == "special_item":
            e.setdefault("glint", False)
        if tool == "book":
            e.setdefault("in", "lectern")
        if tool == LOCK_TOOL:
            e["key"] = {"spare": False, **e.get("key", {})}
            if e["key"].get("puzzle"):
                e["key"].setdefault("difficulty", 1)
        entries.append(e)
    out["content"] = entries
    return out
