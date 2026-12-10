# Examples

Sample maps for the reader, made with `python -m mcgen`. File name = generator (or variant) and seed.
See [implementation](../docs/dcss-generator/implementation.md) for the commands and params.

Maps with prefabs (step 8) also have a `.json` sidecar: `basic_prefabs_4`, `forest_prefabs_2`, `stronghold_prefabs_2`, `maze_boss_3` (`--prefabs 3`, or `--prefabs 1 --prefab-tags boss`).

`adventures/` is for your own adventure descriptions. It is in `.gitignore`: adventures stay on your computer and are not part of the repository. The sample adventure used by the tests is `tests/fixtures/golden_carrot.yaml`; `tests/fixtures/basic_124_guerriero.txt` (`--gen basic --seed 124 --width 80 --height 70`) is a map whose `.json` has hand-placed markers (locks, keys, lecterns, treasure chest, named monsters).
