"""Fix hardcoded secrets — detect API keys, passwords, tokens in source code."""

from __future__ import annotations

import ast
import re

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R006-hardcoded-secret"
DESCRIPTION = "Hardcoded secret — use environment variable instead"

# Variable names that suggest secrets
SECRET_VAR_NAMES = re.compile(
    r"(password|passwd|secret|api_key|apikey|api_secret|token|auth_token|"
    r"access_token|private_key|secret_key)",
    re.IGNORECASE,
)

# String values that look like secrets
SECRET_PATTERNS = [
    re.compile(r"^sk-[a-zA-Z0-9\-]{20,}$"),
    re.compile(r"^pk-[a-zA-Z0-9\-]{20,}$"),
    re.compile(r"^ghp_[a-zA-Z0-9]{30,}$"),
    re.compile(r"^gho_[a-zA-Z0-9]{30,}$"),
    re.compile(r"^Bearer\s+[a-zA-Z0-9\-_.]{20,}$"),
    re.compile(r"^[a-fA-F0-9]{32,}$"),
]


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    secret_lines: set[int] = set()

    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            continue
        val = node.value
        if not (isinstance(val, ast.Constant) and isinstance(val.value, str)):
            continue
        target = node.targets[0].id
        if not (
            SECRET_VAR_NAMES.search(target)
            or any(p.match(val.value) for p in SECRET_PATTERNS)
        ):
            continue

        ln = node.lineno
        if ln - 1 >= len(lines):
            continue
        indent = " " * node.col_offset
        env = target.upper()
        old = lines[ln - 1]
        new = f'{indent}{target} = os.environ["{env}"]  # FORGE: was hardcoded secret'
        secret_lines.add(ln)
        patches.append(Patch(
            file=file_path, line_start=ln, line_end=ln, old_code=old, new_code=new,
            rule_id=RULE_ID, description=f"{DESCRIPTION}: {target}",
            kind=PatchKind.SECURITY, confidence=0.85, auto_fixable=True,
        ))

    if patches and not _imports_os(tree):
        anchor = _import_anchor(tree)
        if anchor is not None and anchor.lineno - 1 < len(lines):
            aline = lines[anchor.lineno - 1]
            if anchor.lineno in secret_lines:
                # fold import into that secret patch to avoid same-line collision
                for p in patches:
                    if p.line_start == anchor.lineno:
                        p.new_code = "import os\n" + p.new_code
                        break
            else:
                patches.append(Patch(
                    file=file_path, line_start=anchor.lineno, line_end=anchor.lineno,
                    old_code=aline, new_code="import os\n" + aline,
                    rule_id=RULE_ID, description="Add missing `import os`",
                    kind=PatchKind.SECURITY, confidence=0.85, auto_fixable=True,
                ))
    return patches


def _imports_os(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name == "os" for a in node.names):
            return True
    return False


def _import_anchor(tree: ast.Module):
    """First module statement that `import os` may legally precede."""
    for stmt in tree.body:
        if au.is_docstring(stmt):
            continue
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            continue
        return stmt
    return None
