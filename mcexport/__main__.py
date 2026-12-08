"""CLI: python -m mcexport maps/stronghold_42.txt [more.txt ...] [--world NAME | --out DIR]
       python -m mcexport --list | --prune ID [ID ...] [--world NAME | --out DIR]"""
from __future__ import annotations

import argparse
import sys

from mccommon.config import datapack_dir, load_config
from mccommon.mapread import map_info, read_map
from mccommon.sidecar import jsonschema_available, validate_sidecar
from postprocess.checks import check_level

from .datapack import DEFAULT_EXPORT, dungeon_id, export_model, pack_ids, prune_datapack, write_datapack
from .manifest import MANIFEST, list_lines, manifest_entry, overlaps, read_manifest
from .palette import merge_palette
from .voxels import build_model


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mcexport", description="Export map .txt files to a Minecraft datapack.")
    ap.add_argument("maps", nargs="*", help="map .txt files (ADR 0002)")
    ap.add_argument("--config", help="config file (default: ./config.json if present)")
    ap.add_argument("--world", help="world folder name in <minecraft_dir>/saves (overrides config)")
    ap.add_argument("--out", help="datapack folder to write (overrides world/config)")
    ap.add_argument("--id", help="function name, single map only (default: map file name)")
    ap.add_argument("--anchor", choices=["entrance", "center", "corner"], help="map cell built at the player's feet")
    ap.add_argument("--placement", choices=["front", "feet", "fixed"],
                    help="front: build ahead of you (default); feet: anchor cell at your feet; fixed: at export.origin")
    ap.add_argument("--player", help="player the build is placed around (default @s: whoever runs the function)")
    ap.add_argument("--no-check", action="store_true",
                    help="skip the solvability checks (postprocess/checks.py) that gate the export")
    ap.add_argument("--dry-run", action="store_true", help="print stats, write nothing")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="list the dungeons in the pack, write nothing")
    mode.add_argument("--prune", nargs="+", metavar="ID", help="remove these dungeons from the pack")
    args = ap.parse_args(argv)
    if (args.list or args.prune) and args.maps:
        ap.error("--list and --prune take no map files")
    if not (args.list or args.prune or args.maps):
        ap.error("give map files, --list or --prune")

    try:
        cfg = load_config(args.config)
        if args.list:
            return list_pack(datapack_dir(cfg, args.world, args.out))
        if args.prune:
            return prune_pack(datapack_dir(cfg, args.world, args.out), args.prune)
        pal = merge_palette(cfg.get("palette"))
        opt = {**DEFAULT_EXPORT, **cfg.get("export", {})}
        for key in ("anchor", "placement", "player"):
            if getattr(args, key) is not None:
                opt[key] = getattr(args, key)
        if args.id and len(args.maps) != 1:
            raise ValueError("--id works with a single map")
        exports = []
        if not jsonschema_available():
            print("warning: jsonschema not installed: sidecar not validated", file=sys.stderr)
        for path in args.maps:
            m = read_map(path)
            problems = validate_sidecar(m.meta) if m.meta else []
            if problems:
                raise ValueError(f"{path}: the sidecar JSON does not match the sidecar schema:\n  "
                                 + "\n  ".join(problems))
            if not args.no_check:
                problems = check_level(m.rows, m.meta.get("markers"),
                                       (m.meta.get("postprocess") or {}).get("required", []), cfg.get("postprocess"))
                if problems:
                    raise ValueError(f"{path}: {len(problems)} check problem(s), nothing written "
                                     "(--no-check to export anyway)" + "".join(f"\n  - {p}" for p in problems))
            model = build_model(m, pal, opt["anchor"], int(opt["scale"]))
            exp = export_model(model, dungeon_id(args.id or m.name), source=path, options=opt,
                               markers=m.meta.get("markers"), meta=map_info(m))
            exports.append(exp)
            for w in exp.warnings:
                print(f"warning: {path}: {w}", file=sys.stderr)
            print(f"{exp.ident}: {exp.size[0]}x{exp.size[1]}x{exp.size[2]}, {exp.blocks} blocks, "
                  f"{exp.commands} commands, {exp.parts} parts")
        try:
            out = datapack_dir(cfg, args.world, args.out)
            old = read_manifest(out)
        except (ValueError, FileNotFoundError):
            if not args.dry_run:
                raise
            out, old = None, {}   # dry run without a pack: check the maps against each other only
        for w in overlaps([manifest_entry(e, int(opt["scale"])) for e in exports], old):
            print(f"warning: fixed builds overlap: {w}; resetting one clears the other", file=sys.stderr)
        if args.dry_run:
            return 0
        write_datapack(out, exports, opt)
    except (ValueError, FileNotFoundError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(f"wrote {out}")
    print("in game: /reload, then " + ", ".join(f"/function mcgen:{e.ident}" for e in exports))
    return 0


def list_pack(out) -> int:
    if not out.is_dir():
        print(f"no data pack at {out}")
        return 0
    lines = list_lines(read_manifest(out), pack_ids(out))
    print(f"{out}: {len(lines)} dungeon(s)" + ("" if (out / MANIFEST).exists() else ", no manifest"))
    for line in lines:
        print(f"  {line}")
    return 0


def prune_pack(out, ids: list[str]) -> int:
    if not out.is_dir():
        raise FileNotFoundError(f"no data pack at {out}")
    for p in prune_datapack(out, ids):
        print(f"removed {p}")
    print(f"pruned {', '.join(dict.fromkeys(ids))} from {out}")
    print("in game: /reload (a dungeon already built stays in the world: run /function mcgen:<id>/reset "
          "before pruning to clear it)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
