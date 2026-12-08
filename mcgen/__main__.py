"""CLI: python -m mcgen --gen spotty --seed 42 --out maps/spotty_42.txt --png"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import prefab
from .generators import GENERATORS
from .mapio import write_map
from .pipeline import GenerationError, Result, generate
from .preview import write_png


def _param(text: str) -> tuple[str, object]:
    key, _, value = text.partition("=")
    if not value:
        raise argparse.ArgumentTypeError("use key=value")
    for conv in (int, float):
        try:
            return key, conv(value)
        except ValueError:
            pass
    if value.lower() in ("true", "false"):
        return key, value.lower() == "true"
    return key, value


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mcgen", description="Generate a dungeon map (.txt, ADR 0002).")
    ap.add_argument("--gen", choices=sorted(GENERATORS))
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", help="output .txt path")
    ap.add_argument("--width", type=int, default=80)
    ap.add_argument("--height", type=int, default=70)
    ap.add_argument("--param", type=_param, action="append", default=[], help="generator param key=value")
    ap.add_argument("--no-trim", action="store_true", help="keep solid wall instead of void far from floor")
    ap.add_argument("--png", action="store_true", help="also write a .png preview next to --out")
    ap.add_argument("--print", action="store_true", help="print the map to stdout")
    ap.add_argument("--prefabs", type=int, default=0, help="number of random prefabs to place")
    ap.add_argument("--prefab", default="", help="comma-separated prefab names to place")
    ap.add_argument("--prefab-tags", default="", help="random prefabs only with one of these tags")
    ap.add_argument("--json", action="store_true", help="always write the .json sidecar (default: only with prefabs)")
    ap.add_argument("--list-prefabs", action="store_true", help="list prefabs and exit")
    args = ap.parse_args(argv)

    if args.list_prefabs:
        for p in prefab.library().values():
            w, h = p.size
            print(f"{p.name:20} {w:>2}x{h:<2} weight={p.weight:<3} tags={' '.join(sorted(p.tags))}")
        return 0
    if args.gen is None or args.seed is None:
        ap.error("--gen and --seed are required")
    params = dict(args.param)
    if args.prefabs:
        params["prefabs"] = args.prefabs
    if args.prefab:
        params["prefab"] = args.prefab
    if args.prefab_tags:
        params["prefab_tags"] = args.prefab_tags

    try:
        res = generate(args.gen, args.seed, args.width, args.height, trim=not args.no_trim, **params)
    except GenerationError as e:
        print(e, file=sys.stderr)
        return 1

    if args.out:
        write_outputs(args.out, res, png=args.png, sidecar=args.json or bool(res.prefabs))
    if args.print or not args.out:
        print(res.grid)
    print(summary(res), file=sys.stderr)
    return 0


def write_outputs(out: str | Path, res: Result, png: bool = False, sidecar: bool = True) -> None:
    """The map .txt at `out`; next to it the .png preview and the .json sidecar, if asked."""
    out = Path(out)
    write_map(out, res.grid)
    if png:
        write_png(out.with_suffix(".png"), res.grid)
    if sidecar:
        out.with_suffix(".json").write_text(json.dumps(res.sidecar(), indent=1) + "\n", encoding="utf-8", newline="\n")


def summary(res: Result) -> str:
    """One line about a generated map, as the CLI prints it."""
    return (f"{res.generator} seed={res.seed} attempt={res.attempt} floor={res.floor_pct:.1f}% "
            f"entrance={res.entrance} exit={res.exit}"
            + (f" prefabs={','.join(p.name for p in res.prefabs)}" if res.prefabs else ""))


if __name__ == "__main__":
    sys.exit(main())
