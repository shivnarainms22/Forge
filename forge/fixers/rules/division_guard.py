"""Flag unguarded division — x / y where divisor may be zero."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R004-division-guard"
DESCRIPTION = "Unguarded division — divisor may be zero"

_DIV_OPS = (ast.Div, ast.FloorDiv, ast.Mod)


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for func in au.iter_functions(tree):
        guarded = _guarded_names(func)
        for node in au.walk_local(func):
            if not (isinstance(node, ast.BinOp) and isinstance(node.op, _DIV_OPS)):
                continue
            # `"fmt" % x` is string formatting, not division
            if (
                isinstance(node.op, ast.Mod)
                and isinstance(node.left, ast.Constant)
                and isinstance(node.left.value, (str, bytes))
            ):
                continue
            divisor = node.right
            if not isinstance(divisor, ast.Name):
                continue  # only flag named divisors (skip literals/expressions)
            if divisor.id in guarded:
                continue
            ln = node.lineno
            line = lines[ln - 1] if ln - 1 < len(lines) else ""
            patches.append(Patch(
                file=file_path, line_start=ln, line_end=ln,
                old_code=line, new_code=line,
                rule_id=RULE_ID, description=f"{DESCRIPTION}: {divisor.id}",
                kind=PatchKind.CORRECTNESS, confidence=0.7, auto_fixable=False,
            ))
    return patches


def _guarded_names(func) -> set[str]:
    names: set[str] = set()
    for node in au.walk_local(func):
        if isinstance(node, ast.If):
            for n in ast.walk(node.test):
                if isinstance(n, ast.Name):
                    names.add(n.id)
    return names
