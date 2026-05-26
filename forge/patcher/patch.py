"""Patch dataclass — represents a proposed code change."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class PatchKind(Enum):
    CORRECTNESS = auto()
    SECURITY = auto()
    PERFORMANCE = auto()
    STYLE = auto()
    IDIOM = auto()


class FixStrategy(Enum):
    RULE_BASED = auto()
    LLM_ASSISTED = auto()
    HUMAN = auto()


@dataclass
class Patch:
    file: str
    line_start: int
    line_end: int
    old_code: str
    new_code: str
    rule_id: str
    description: str
    kind: PatchKind = PatchKind.STYLE
    strategy: FixStrategy = FixStrategy.RULE_BASED
    confidence: float = 0.9
    auto_fixable: bool = True

    def unified_diff(self) -> str:
        """Return a unified-diff-style representation."""
        old_lines = self.old_code.splitlines(keepends=True)
        new_lines = self.new_code.splitlines(keepends=True)
        lines = []
        lines.append(f"--- {self.file}")
        lines.append(f"+++ {self.file}")
        lines.append(f"@@ -{self.line_start},{len(old_lines)} +{self.line_start},{len(new_lines)} @@")
        for line in old_lines:
            lines.append(f"-{line.rstrip()}")
        for line in new_lines:
            lines.append(f"+{line.rstrip()}")
        return "\n".join(lines)
