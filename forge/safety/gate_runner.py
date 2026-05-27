"""Safety gates — check that code passes type checking and linting."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path

from forge.lang.python.toolchain import PythonToolchain


class GateStatus(Enum):
    PASSED = auto()
    FAILED = auto()
    SKIPPED = auto()


@dataclass
class GateResult:
    gates: dict[str, GateStatus]
    messages: dict[str, str] = field(default_factory=dict)

    def all_passed(self) -> bool:
        return all(s == GateStatus.PASSED for s in self.gates.values())

    def failed_gates(self) -> list[str]:
        return [name for name, s in self.gates.items() if s == GateStatus.FAILED]


@dataclass(frozen=True)
class Diagnostic:
    """A single tool finding, normalized for line-shift-robust comparison."""

    tool: str       # "mypy" | "ruff"
    code: str       # e.g. "F841", "attr-defined"; "" if none
    message: str    # line/column stripped


@dataclass
class DiagnosticSet:
    """Multiset of diagnostics on a file at one point in time."""

    counts: Counter
    inconclusive: bool = False  # a tool failed to run (timeout / not installed)

    def introduced_over(self, baseline: "DiagnosticSet") -> list[Diagnostic]:
        """Diagnostics present here beyond what `baseline` already had."""
        return list((self.counts - baseline.counts).elements())


# mypy line: `path:line[:col]: error|warning: message  [code]`
_MYPY_RE = re.compile(
    r"^.+?:\d+:(?:\d+:)?\s*(?P<sev>error|warning):\s*"
    r"(?P<msg>.*?)(?:\s+\[(?P<code>[\w-]+)\])?$"
)


class GateRunner:
    """Run safety gates on a Python file."""

    def __init__(self):
        self._toolchain = PythonToolchain()

    def run(self, path: Path) -> GateResult:
        gates: dict[str, GateStatus] = {}
        messages: dict[str, str] = {}

        # Gate 1: Type checking (mypy)
        mypy_result = self._toolchain.run_mypy(path)
        if mypy_result.returncode == 0:
            gates["type_check"] = GateStatus.PASSED
        else:
            gates["type_check"] = GateStatus.FAILED
            messages["type_check"] = mypy_result.stdout

        # Gate 2: Linting (ruff)
        ruff_result = self._toolchain.run_ruff(path)
        if ruff_result.returncode == 0 and len(ruff_result.issues) == 0:
            gates["lint"] = GateStatus.PASSED
        else:
            gates["lint"] = GateStatus.FAILED
            messages["lint"] = ruff_result.stdout

        return GateResult(gates=gates, messages=messages)

    @staticmethod
    def _parse_mypy(stdout: str) -> list[Diagnostic]:
        out: list[Diagnostic] = []
        for line in stdout.splitlines():
            m = _MYPY_RE.match(line.strip())
            if m and m.group("sev") == "error":
                out.append(Diagnostic("mypy", m.group("code") or "", m.group("msg").strip()))
        return out

    @staticmethod
    def _parse_ruff(issues: list[dict]) -> list[Diagnostic]:
        return [
            Diagnostic("ruff", i.get("code") or "", i.get("message", ""))
            for i in issues
        ]

    def diagnostics(self, path: Path) -> DiagnosticSet:
        """Collect normalized diagnostics for before/after patch comparison.

        A tool is treated as *inconclusive* when it neither ran clean
        (returncode 0) nor produced any parseable diagnostics — e.g. a timeout
        or a missing tool. Callers must reject patches under inconclusive gates.
        """
        counts: Counter = Counter()
        inconclusive = False

        mypy = self._toolchain.run_mypy(path)
        mypy_diags = self._parse_mypy(mypy.stdout)
        if mypy.returncode != 0 and not mypy_diags:
            inconclusive = True
        counts.update(mypy_diags)

        ruff = self._toolchain.run_ruff(path)
        ruff_diags = self._parse_ruff(ruff.issues)
        # ruff: 0 = clean, 1 = violations found; anything else (or 1 with no
        # parseable issues) means ruff itself failed to produce a verdict.
        if ruff.returncode not in (0, 1) or (ruff.returncode == 1 and not ruff_diags):
            inconclusive = True
        counts.update(ruff_diags)

        return DiagnosticSet(counts=counts, inconclusive=inconclusive)
