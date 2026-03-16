"""Universal Intermediate Representation for cross-language verification."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class TypeKind(Enum):
    INT = auto()
    FLOAT = auto()
    BOOL = auto()
    STRING = auto()
    LIST = auto()
    MAP = auto()
    OPTIONAL = auto()
    RESULT = auto()
    STRUCT = auto()
    ENUM = auto()
    FUNCTION = auto()
    VOID = auto()
    UNKNOWN = auto()


class Purity(Enum):
    PURE = auto()
    READ_ONLY = auto()
    SIDE_EFFECTING = auto()


@dataclass
class UIRType:
    kind: TypeKind
    params: list[UIRType] = field(default_factory=list)
    nullable: bool = False


@dataclass
class UIRParam:
    name: str
    type: UIRType


@dataclass
class UIRExpr:
    kind: str  # "binary_op", "name", "call", "literal", "subscript"
    value: str | None = None
    op: str | None = None
    operands: list[str | UIRExpr] = field(default_factory=list)


@dataclass
class UIRStmt:
    kind: str  # "return", "assign", "if", "for", "while", "call", "raise"
    expr: UIRExpr | None = None
    target: str | None = None
    body: UIRBlock | None = None
    else_body: UIRBlock | None = None


@dataclass
class UIRBlock:
    stmts: list[UIRStmt] = field(default_factory=list)


@dataclass
class UIRFunction:
    name: str
    params: list[UIRParam]
    return_type: UIRType
    body: UIRBlock
    purity: Purity
    source_file: str
    source_start: int
    source_end: int
    docstring: str | None = None
    decorators: list[str] = field(default_factory=list)
