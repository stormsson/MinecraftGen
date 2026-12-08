"""Pack manifest: which dungeons a data pack holds, from which map, where they go.

File `<pack>/mcgen_manifest.json`, next to pack.mcmeta. Minecraft reads only pack.mcmeta and data/
at the pack root, so it ignores this file. Format:

  {"format": 1, "dungeons": [entry, ...]}   (sorted by id)

Entry: id, placement (front/feet/fixed), origin ([x, z] with fixed, else null), size ([x, y, z] in
blocks), box (fixed only, else null: world x/z ranges plus y_rel, the y range relative to the ground
level at the origin, which is only found in game), source (map path), source_sha256, exported_at
(UTC, ISO 8601), scale.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

MANIFEST = "mcgen_manifest.json"
FORMAT = 1


def manifest_path(out_dir: str | Path) -> Path:
    return Path(out_dir) / MANIFEST


def source_hash(path: str | Path) -> str | None:
    """sha256 of the map .txt, then its .json and .height.txt sidecars when present; None without the map."""
    p = Path(path)
    if not p.is_file():
        return None
    h = hashlib.sha256()
    for f in (p, p.with_suffix(".json"), p.with_suffix(".height.txt")):
        if f.is_file():
            h.update(f"\0{f.name}\0".encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def world_box(exp) -> dict | None:
    """Fixed placement: the build + reset area in world x/z (y relative to the ground). Else None."""
    if exp.placement != "fixed" or exp.origin is None or exp.box is None:
        return None
    (x0, y0, z0), (x1, y1, z1) = exp.box
    ox, oz = exp.origin
    return {"x": [ox + x0, ox + x1], "z": [oz + z0, oz + z1], "y_rel": [y0, y1]}


def manifest_entry(exp, scale: int, now: datetime | None = None) -> dict:
    """Entry for one Export (mcexport.datapack)."""
    now = now or datetime.now(timezone.utc)
    return {
        "id": exp.ident,
        "placement": exp.placement,
        "origin": list(exp.origin) if exp.placement == "fixed" and exp.origin else None,
        "size": list(exp.size),
        "box": world_box(exp),
        "source": str(Path(exp.source).resolve().as_posix()) if exp.source else "",
        "source_sha256": source_hash(exp.source) if exp.source else None,
        "exported_at": now.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "scale": scale,
    }


def read_manifest(out_dir: str | Path) -> dict[str, dict]:
    """Entries by id; {} when the pack has no manifest (new pack, or exported before manifests)."""
    p = manifest_path(out_dir)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        return {e["id"]: e for e in data["dungeons"]}
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{p}: unreadable manifest ({e}); fix or delete it") from e


def write_manifest(out_dir: str | Path, entries: dict[str, dict]) -> Path:
    p = manifest_path(out_dir)
    data = {"format": FORMAT, "dungeons": [entries[i] for i in sorted(entries)]}
    p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return p


def update_manifest(out_dir: str | Path, exports: list, scale: int) -> Path:
    """Replace the entries of the exported dungeons, keep the others."""
    entries = read_manifest(out_dir)
    now = datetime.now(timezone.utc)
    for exp in exports:
        entries[exp.ident] = manifest_entry(exp, scale, now)
    return write_manifest(out_dir, entries)


def _meets(a: dict, b: dict) -> bool:
    """Do two world boxes share a column? Only x/z: the ground level of each spot is unknown here."""
    return all(a[k][0] <= b[k][1] and b[k][0] <= a[k][1] for k in ("x", "z"))


def box_text(box: dict) -> str:
    return f"x {box['x'][0]}..{box['x'][1]} z {box['z'][0]}..{box['z'][1]}"


def overlaps(new: list[dict], old: dict[str, dict]) -> list[str]:
    """Warnings for fixed builds whose boxes meet: each new entry against the other new ones and
    against the old entries of other ids (an old entry with a re-exported id is being replaced)."""
    out = []
    fresh = [e for e in new if e.get("box")]
    for i, a in enumerate(fresh):
        for b in fresh[i + 1:]:
            if a["id"] != b["id"] and _meets(a["box"], b["box"]):
                out.append(f"{a['id']} ({box_text(a['box'])}) overlaps {b['id']} ({box_text(b['box'])}), "
                           "both in this export")
    new_ids = {e["id"] for e in new}
    for a in fresh:
        for b in old.values():
            if b["id"] not in new_ids and b.get("box") and _meets(a["box"], b["box"]):
                out.append(f"{a['id']} ({box_text(a['box'])}) overlaps {b['id']} ({box_text(b['box'])}), "
                           "already in the pack")
    return out


def list_lines(entries: dict[str, dict], function_ids: set[str]) -> list[str]:
    """One line per dungeon of the pack: manifest entries, plus ids with functions and no entry."""
    lines = []
    for i in sorted(set(entries) | function_ids):
        e = entries.get(i)
        if e is None:
            lines.append(f"{i}: unknown (exported before manifests)")
            continue
        where = f"origin {e['origin']}, {box_text(e['box'])}" if e.get("box") else "relative to the player"
        size = "x".join(str(v) for v in e.get("size") or [])
        missing = "" if i in function_ids else " [functions missing]"
        lines.append(f"{i}: {e['placement']}, {where}, size {size}, scale {e.get('scale')}, "
                     f"from {e.get('source') or '?'}, exported {e.get('exported_at')}{missing}")
    return lines
