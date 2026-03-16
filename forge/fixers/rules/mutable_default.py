"""Fix mutable default arguments: def f(x=[]) -> def f(x=None); if x is None: x = []"""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind


RULE_ID = "FORGE-R001-mutable-default"
DESCRIPTION = "Mutable default argument — replace with None sentinel"

# Matches: name=[] or name={} or name=list() or name=dict() or name=set()
MUTABLE_DEFAULT_RE = re.compile(
    r"(\w+)\s*(?::\s*[^=,]+?)?\s*=\s*(\[\]|\{\}|list\(\)|dict\(\)|set\(\))"
)


def detect(source: str, file_path: str) -> list[Patch]:
    """Find mutable default arguments and propose fixes."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped.startswith("def "):
            continue

        # Find mutable defaults in this function definition
        # Could span multiple lines, but handle simple single-line case
        matches = list(MUTABLE_DEFAULT_RE.finditer(line))
        if not matches:
            continue

        new_line = line
        param_fixes = []

        for m in matches:
            param_name = m.group(1)
            mutable_val = m.group(2)

            # Map mutable value to its None replacement
            if mutable_val in ("[]", "list()"):
                none_init = "[]"
            elif mutable_val in ("{}", "dict()"):
                none_init = "{}"
            elif mutable_val == "set()":
                none_init = "set()"
            else:
                none_init = mutable_val

            # Replace the default in the signature
            new_line = new_line.replace(f"{param_name}={mutable_val}", f"{param_name}=None", 1)
            new_line = new_line.replace(f"{param_name} = {mutable_val}", f"{param_name}=None", 1)
            param_fixes.append((param_name, none_init))

        if not param_fixes:
            continue

        # Find the function body indentation
        body_indent = ""
        for j in range(i + 1, min(i + 5, len(lines))):
            body_line = lines[j]
            if body_line.strip() and not body_line.strip().startswith('"""') and not body_line.strip().startswith("'''"):
                body_indent = body_line[: len(body_line) - len(body_line.lstrip())]
                break
            elif body_line.strip().startswith('"""') or body_line.strip().startswith("'''"):
                # Skip docstring — find the end
                body_indent = body_line[: len(body_line) - len(body_line.lstrip())]
                continue

        if not body_indent:
            body_indent = "    "

        # Build the guard lines
        guard_lines = []
        for param_name, none_init in param_fixes:
            guard_lines.append(f"{body_indent}if {param_name} is None:\n")
            guard_lines.append(f"{body_indent}    {param_name} = {none_init}\n")

        # Find where to insert guards (after def line and docstring)
        insert_after = i
        for j in range(i + 1, min(i + 10, len(lines))):
            body_line = lines[j].strip()
            if body_line.startswith('"""') or body_line.startswith("'''"):
                # Single-line docstring
                if body_line.count('"""') >= 2 or body_line.count("'''") >= 2:
                    insert_after = j
                    break
                # Multi-line docstring — find end
                quote = body_line[:3]
                for k in range(j + 1, min(j + 20, len(lines))):
                    if quote in lines[k]:
                        insert_after = k
                        break
                break
            elif body_line:
                insert_after = j - 1
                break

        # Build old and new code
        old_start = i
        old_end = insert_after + 1
        old_code = "".join(lines[old_start:old_end])
        new_code = new_line + "".join(lines[i + 1:old_end]) + "".join(guard_lines)

        patches.append(Patch(
            file=file_path,
            line_start=old_start + 1,
            line_end=old_end,
            old_code=old_code,
            new_code=new_code,
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}: {', '.join(p[0] for p, _ in zip(param_fixes, param_fixes))}",
            kind=PatchKind.CORRECTNESS,
            confidence=0.95,
        ))

    return patches
