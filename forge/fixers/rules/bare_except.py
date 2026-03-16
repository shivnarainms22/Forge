"""Fix bare except clauses: except: -> except Exception:"""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R002-bare-except"
DESCRIPTION = "Bare except clause — specify Exception type"

# Matches "except:" that is NOT "except SomeName:" or "except (A, B):"
BARE_EXCEPT_RE = re.compile(r"^(\s*)except\s*:\s*$")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find bare except clauses and propose fixes."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        match = BARE_EXCEPT_RE.match(line)
        if match:
            indent = match.group(1)
            old_code = line
            new_code = f"{indent}except Exception:\n"
            patches.append(Patch(
                file=file_path,
                line_start=i + 1,
                line_end=i + 1,
                old_code=old_code.rstrip("\n"),
                new_code=new_code.rstrip("\n"),
                rule_id=RULE_ID,
                description=DESCRIPTION,
                kind=PatchKind.CORRECTNESS,
                confidence=0.95,
            ))

    return patches
