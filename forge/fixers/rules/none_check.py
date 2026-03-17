"""Fix missing None checks on Optional parameters."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R003-none-check"
DESCRIPTION = "Missing None check on Optional parameter"

# Match "param: X | None" or "param: Optional[X]" in function signatures
OPTIONAL_UNION_RE = re.compile(r"(\w+)\s*:\s*[^,=]+\|\s*None")
OPTIONAL_TYPING_RE = re.compile(r"(\w+)\s*:\s*Optional\[")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find Optional params used without None guards."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped.startswith("def "):
            continue

        # Find optional params in this function signature
        optional_params = set()
        for m in OPTIONAL_UNION_RE.finditer(line):
            optional_params.add(m.group(1))
        for m in OPTIONAL_TYPING_RE.finditer(line):
            optional_params.add(m.group(1))

        if not optional_params:
            continue

        # Find function body extent
        body_indent = ""
        body_start = i + 1
        body_end = len(lines)
        for j in range(i + 1, len(lines)):
            line_j = lines[j]
            if not line_j.strip():
                continue
            indent = len(line_j) - len(line_j.lstrip())
            if not body_indent:
                body_indent = line_j[:indent]
                body_start = j
            elif indent == 0 and line_j.strip():
                body_end = j
                break

        body_text = "".join(lines[body_start:body_end])

        # Check each optional param
        for param in optional_params:
            # Skip if already guarded
            if re.search(rf"\bif\b.*\b{param}\b\s+is\s+None\b", body_text):
                continue
            if re.search(rf"\bif\b.*\b{param}\b\s+is\s+not\s+None\b", body_text):
                continue

            # Find where to insert guard (after def line + docstring)
            insert_at = body_start
            for j in range(i + 1, min(i + 10, len(lines))):
                line_j = lines[j].strip()
                if line_j.startswith('"""') or line_j.startswith("'''"):
                    if line_j.count('"""') >= 2 or line_j.count("'''") >= 2:
                        insert_at = j + 1
                        break
                    quote = line_j[:3]
                    for k in range(j + 1, min(j + 20, len(lines))):
                        if quote in lines[k]:
                            insert_at = k + 1
                            break
                    break
                elif line_j:
                    insert_at = j
                    break

            if not body_indent:
                body_indent = "    "

            guard = f'{body_indent}if {param} is None:\n{body_indent}    raise ValueError("{param} must not be None")\n'

            # Build patch: insert guard at insert_at
            old_code = lines[insert_at] if insert_at < len(lines) else ""
            new_code = guard + old_code

            patches.append(Patch(
                file=file_path,
                line_start=insert_at + 1,
                line_end=insert_at + 1,
                old_code=old_code.rstrip("\n"),
                new_code=new_code.rstrip("\n"),
                rule_id=RULE_ID,
                description=f"{DESCRIPTION}: {param}",
                kind=PatchKind.CORRECTNESS,
                confidence=0.8,
            ))

    return patches
