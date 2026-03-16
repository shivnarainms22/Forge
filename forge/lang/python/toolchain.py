"""Subprocess wrappers for Python dev tools."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ToolResult:
    returncode: int
    stdout: str
    stderr: str
    issues: list[dict] = field(default_factory=list)


class PythonToolchain:
    """Run Python development tools as subprocesses."""

    def run_mypy(self, path: Path) -> ToolResult:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "mypy", "--no-color-output", str(path)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            return ToolResult(
                returncode=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return ToolResult(returncode=1, stdout="", stderr=str(e))

    def run_ruff(self, path: Path) -> ToolResult:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "ruff", "check", "--output-format=json", str(path)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            issues = []
            if result.stdout.strip():
                try:
                    issues = json.loads(result.stdout)
                except json.JSONDecodeError:
                    pass
            return ToolResult(
                returncode=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr,
                issues=issues,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return ToolResult(returncode=1, stdout="", stderr=str(e))

    def run_pytest(self, path: Path) -> ToolResult:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", str(path), "-v", "--tb=short"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            return ToolResult(
                returncode=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return ToolResult(returncode=1, stdout="", stderr=str(e))
