"""Seeding: one random stream per placement tool.

Each tool draws from random.Random(f"{seed}:{tool}"), so adding, removing or changing one tool
never moves what another placed. Decoration goes finer (one stream per zone, see decoration.py).
"""
from __future__ import annotations

import random


def tool_rng(seed: int, tool: str) -> random.Random:
    return random.Random(f"{seed}:{tool}")
