"""Flag unused variables — simple assignment never read in its function."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R005-unused-var"
DESCRIPTION = "Unused variable"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for func in au.iter_functions(tree):
        # Names loaded anywhere in the function (including nested closures) are
        # "used" — walking the full subtree keeps us conservative.
        loaded = {
            n.id for n in ast.walk(func)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
        }
        declared: set[str] = set()
        for node in au.walk_local(func):
            if isinstance(node, (ast.Global, ast.Nonlocal)):
                declared.update(node.names)

        for node in au.walk_local(func):
            if not (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                continue
            name = node.targets[0].id
            if name.startswith("_") or name in ("self", "cls") or name in declared:
                continue
            if name in loaded:
                continue
            ln = node.lineno
            line = lines[ln - 1] if ln - 1 < len(lines) else ""
            patches.append(Patch(
                file=file_path, line_start=ln, line_end=ln,
                old_code=line, new_code=line,
                rule_id=RULE_ID, description=f"{DESCRIPTION}: {name}",
                kind=PatchKind.STYLE, confidence=0.6, auto_fixable=False,
            ))
    return patches
