"""CLI: python -m mcgen.build ADVENTURE.yaml [--out DIR] [--dry-run] [--seed N] [--maps-dir DIR] [--search N]

One command for the whole pipeline, driven by the adventure's `map:` block:

0. with --search N: try map seeds seed, seed+1, ... (N at most) and keep the first that places
   every entry with no warning (else the one with the fewest), all in memory, in about a second
   a seed;

1. generate the map (mcgen.pipeline): <maps-dir>/<gen>_<seed>.txt + .json sidecar + .png preview;
2. post-process it (postprocess): <maps-dir>/<gen>_<seed>_<adventure>.txt + .json;
3. run the checks (postprocess.checks) and report them;
4. export it (mcexport): the data pack in the world, or in --out DIR.

This module is the orchestrator, so it is the one mcgen module that may import postprocess and
mcexport (tests/test_layering.py). It imports them inside functions: `python -m mcgen` and the
rest of mcgen stay standard library only.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from .__main__ import summary, write_outputs
from .pipeline import GenerationError, generate

# defaults of a map: block (postprocess/schema/adventure.schema.json), as the mcgen CLI
MAP_DEFAULTS = {"seed": 1, "width": 80, "height": 70, "prefabs": 0, "trim": True, "params": {}}


class BuildError(Exception):
    """A stage failed; the message says which and why."""


def map_settings(desc: dict, source: str = "adventure") -> dict:
    """The adventure's `map:` block with defaults filled. BuildError without one."""
    block = desc.get("map")
    if not block:
        raise BuildError(f"{source}: no map: block, so there is no map to generate. Add one, e.g.\n"
                         "  map:\n    gen: basic\n    seed: 124\n    prefabs: 4\n"
                         "or run the steps one by one (python -m mcgen, python -m postprocess, python -m mcexport)")
    return {**MAP_DEFAULTS, **block, "params": dict(block.get("params", {}))}


def generator_params(settings: dict) -> dict:
    """Keyword params for mcgen.pipeline.generate, as the mcgen CLI builds them."""
    params = dict(settings["params"])
    if settings["prefabs"]:
        params["prefabs"] = settings["prefabs"]
    if settings.get("prefab"):
        params["prefab"] = ",".join(settings["prefab"])
    if settings.get("prefab_tags"):
        params["prefab_tags"] = ",".join(settings["prefab_tags"])
    return params


def load_adventure(path: Path) -> dict:
    try:
        from postprocess.description import DescriptionError, load_description
    except ImportError as e:
        raise BuildError(f"post-processing needs PyYAML and jsonschema: pip install -e \".[postprocess]\" ({e})") from e
    try:
        return load_description(path)
    except DescriptionError as e:
        raise BuildError(str(e)) from e
    except OSError as e:
        raise BuildError(f"{path}: {e}") from e


def stage_generate(settings: dict, out: Path) -> None:
    try:
        res = generate(settings["gen"], settings["seed"], settings["width"], settings["height"],
                       trim=settings["trim"], **generator_params(settings))
    except TypeError as e:          # a generator param the generator does not take
        raise BuildError(f"map generation failed: map.params: {e}") from e
    except (GenerationError, ValueError, KeyError) as e:
        raise BuildError(f"map generation failed: {e}") from e
    write_outputs(out, res, png=True, sidecar=True)
    print(f"[1/4] map: {out.as_posix()} ({summary(res)})")


def try_seed(settings: dict, adventure: Path, pseed: int | None, cfg: dict, folder: Path) -> tuple[bool, list[str]]:
    """Generate and place the adventure on map seed settings["seed"] in `folder` (no preview, no
    export): (placed and checked, warnings). Post-processing seed `pseed`, default the map seed."""
    from postprocess.__main__ import run
    from postprocess.description import DescriptionError
    from postprocess.monsters import PlacementError

    try:
        res = generate(settings["gen"], settings["seed"], settings["width"], settings["height"],
                       trim=settings["trim"], **generator_params(settings))
    except (GenerationError, TypeError, ValueError, KeyError) as e:
        return False, [f"map generation failed: {e}"]
    base = folder / f"{settings['gen']}_{settings['seed']}.txt"
    write_outputs(base, res, png=False, sidecar=True)
    try:
        _, warnings, _ = run(base, adventure, settings["seed"] if pseed is None else pseed,
                             options=cfg.get("postprocess"), ident=base.stem, export=cfg.get("export"))
    except (DescriptionError, PlacementError, ValueError) as e:     # CheckError is a ValueError
        return False, [str(e).splitlines()[0]]
    return True, warnings


