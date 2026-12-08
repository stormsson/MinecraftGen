"""Local settings. `config.json` (gitignored) overrides `config.example.json` defaults.

Lookup: --config PATH, else ./config.json, else no config (CLI flags only).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

NAMESPACE = "mcgen"   # datapack namespace (mcexport re-exports it)


def load_config(path: str | Path | None = None) -> dict:
    if path is None:
        path = Path("config.json")
        if not path.exists():
            return {}
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top level must be an object")
    return data


def default_minecraft_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / ".minecraft"
    home = Path.home()
    mac = home / "Library" / "Application Support" / "minecraft"
    return mac if mac.exists() else home / ".minecraft"


def datapack_dir(cfg: dict, world: str | None = None, out: str | None = None) -> Path:
    """Where the pack goes: --out, else <minecraft_dir>/saves/<world>/datapacks/mcgen."""
    if out:
        return Path(out)
    world = world or cfg.get("world")
    if not world:
        raise ValueError("no world: set 'world' in config.json or pass --world (or --out)")
    mc = Path(os.path.expandvars(os.path.expanduser(cfg["minecraft_dir"]))) if cfg.get("minecraft_dir") \
        else default_minecraft_dir()
    saves = mc / "saves"
    if not saves.is_dir():
        raise FileNotFoundError(f"{saves} not found: check minecraft_dir in config.json")
    wdir = saves / world
    if not (wdir / "level.dat").exists():
        raise FileNotFoundError(f"world {world!r} not found in {saves}")
    return wdir / "datapacks" / NAMESPACE
