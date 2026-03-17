"""Formal property definitions inferred from code intent."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class PropertyKind(Enum):
    SORTED_OUTPUT = auto()
    PERMUTATION = auto()
    BOUNDED_OUTPUT = auto()
    SEARCH_RESULT = auto()
    DETERMINISTIC = auto()
    NO_CRASH = auto()
    LENGTH_PRESERVED = auto()
    IDEMPOTENT = auto()
    COMMUTATIVE = auto()
    INVERSE_PAIR = auto()
    KEYS_PRESERVED = auto()
    NO_DUPLICATES = auto()


@dataclass
class FormalProperty:
    kind: PropertyKind
    description: str
    function_name: str
    params: dict[str, str] = field(default_factory=dict)
