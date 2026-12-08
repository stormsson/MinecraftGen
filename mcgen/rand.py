"""DCSS random helpers (crawl-ref/source/random.cc) on top of random.Random."""
from __future__ import annotations

import random


def random2(rng: random.Random, n: int) -> int:
    """0 .. n-1; 0 if n <= 1."""
    return rng.randrange(n) if n > 1 else 0


def random_range(rng: random.Random, low: int, high: int) -> int:
    """low .. high inclusive."""
    return rng.randint(low, high) if high > low else low


def one_chance_in(rng: random.Random, n: int) -> bool:
    return random2(rng, n) == 0


def x_chance_in_y(rng: random.Random, x: int, y: int) -> bool:
    if x <= 0:
        return False
    if x >= y:
        return True
    return random2(rng, y) < x


def coinflip(rng: random.Random) -> bool:
    return rng.random() < 0.5


def random2avg(rng: random.Random, maximum: int, rolls: int) -> int:
    total = random2(rng, maximum)
    for _ in range(rolls - 1):
        total += random2(rng, maximum + 1)
    return total // rolls


def choose_weighted(rng: random.Random, pairs: list[tuple[int, object]]):
    """pairs: [(weight, value), ...]"""
    total = sum(w for w, _ in pairs)
    roll = random2(rng, total)
    for w, v in pairs:
        if roll < w:
            return v
        roll -= w
    return pairs[-1][1]
