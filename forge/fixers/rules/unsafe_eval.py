"""Fix unsafe eval/exec — detect eval() or exec() on non-literal input."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R008-unsafe-eval"
DESCRIPTION = "Unsafe eval/exec — arbitrary code execution risk"

# Match eval(...) or exec(...) calls
EVAL_EXEC_RE = re.compile(r"\b(eval|exec)\s*\((.+?)\)")

# Match string literals (safe): "...", '...', but NOT f"..." or f'...'
SAFE_LITERAL_RE = re.compile(r"""^["'][^"']*["']$""")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find eval/exec calls on non-literal arguments."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        for m in EVAL_EXEC_RE.finditer(line):
            func_name = m.group(1)
            arg = m.group(2).strip()

            # Safe: eval("literal string")
            if SAFE_LITERAL_RE.match(arg):
                continue

            # Unsafe: f-strings, variables, expressions
            patches.append(Patch(
                file=file_path,
                line_start=i + 1,
                line_end=i + 1,
                old_code=line.rstrip("\n"),
                new_code=line.rstrip("\n"),
                rule_id=RULE_ID,
                description=f"{DESCRIPTION}: {func_name}()",
                kind=PatchKind.SECURITY,
                confidence=0.9,
            ))

    return patches
