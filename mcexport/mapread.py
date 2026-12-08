"""Moved to mccommon.mapread (shared with postprocess); kept so old imports work."""
from mccommon.mapread import MapData, map_info, parse_heights, parse_rows, read_map

__all__ = ["MapData", "map_info", "parse_heights", "parse_rows", "read_map"]
