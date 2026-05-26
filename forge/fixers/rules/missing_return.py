"""Flag missing return — a value-returning function that can fall through to None."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R007-missing-return"
DESCRIPTION = "Missing return in branch — function may return None implicitly"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for func in au.iter_functions(tree):
        if au.returns_none_annotation(func):
            continue
        if not _has_value_return(func):
            continue
        if au.block_terminates(func.body):
            continue
        ln = func.end_lineno or func.lineno
        line = lines[ln - 1] if ln - 1 < len(lines) else ""
        patches.append(Patch(
            file=file_path, line_start=ln, line_end=ln,
            old_code=line, new_code=line,
            rule_id=RULE_ID, description=DESCRIPTION,
            kind=PatchKind.CORRECTNESS, confidence=0.7, auto_fixable=False,
        ))
    return patches


def _has_value_return(func) -> bool:
    for node in au.walk_local(func):
        if isinstance(node, ast.Return) and node.value is not None:
            return True
    return False
