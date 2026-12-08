"""Orchestration rules: game logic around a dungeon that is not part of the map.

A rule can restyle the voxel model before commands are made (transform), and add command
lines to hooks the exporter calls:
  start   as the player, at the player's position, when the build starts
  check   at the dungeon origin marker, chunks loaded, before any block: can stop the build
  built   at the dungeon origin marker, after the last block is placed
  reset   no position (server), when the dungeon is reset: undo what start/built placed
A rule can also write extra functions (functions), called from hooks or command blocks.
Enable rules by name in config.json: "export": {"rules": ["start_teleport"]}.
"""
from __future__ import annotations

import re

from .base import Rule, RuleContext, function_name
from .decor import Decor
from .locks import Locks
from .materials import Materials
from .monsters import Monsters
from .objects import Objects
from .puzzles import Puzzles
from .start_teleport import StartTeleport
from .traps import Traps
from .underground import Underground

RULES: dict[str, type[Rule]] = {
    Underground.name: Underground,
    StartTeleport.name: StartTeleport,
    Materials.name: Materials,
    Locks.name: Locks,
    Monsters.name: Monsters,
    Objects.name: Objects,
    Traps.name: Traps,
    Decor.name: Decor,
    Puzzles.name: Puzzles,
}

HOOKS = ("start", "check", "built", "reset")


def _rules(names: list[str]) -> list[Rule]:
    for name in names:
        if name not in RULES:
            raise ValueError(f"unknown rule {name!r} (known: {', '.join(sorted(RULES))})")
    return [RULES[n]() for n in names]


def transform(names: list[str], model, ctx: RuleContext) -> None:
    """Let the named rules change the model, in the order given."""
    for rule in _rules(names):
        rule.transform(model, ctx)


def collect(names: list[str], ctx: RuleContext) -> dict[str, list[str]]:
    """Lines per hook from the named rules, in the order given."""
    out: dict[str, list[str]] = {h: [] for h in HOOKS}
    for name, rule in zip(names, _rules(names)):
        for hook in HOOKS:
            lines = getattr(rule, f"on_{hook}")(ctx)
            if lines:
                out[hook] += [f"# rule {name}", *lines]
    return out


FUNCTION_NAME = re.compile(r"[a-z0-9_.-]+(/[a-z0-9_.-]+)*")


def collect_functions(names: list[str], ctx: RuleContext) -> dict[str, list[str]]:
    """Extra functions of the named rules, path under rules/ ("<rule>/<name>") -> lines."""
    out: dict[str, list[str]] = {}
    for name, rule in zip(names, _rules(names)):
        for fname, lines in (rule.functions(ctx) or {}).items():
            if not FUNCTION_NAME.fullmatch(fname):
                raise ValueError(f"rule {name}: bad function name {fname!r}")
            out[f"{name}/{fname}"] = list(lines)
    return out


__all__ = ["HOOKS", "RULES", "Rule", "RuleContext", "collect", "collect_functions", "function_name",
           "transform"]
