"""Fix unused variables — detect assignments where the variable is never read."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R005-unused-var"
DESCRIPTION = "Unused variable"

# Match simple assignments: name = expr (not augmented like +=)
ASSIGN_RE = re.compile(r"^(\s+)(\w+)\s*=(?!=)\s*(.+)$")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find variables that are assigned but never used."""
    patches = []
    lines = source.splitlines(keepends=True)

    func_ranges = _find_function_ranges(lines)

    for start, end in func_ranges:
        func_lines = lines[start:end]
        _check_function(func_lines, start, file_path, patches)

    return patches


def _find_function_ranges(lines: list[str]) -> list[tuple[int, int]]:
    """Find (start, end) line indices for each function."""
    ranges = []
    func_start = None

    for i, line in enumerate(lines):
        if line.lstrip().startswith("def "):
            if func_start is not None:
                ranges.append((func_start, i))
            func_start = i
        elif func_start is not None and line.strip() and not line[0].isspace():
            ranges.append((func_start, i))
            func_start = None

    if func_start is not None:
        ranges.append((func_start, len(lines)))

    return ranges


def _check_function(func_lines: list[str], offset: int, file_path: str, patches: list[Patch]):
    """Check a function for unused variables."""
    assignments: list[tuple[int, str, str]] = []

    for j, line in enumerate(func_lines):
        m = ASSIGN_RE.match(line.rstrip("\n"))
        if m:
            name = m.group(2)
            if name.startswith("_") or name in ("self", "cls"):
                continue
            assignments.append((j, name, line))

    for j, name, line in assignments:
        other_lines = func_lines[:j] + func_lines[j + 1:]
        other_text = "".join(other_lines)

        if re.search(rf"\b{re.escape(name)}\b", other_text):
            continue

        line_num = offset + j + 1
        patches.append(Patch(
            file=file_path,
            line_start=line_num,
            line_end=line_num,
            old_code=line.rstrip("\n"),
            new_code=line.rstrip("\n"),
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}: {name}",
            kind=PatchKind.STYLE,
            confidence=0.6,
        ))
