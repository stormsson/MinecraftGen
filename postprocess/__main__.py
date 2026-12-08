"""CLI: python -m postprocess MAP.txt ADVENTURE.yaml [--seed N] [--out maps/NAME.txt]

Writes a copy of the map grid and an enriched sidecar JSON next to it, ready for
`python -m mcexport`. The input map and its JSON are not changed.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from mccommon.config import datapack_dir, load_config
from mccommon.grid import anchor_cell
from mccommon.mapread import map_info, read_map
from mccommon.sidecar import SIDECAR_VERSION, validate_sidecar
from mccommon.themes import theme_name

from . import dungeon_map, registry
from .checks import check_level
from .description import DescriptionError, load_description
from .mapinfo import analyse
from .monsters import PlacementError


def wants_map(desc: dict) -> bool:
    start = desc.get("start")
    return bool(start) and start.get("map", True)


MAX_ATTEMPTS = 8    # placement retries (derived seeds) before giving up


class CheckError(ValueError):
    """Placement never passed the checks (postprocess/checks.py)."""

    def __init__(self, message: str, problems: list[str]):
        self.problems = problems
        super().__init__(message + "".join(f"\n  - {p}" for p in problems))


def required_ids(desc: dict) -> list[str]:
    """Ids of required description entries that a registered placer places: the checks need them
    reached (written to the sidecar as postprocess.required, so mcexport checks them too)."""
    placed = registry.placed_tools()
    return [e["id"] for e in desc.get("content", []) if e.get("required") and e["tool"] in placed]


def run(map_path: Path, desc_path: Path, seed: int, options: dict | None = None,
        ident: str = "dungeon", export: dict | None = None) -> tuple[dict, list[str], dict | None]:
    """Returns (sidecar dict, warnings, dungeon map or None: {colors, scale, center, tracking}).
    `options`: the postprocess section of config.json (safe_radius, spacing).
    `export`: the export section of config.json. With placement "fixed" the map sits on the real
    blocks and shows the player.
    Placement is checked (postprocess/checks.py); on problems it is retried with derived seeds,
    then CheckError lists them."""
    m = read_map(map_path)
    rows, meta = m.rows, m.meta
    problems = validate_sidecar(meta) if meta else []     # hand-placed markers: schema first, then checks
    if problems:
        raise ValueError(f"{map_path.with_suffix('.json').name} does not match the sidecar schema:"
                         + "".join(f"\n  {p}" for p in problems))
    desc = load_description(desc_path)
    info = analyse(rows, meta)
    dmap = None
    if wants_map(desc):
        ex = export or {}
        if ex.get("placement") == "fixed" and ex.get("origin"):
            colors, scale, cx, cz = dungeon_map.render_world(
                rows, meta.get("markers"), int(ex.get("scale", 2)), anchor_cell(rows, ex.get("anchor", "entrance")),
                (int(ex["origin"][0]), int(ex["origin"][-1])))
            dmap = {"colors": colors, "scale": scale, "center": (cx, cz), "tracking": True}
        else:
            dmap = {"colors": dungeon_map.render(rows, meta.get("markers")), "scale": 0, "center": (0, 0),
                    "tracking": False}
    mid = dungeon_map.map_id(ident, dmap["colors"], dmap["center"]) if dmap else None
    theme = theme_name(map_info(m)["generator"], (export or {}).get("theme"))
    required = required_ids(desc)
    problems: list[str] = []
    for attempt in range(MAX_ATTEMPTS):
        pseed = seed if attempt == 0 else f"{seed}.{attempt}"     # derived seed for a retry
        ctx = registry.PlaceContext(info, desc, pseed, dict(options or {}), theme, mid)
        markers, warnings = registry.place_all(ctx, meta.get("markers", []))
        problems = check_level(rows, markers, required, options)
        if not problems:
            break
    else:
        raise CheckError(f"{map_path.name}: no valid placement in {MAX_ATTEMPTS} attempts", problems)
    out = {"sidecar_version": SIDECAR_VERSION, **meta, "markers": markers,
           "postprocess": {"seed": seed, "description": desc_path.as_posix(), "title": desc["title"]}}
    out["sidecar_version"] = SIDECAR_VERSION      # first key, and this program's version
    if attempt:
        out["postprocess"]["attempt"] = attempt
    if required:
        out["postprocess"]["required"] = required
    out["postprocess"].update(ctx.sidecar)
    if mid is not None:
        out["postprocess"]["map_id"] = mid
    out.setdefault("entrance", list(info.start))
    if info.exit:
        out.setdefault("exit", list(info.exit))
    return out, warnings, dmap


def load_cfg(config: str | None) -> dict:
    try:
        return load_config(config)
    except (ValueError, FileNotFoundError):
        return {}


def world_dir(cfg: dict, world: str | None) -> Path | None:
    """The Minecraft world folder from config.json (same lookup as mcexport), or None."""
    try:
        return datapack_dir(cfg, world).parent.parent
    except (ValueError, FileNotFoundError, KeyError):
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="postprocess", description="Place adventure content on a map.")
    ap.add_argument("map", help="map .txt (its .json sidecar is read if present)")
    ap.add_argument("description", help="adventure description .yaml")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", help="output map .txt (default maps/<map>_<adventure>.txt); the .json goes next to it")
    ap.add_argument("--config", help="config file: world folder, postprocess options (default: ./config.json)")
    ap.add_argument("--world", help="world folder name in <minecraft_dir>/saves, for the dungeon map file")
    ap.add_argument("--no-world", action="store_true",
                    help="write no dungeon map file into a world, only the copy next to --out")
    args = ap.parse_args(argv)

    map_path, desc_path = Path(args.map), Path(args.description)
    out_path = Path(args.out) if args.out else Path("maps") / f"{map_path.stem}_{desc_path.stem}.txt"
    try:
        ident = out_path.stem.lower()
        cfg = load_cfg(args.config)
        sidecar, warnings, dmap = run(map_path, desc_path, args.seed, options=cfg.get("postprocess"), ident=ident,
                                      export=cfg.get("export"))
    except DescriptionError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except (PlacementError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    problems = validate_sidecar(sidecar)      # mccommon/schema/sidecar.schema.json
    if problems:
        print(f"error: the sidecar for {out_path} does not match the sidecar schema; nothing written:", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.resolve() != map_path.resolve():
        shutil.copyfile(map_path, out_path)
    out_path.with_suffix(".json").write_text(json.dumps(sidecar, indent=1) + "\n", encoding="utf-8")
    if dmap is not None:
        mid = sidecar["postprocess"]["map_id"]
        dat = dungeon_map.map_nbt(dmap["colors"], dmap["scale"], dmap["center"], dmap["tracking"])
        out_path.with_suffix(".map.dat").write_bytes(dat)        # a copy, for inspection
        wdir = None if args.no_world else world_dir(cfg, args.world)
        if wdir is None:
            print(f"warning: {'--no-world' if args.no_world else 'no world in config.json'}: copy "
                  f"{out_path.with_suffix('.map.dat')} to <world>/data/map_{mid}.dat, or the dungeon map stays blank",
                  file=sys.stderr)
        else:
            target = wdir / "data" / f"map_{mid}.dat"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(dat)
            print(f"dungeon map: {target}" + (" (shows the player)" if dmap["tracking"] else
                                                   " (plan only: placement is not 'fixed')"))
    mobs = [m for m in sidecar["markers"] if m.get("kind") == "monster" and m.get("mob")]
    start = [m["kind"] for m in sidecar["markers"] if m.get("source", "").startswith("start.")]
    forge = any(m.get("source") == "rooms.forge" for m in sidecar["markers"])
    print(f"{out_path}: start room {', '.join(start) or 'empty'}; "
          f"{len(mobs)} monster spots, {sum(m['count'] for m in mobs)} mobs, "
          f"{sum(m.get('kind') == 'decor' for m in sidecar['markers'])} decorations"
          + ("; forge room" if forge else ""))
    print(f"next: python -m mcexport {out_path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
