"""Fix missing return in branch — detect if/elif with return but no else return."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R007-missing-return"
DESCRIPTION = "Missing return in branch — function may return None implicitly"


def detect(source: str, file_path: str) -> list[Patch]:
    """Find functions where some branches return but others don't."""
    patches = []
    lines = source.splitlines(keepends=True)
    func_ranges = _find_function_ranges(lines)

    for start, end in func_ranges:
        func_lines = lines[start:end]
        _check_function(func_lines, start, file_path, patches)

    return patches


def _find_function_ranges(lines: list[str]) -> list[tuple[int, int]]:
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
    """Check if a function has branches where some return and some don't."""
    if not func_lines:
        return

    def_line = func_lines[0]

    # Skip functions with -> None return type
    if re.search(r"->\s*None\s*:", def_line):
        return

    # Check if function has any return statements at all
    body_text = "".join(func_lines[1:])
    if not re.search(r"\breturn\b", body_text):
        return

    # Find body indent level
    body_indent = None
    for line in func_lines[1:]:
        if line.strip():
            body_indent = len(line) - len(line.lstrip())
            break
    if body_indent is None:
        return

    # Check: does the function have branches with returns but can still
    # fall through to implicit None?
    # Strategy: check if every top-level path ends with a return.
    # Simple version: check if the last top-level statement is a return,
    # or if it's an else/elif block containing a return.
    has_branch_return = False
    ends_with_return = False
    in_else_block = False
    else_has_return = False

    for line in func_lines[1:]:
        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip())

        if stripped.startswith("return ") or stripped == "return":
            has_branch_return = True
            if indent == body_indent:
                ends_with_return = True
            elif in_else_block:
                else_has_return = True

        if indent == body_indent:
            if stripped.startswith("else:") or stripped.startswith("except") or stripped.startswith("finally:"):
                in_else_block = True
                else_has_return = False
            elif stripped.startswith("return ") or stripped == "return":
                pass  # handled above
            else:
                in_else_block = False
                ends_with_return = False

    # If it ends with an else block that has a return, that's complete
    if in_else_block and else_has_return:
        ends_with_return = True

    # If there are return statements but the function can fall through
    if has_branch_return and not ends_with_return:
        last_line_idx = offset + len(func_lines) - 1
        patches.append(Patch(
            file=file_path,
            line_start=last_line_idx + 1,
            line_end=last_line_idx + 1,
            old_code=func_lines[-1].rstrip("\n") if func_lines else "",
            new_code=func_lines[-1].rstrip("\n") if func_lines else "",
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}",
            kind=PatchKind.CORRECTNESS,
            confidence=0.7,
        ))
