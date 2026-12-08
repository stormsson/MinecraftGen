"""Post-processing: adventure content on a finished map.

Reads an adventure description (YAML, checked by a JSON Schema) and places its content on
the map as sidecar JSON markers (first room, monsters). See docs/post-processing/index.md.

Needs the optional extra: pip install -e .[postprocess]  (PyYAML, jsonschema).
"""
from .description import DescriptionError, KID_MOBS, load_description, validate_description

__all__ = ["DescriptionError", "KID_MOBS", "load_description", "validate_description"]
