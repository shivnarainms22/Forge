"""Fix unguarded division — detect x / y where y might be zero."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R004-division-guard"
DESCRIPTION = "Unguarded division — divisor may be zero"

# Match division operations: x / y, x // y, x % y
DIVISION_RE = re.compile(r"(\w[\w.]*)\s*(//?|%)\s*(\w+)")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find unguarded divisions and propose zero-check guards."""
    patches = []
    lines = source.splitlines(keepends=True)

    in_function = False
    func_start = 0
    func_lines: list[str] = []

    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith("def "):
            if in_function and func_lines:
                _check_function(func_lines, func_start, file_path, patches)
            in_function = True
            func_start = i
            func_lines = [line]
        elif in_function:
            if stripped and not line[0].isspace() and not stripped.startswith("def "):
                _check_function(func_lines, func_start, file_path, patches)
                in_function = False
                func_lines = []
            else:
                func_lines.append(line)

    if in_function and func_lines:
        _check_function(func_lines, func_start, file_path, patches)

    return patches


def _check_function(func_lines: list[str], func_start: int, file_path: str, patches: list[Patch]):
    """Check a function's lines for unguarded divisions."""
    func_text = "".join(func_lines)

    for j, line in enumerate(func_lines):
        for m in DIVISION_RE.finditer(line):
            divisor = m.group(3)

            # Skip literal numbers
            if divisor.isdigit() or divisor.replace(".", "", 1).isdigit():
                continue

            # Check if divisor is guarded anywhere in the function
            if _is_guarded(divisor, func_text):
                continue

            line_num = func_start + j + 1
            patches.append(Patch(
                file=file_path,
                line_start=line_num,
                line_end=line_num,
                old_code=line.rstrip("\n"),
                new_code=line.rstrip("\n"),
                rule_id=RULE_ID,
                description=f"{DESCRIPTION}: {divisor}",
                kind=PatchKind.CORRECTNESS,
                confidence=0.7,
            ))


def _is_guarded(divisor: str, func_text: str) -> bool:
    """Check if divisor has a zero-guard in the function."""
    guards = [
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*==\s*0",
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*!=\s*0",
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*>\s*0",
        rf"\bif\b.*\bnot\b.*\b{re.escape(divisor)}\b",
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*:",
    ]
    return any(re.search(g, func_text) for g in guards)
