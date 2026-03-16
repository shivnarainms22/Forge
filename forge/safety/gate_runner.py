"""Safety gates — check that code passes type checking and linting."""

from __future__ import annotations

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
