"""Fix missing None checks on Optional parameters."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R003-none-check"
DESCRIPTION = "Missing None check on Optional parameter"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []

    for func in au.iter_functions(tree):
        candidates = _optional_params_needing_guard(func)
        if not candidates:
            continue

        anchor, append_after = _guard_anchor(func)
        if anchor is None or anchor.lineno - 1 >= len(lines):
            continue
        indent = " " * anchor.col_offset
        guards = "".join(
            f"{indent}if {p} is None:\n"
            f'{indent}    raise ValueError("{p} must not be None")\n'
            for p in candidates
        )
        anchor_line = lines[anchor.lineno - 1]
        new_code = (
            (anchor_line + "\n" + guards.rstrip("\n"))
            if append_after
            else (guards + anchor_line)
        )

        patches.append(Patch(
            file=file_path, line_start=anchor.lineno, line_end=anchor.lineno,
            old_code=anchor_line, new_code=new_code,
            rule_id=RULE_ID, description=f"{DESCRIPTION}: {', '.join(candidates)}",
            kind=PatchKind.CORRECTNESS, confidence=0.8,
        ))
    return patches


def _optional_params_needing_guard(func) -> list[str]:
    guarded = _guarded_names(func)
    out: list[str] = []
    for arg, default in _args_with_defaults(func):
        if not au.is_optional_annotation(arg.annotation):
            continue
        if default is not None and au._is_none(default):  # `= None` is intentional
            continue
        if arg.arg in guarded:
            continue
        out.append(arg.arg)
    return out


def _args_with_defaults(func):
    """Yield (arg, default_or_None) for positional + kw-only args."""
    pos = func.args.posonlyargs + func.args.args
    defaults = func.args.defaults
    pad = len(pos) - len(defaults)
    for i, a in enumerate(pos):
        yield a, (defaults[i - pad] if i >= pad else None)
    for a, d in zip(func.args.kwonlyargs, func.args.kw_defaults):
        yield a, d


def _guarded_names(func) -> set[str]:
    names: set[str] = set()
    for node in au.walk_local(func):
        if isinstance(node, ast.If):
            for n in ast.walk(node.test):
                if isinstance(n, ast.Name):
                    names.add(n.id)
    return names


def _guard_anchor(func):
    """Return (anchor_stmt, append_after). Insert the guard before the anchor
    unless the only statement is a docstring, in which case append after it."""
    body = func.body
    if not body:
        return None, False
    if au.is_docstring(body[0]):
        return (body[1], False) if len(body) > 1 else (body[0], True)
    return body[0], False
