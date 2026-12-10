# CLAUDE.md

Guidance for Claude sessions working in this repository. All docs are written in English.

## Commands

- Tests: `python -m unittest` (whole suite, about 2 minutes); one module: `python -m unittest tests.test_locks`.
- Lint: `ruff check .` (config in `pyproject.toml`; do not mass-reformat, fix what you touch).
- Generate: `python -m mcgen --gen basic --seed 124 --out maps/basic_124.txt --png`
- Post-process: `python -m postprocess MAP.txt ADVENTURE.yaml --seed N [--out maps/NAME.txt]`
- Export: `python -m mcexport MAP.txt [--out DIR] [--dry-run]`
- All three from the adventure's `map:` block: `python -m mcgen.build ADVENTURE.yaml [--out DIR] [--dry-run]`
- Find a map seed that places every entry of an adventure: add `--search 30` to the build (seconds,
  in memory; prints the seed to put in `map.seed`). Never loop over seeds with one build per seed.
- Python: 3.11+. The project venv is `.venv`; on the author's PC use `python`, not `python3`.

## Layout and layering

- `mccommon/`: shared helpers, standard library only. Imports none of the other packages.
- `mcgen/`: map generators. Imports neither `postprocess`, `mcexport` nor `rules`. One exception:
  `mcgen/build.py`, the whole-pipeline orchestrator (`python -m mcgen.build`), runs postprocess and
  mcexport; it imports them inside functions, and no other mcgen module imports it.
- `rules/`: exporter rules (voxel model transforms, command hooks) plus pure grid checks
  (`rules.locks.check_access`, `rules.traps.check_traps`). May import `mccommon`.
- `postprocess/`: places adventure content as sidecar markers. Reads maps with `mccommon.mapread`
  and never imports `mcexport.__main__`.
- `mcexport/`: map + sidecar -> voxel model -> data pack. Never imports `postprocess.__main__`.
- `tests/test_layering.py` enforces these rules.

## Conventions

- Maps are ASCII grids (ADR 0002, `docs/dcss-generator/map-format.md`); cells are `(x, y)` =
  (column, row). Sidecar JSON next to the `.txt` holds metadata and `markers`.
- Everything is seeded and deterministic: same map + seed = same output. Each placement tool
  uses its own generator, `random.Random(f"{seed}:{tool}")`, so adding one tool never moves what
  another placed.
- Rules never touch files or the map grid; post-processing never touches Minecraft.
- Placement tools are registered in `postprocess/registry.py` (`TOOLS`, ordered `PLACERS`); a new
  tool needs a registry entry, a row in `docs/post-processing/tools.md` with the same status, and
  its marker kind in the sidecar schema. Placement is checked by `postprocess/checks.py`.
- Keep docs in `docs/` in step with the code (status lines, `docs/tasks.md`).
- Tests never write to a real Minecraft world: export only with `--out` to a temp folder.
- Commit in small logical commits.

## Making an adventure

The whole pipeline takes about 2 seconds; budget the time for writing the YAML, not for builds.

1. Copy the closest adventure in `examples/adventures/` (git-ignored, local only) and edit it;
   `docs/post-processing/adventure-description.md` is the reference.
2. `python -m mcgen.build ADVENTURE.yaml --search 30`, then put the seed it keeps in `map.seed`.
   A different export origin goes in `config.json` (back it up first).
3. An adventure file is not code: when no `.py` changed, do not run the test suite or lint (the
   build's checks are the test). When code changed, run the suite once, in the background.
