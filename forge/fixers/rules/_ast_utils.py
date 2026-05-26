"""Shared ast-based helpers for fix rules."""

from __future__ import annotations

import ast
from collections.abc import Iterator

_NESTED_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def parse(source: str) -> ast.Module | None:
    """Parse source to a Module, or None on SyntaxError."""
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def iter_functions(tree: ast.AST) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Yield every function/method/nested function in the tree."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def walk_local(func: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[ast.AST]:
    """Yield nodes inside func's body without descending into nested scopes."""

    def _walk(node: ast.AST) -> Iterator[ast.AST]:
        for child in ast.iter_child_nodes(node):
            yield child
            if not isinstance(child, _NESTED_SCOPES):
                yield from _walk(child)

    for stmt in func.body:
        yield stmt
        if not isinstance(stmt, _NESTED_SCOPES):
            yield from _walk(stmt)


def is_docstring(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def is_optional_annotation(annotation: ast.expr | None) -> bool:
    """True for `X | None` or `Optional[...]` annotations."""
    if annotation is None:
        return False
    # X | None  (and nested unions)
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        return (
            _is_none(annotation.left)
            or _is_none(annotation.right)
            or is_optional_annotation(annotation.left)
            or is_optional_annotation(annotation.right)
        )
    # Optional[...]
    if isinstance(annotation, ast.Subscript):
        base = annotation.value
        name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", None)
        return name == "Optional"
    return False


def _is_none(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def returns_none_annotation(func: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return _is_none(func.returns) if func.returns is not None else False


def block_terminates(body: list[ast.stmt]) -> bool:
    """True if every path through `body` ends in return/raise (or infinite loop)."""
    if not body:
        return False
    return _stmt_terminates(body[-1])


def _stmt_terminates(stmt: ast.stmt) -> bool:
    if isinstance(stmt, (ast.Return, ast.Raise)):
        return True
    if isinstance(stmt, ast.If):
        if not stmt.orelse:
            return False
        return block_terminates(stmt.body) and block_terminates(stmt.orelse)
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        return block_terminates(stmt.body)
    if isinstance(stmt, ast.Try):
        if stmt.finalbody and block_terminates(stmt.finalbody):
            return True
        main = stmt.orelse if stmt.orelse else stmt.body
        handlers_ok = all(block_terminates(h.body) for h in stmt.handlers)
        return block_terminates(main) and handlers_ok
    if isinstance(stmt, ast.While):
        # `while True:` with no break runs forever / only exits via return-inside
        if isinstance(stmt.test, ast.Constant) and stmt.test.value is True:
            return not _has_break(stmt)
    return False


def _has_break(loop: ast.stmt) -> bool:
    for node in ast.walk(loop):
        if isinstance(node, ast.Break):
            return True
    return False
