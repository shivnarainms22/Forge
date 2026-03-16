"""Convert parsed Python functions to UIR with purity analysis."""

from __future__ import annotations

import re

from forge.lang.python.parser import ParsedFunction
from forge.lang.uir import (
    Purity,
    UIRBlock,
    UIRFunction,
    UIRParam,
    UIRType,
    TypeKind,
)

SIDE_EFFECT_INDICATORS = {
    "print", "input", "open", "write", "read", "readline", "readlines",
    "close", "exit", "quit", "exec", "eval", "compile",
    "subprocess", "os.system", "os.popen",
    "logging", "logger",
    "requests.get", "requests.post", "requests.put", "requests.delete",
    "urllib", "socket", "shutil", "sys.exit",
}

SIDE_EFFECT_KEYWORDS = {"global", "nonlocal"}

IO_MODULES = {
    "os", "sys", "io", "pathlib", "shutil", "subprocess",
    "socket", "http", "urllib", "requests",
    "logging", "json", "csv", "sqlite3",
    "tempfile", "signal",
}

TYPE_MAP: dict[str, TypeKind] = {
    "int": TypeKind.INT,
    "float": TypeKind.FLOAT,
    "bool": TypeKind.BOOL,
    "str": TypeKind.STRING,
    "None": TypeKind.VOID,
    "dict": TypeKind.MAP,
}


class PythonToUIR:
    """Convert parsed Python functions to UIR."""

    def convert(
        self, functions: list[ParsedFunction], imports: list[str] | None = None
    ) -> list[UIRFunction]:
        self._imports = set(imports or [])
        return [self._convert_function(fn) for fn in functions]

    def _convert_function(self, fn: ParsedFunction) -> UIRFunction:
        params = [
            UIRParam(name=name, type=self._parse_type(type_str))
            for name, type_str in fn.params
        ]
        return_type = self._parse_type(fn.return_type)
        purity = self._analyze_purity(fn)

        return UIRFunction(
            name=fn.name,
            params=params,
            return_type=return_type,
            body=UIRBlock(stmts=[]),
            purity=purity,
            source_file=fn.name,
            source_start=fn.start_line,
            source_end=fn.end_line,
            docstring=fn.docstring,
            decorators=fn.decorators,
        )

    def _parse_type(self, type_str: str | None) -> UIRType:
        if type_str is None:
            return UIRType(kind=TypeKind.UNKNOWN)

        type_str = type_str.strip()

        # Handle "X | None" union syntax
        if "|" in type_str:
            parts = [p.strip() for p in type_str.split("|")]
            non_none = [p for p in parts if p != "None"]
            has_none = "None" in parts
            if has_none and len(non_none) == 1:
                inner = self._parse_type(non_none[0])
                return UIRType(kind=TypeKind.OPTIONAL, params=[inner], nullable=True)

        # Handle Optional[X]
        if type_str.startswith("Optional[") and type_str.endswith("]"):
            inner = self._parse_type(type_str[9:-1])
            return UIRType(kind=TypeKind.OPTIONAL, params=[inner], nullable=True)

        # Handle generic types: list[int], dict[str, int], etc.
        match = re.match(r"(\w+)\[(.+)\]$", type_str)
        if match:
            outer = match.group(1).lower()
            inner_str = match.group(2)
            if outer == "list":
                inner = self._parse_type(inner_str)
                return UIRType(kind=TypeKind.LIST, params=[inner])
            elif outer == "dict":
                parts = self._split_type_params(inner_str)
                inner_types = [self._parse_type(p.strip()) for p in parts]
                return UIRType(kind=TypeKind.MAP, params=inner_types)
            elif outer == "set":
                inner = self._parse_type(inner_str)
                return UIRType(kind=TypeKind.LIST, params=[inner])
            elif outer == "tuple":
                parts = self._split_type_params(inner_str)
                inner_types = [self._parse_type(p.strip()) for p in parts]
                return UIRType(kind=TypeKind.LIST, params=inner_types)

        # Simple types
        if type_str in TYPE_MAP:
            return UIRType(kind=TYPE_MAP[type_str])

        return UIRType(kind=TypeKind.UNKNOWN)

    def _split_type_params(self, s: str) -> list[str]:
        """Split 'str, int' respecting nested brackets."""
        parts = []
        depth = 0
        current = ""
        for ch in s:
            if ch in "([":
                depth += 1
                current += ch
            elif ch in ")]":
                depth -= 1
                current += ch
            elif ch == "," and depth == 0:
                parts.append(current)
                current = ""
            else:
                current += ch
        if current:
            parts.append(current)
        return parts

    def _analyze_purity(self, fn: ParsedFunction) -> Purity:
        body = fn.body_text

        for keyword in SIDE_EFFECT_KEYWORDS:
            if re.search(rf"\b{keyword}\b", body):
                return Purity.SIDE_EFFECTING

        for indicator in SIDE_EFFECT_INDICATORS:
            if indicator in body:
                return Purity.SIDE_EFFECTING

        for module in IO_MODULES:
            if module in self._imports and module in body:
                return Purity.SIDE_EFFECTING

        if re.search(r"\bopen\s*\(", body):
            return Purity.SIDE_EFFECTING
        if re.search(r"\bwith\b.*\bopen\b", body):
            return Purity.SIDE_EFFECTING

        return Purity.PURE
