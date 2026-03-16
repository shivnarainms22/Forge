"""Rule engine — run all fix rules against source code."""

from __future__ import annotations

from pathlib import Path

from forge.fixers.rules import bare_except, mutable_default
from forge.patcher.patch import Patch

# All available rules
RULES = [
    mutable_default,
    bare_except,
]


class RuleEngine:
    """Run deterministic fix rules against source code."""

    def scan(self, path: Path) -> list[Patch]:
        """Scan a file and return proposed patches."""
        source = path.read_text()
        file_str = str(path)

        all_patches: list[Patch] = []
        for rule in RULES:
            patches = rule.detect(source, file_str)
            all_patches.extend(patches)

        # Sort by line number
        all_patches.sort(key=lambda p: p.line_start)
        return all_patches

    def scan_source(self, source: str, file_path: str) -> list[Patch]:
        """Scan source string directly."""
        all_patches: list[Patch] = []
        for rule in RULES:
            patches = rule.detect(source, file_path)
            all_patches.extend(patches)
        all_patches.sort(key=lambda p: p.line_start)
        return all_patches