def search_seed(settings: dict, adventure: Path, count: int, pseed: int | None, config: str | None) -> int:
    """The first map seed from settings["seed"] (count tried at most) whose placement passes the
    checks with no warning, else the placed one with the fewest warnings. BuildError if none."""
    from postprocess.__main__ import load_cfg

    cfg = load_cfg(config)
    best: tuple[int, int] | None = None         # (warnings, seed)
    first = settings["seed"]
    with tempfile.TemporaryDirectory() as tmp:
        for seed in range(first, first + count):
            ok, warnings = try_seed({**settings, "seed": seed}, adventure, pseed, cfg, Path(tmp))
            if not ok:
                print(f"[0/4] seed {seed}: fails ({warnings[0]})")
                continue
            print(f"[0/4] seed {seed}: {len(warnings)} warning(s)"
                  + "".join(f"\n        {w}" for w in warnings[:3]) + ("\n        ..." if len(warnings) > 3 else ""))
            if best is None or len(warnings) < best[0]:
                best = (len(warnings), seed)
            if not warnings:
                break
    if best is None:
        raise BuildError(f"no map seed in {first}..{first + count - 1} places this adventure: try a bigger "
                         "map (map.width/height), another gen, fewer entries, or more seeds")
    print(f"[0/4] using map seed {best[1]} ({best[0]} warning(s)); put `seed: {best[1]}` in the adventure's "
          "map: block to keep it")
    return best[1]


def stage_postprocess(base: Path, adventure: Path, seed: int, out: Path, args) -> None:
    from postprocess.__main__ import main as postprocess_main

    argv = [str(base), str(adventure), "--seed", str(seed), "--out", str(out)]
    argv += _opts(args, "config", "world")
    if args.out or args.dry_run:
        argv.append("--no-world")     # the pack does not go to the configured world: nor does the map file
    print(f"[2/4] post-processing (seed {seed})")
    if postprocess_main(argv) != 0:
        raise BuildError(f"post-processing failed for {base.as_posix()} (messages above)")


def stage_checks(out: Path, config: str | None) -> None:
    from mccommon.mapread import read_map
    from postprocess.__main__ import load_cfg
    from postprocess.checks import check_level

    m = read_map(out)
    required = (m.meta.get("postprocess") or {}).get("required", [])
    problems = check_level(m.rows, m.meta.get("markers"), required, load_cfg(config).get("postprocess"))
    if problems:
        raise BuildError(f"{out.as_posix()}: {len(problems)} check problem(s) (--no-check to export anyway)"
                         + "".join(f"\n  - {p}" for p in problems))
    print(f"[3/4] checks: ok ({len(m.meta.get('markers', []))} markers, {len(required)} required entries)")


def stage_export(out: Path, args) -> None:
    from mcexport.__main__ import main as export_main

    argv = [str(out)] + _opts(args, "config", "world", "out")
    if args.dry_run:
        argv.append("--dry-run")
    if args.no_check:
        argv.append("--no-check")
    print("[4/4] export" + (" (dry run: no pack written)" if args.dry_run else ""))
    if export_main(argv) != 0:
        raise BuildError(f"export failed for {out.as_posix()} (messages above)")


def _opts(args, *names: str) -> list[str]:
    out = []
    for name in names:
        value = getattr(args, name)
        if value is not None:
            out += [f"--{name}", str(value)]
    return out


def build(args) -> None:
    adventure = Path(args.adventure)
    settings = map_settings(load_adventure(adventure), adventure.as_posix())
    if args.search:
        settings["seed"] = search_seed(settings, adventure, args.search, args.seed, args.config)
    seed = settings["seed"] if args.seed is None else args.seed
    maps = Path(args.maps_dir)
    base = maps / f"{settings['gen']}_{settings['seed']}.txt"
    placed = maps / f"{base.stem}_{adventure.stem}.txt"
    stage_generate(settings, base)
    stage_postprocess(base, adventure, seed, placed, args)
    if args.no_check:
        print("[3/4] checks: skipped (--no-check)")
    else:
        stage_checks(placed, args.config)
    stage_export(placed, args)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mcgen-build", description="Generate, post-process, check and export an "
                                 "adventure in one go, from the map: block of its description.")
    ap.add_argument("adventure", help="adventure description .yaml with a map: block")
    ap.add_argument("--seed", type=int, help="post-processing seed (default: the map seed)")
    ap.add_argument("--maps-dir", default="maps", help="folder for the generated and post-processed maps (default maps)")
    ap.add_argument("--out", help="data pack folder to write (overrides world/config); the dungeon map file then "
                    "stays next to the map")
    ap.add_argument("--world", help="world folder name in <minecraft_dir>/saves (overrides config)")
    ap.add_argument("--config", help="config file (default: ./config.json if present)")
    ap.add_argument("--dry-run", action="store_true", help="write the maps, but no data pack and nothing in a world")
    ap.add_argument("--no-check", action="store_true", help="skip the checks before the export")
    ap.add_argument("--search", type=int, default=0, metavar="N",
                    help="try up to N map seeds from map.seed and build the first that places every entry "
                    "with no warning (else the one with the fewest)")
    args = ap.parse_args(argv)
    if args.search < 0:
        ap.error("--search: N must be 0 or more")
    try:
        build(args)
    except (BuildError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
