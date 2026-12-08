"""CLI: python -m mcgen --gen spotty --seed 42 --out maps/spotty_42.txt --png"""
from __future__ import annotations

import argparse
import sys

from .generators import GENERATORS
from .mapio import write_map
from .pipeline import GenerationError, generate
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
    ap.add_argument("--gen", choices=sorted(GENERATORS), required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", help="output .txt path")
    ap.add_argument("--width", type=int, default=80)
    ap.add_argument("--height", type=int, default=70)
    ap.add_argument("--param", type=_param, action="append", default=[], help="generator param key=value")
    ap.add_argument("--no-trim", action="store_true", help="keep solid wall instead of void far from floor")
    ap.add_argument("--png", action="store_true", help="also write a .png preview next to --out")
    ap.add_argument("--print", action="store_true", help="print the map to stdout")
    args = ap.parse_args(argv)

    try:
        res = generate(args.gen, args.seed, args.width, args.height, trim=not args.no_trim, **dict(args.param))
    except GenerationError as e:
        print(e, file=sys.stderr)
        return 1

    if args.out:
        write_map(args.out, res.grid)
        if args.png:
            write_png(args.out.rsplit(".", 1)[0] + ".png", res.grid)
    if args.print or not args.out:
        print(res.grid)
    print(f"{res.generator} seed={res.seed} attempt={res.attempt} floor={res.floor_pct:.1f}% "
          f"entrance={res.entrance} exit={res.exit}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
