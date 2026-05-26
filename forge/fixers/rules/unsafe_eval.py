"""Flag unsafe eval/exec — builtin eval()/exec() on non-literal input."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R008-unsafe-eval"
DESCRIPTION = "Unsafe eval/exec — arbitrary code execution risk"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
            continue
        if node.func.id not in ("eval", "exec"):
            continue
        if (
            node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            continue  # eval("literal") is safe
        ln = node.lineno
        line = lines[ln - 1] if ln - 1 < len(lines) else ""
        patches.append(Patch(
            file=file_path, line_start=ln, line_end=ln,
            old_code=line, new_code=line,
            rule_id=RULE_ID, description=f"{DESCRIPTION}: {node.func.id}()",
            kind=PatchKind.SECURITY, confidence=0.9, auto_fixable=False,
        ))
    return patches
