"""Mix of pure and impure functions."""

import json
from pathlib import Path


def double(x: int) -> int:
    return x * 2


def load_config(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


def max_of_three(a: int, b: int, c: int) -> int:
    """Return the maximum of three integers."""
    if a >= b and a >= c:
        return a
    if b >= c:
        return b
    return c
