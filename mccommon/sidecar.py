"""The map sidecar JSON schema (mccommon/schema/sidecar.schema.json) and its validator.

postprocess validates before writing a sidecar, mcexport after reading one. jsonschema is an
optional extra (pip install .[postprocess]): it is imported lazily, and without it
validate_sidecar() finds nothing and jsonschema_available() is False, so mcexport still works.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

SIDECAR_VERSION = 1   # what postprocess writes as "sidecar_version"; absent means 1
SCHEMA_PATH = Path(__file__).parent / "schema" / "sidecar.schema.json"


@lru_cache(maxsize=1)
def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def jsonschema_available() -> bool:
    try:
        import jsonschema  # noqa: F401
    except ImportError:
        return False
    return True


def validate_sidecar(data: Any) -> list[str]:
    """Readable problems ("markers/3/color: ..."), empty when the sidecar is fine or when
    jsonschema is not installed (check jsonschema_available() to tell the two apart)."""
    if not jsonschema_available():
        return []
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(load_schema())
    problems = [_message(e, data) for e in sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.absolute_path)))]
    version = data.get("sidecar_version") if isinstance(data, dict) else None
    if isinstance(version, int) and version > SIDECAR_VERSION:
        problems.append(f"sidecar_version: {version} is newer than this program reads ({SIDECAR_VERSION})")
    return problems


def _message(err, data: Any) -> str:
    path = list(err.absolute_path)
    where = "/".join(str(p) for p in path) or "(top)"
    if len(path) >= 2 and path[0] == "markers" and isinstance(path[1], int):   # name the marker
        m = data["markers"][path[1]]
        if isinstance(m, dict):
            where += f" ({m.get('kind')} at {m.get('x')}, {m.get('y')})"
    return f"{where}: {err.message}"
