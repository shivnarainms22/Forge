"""Top-level orchestrator: parse -> UIR -> intent -> verify -> report."""

from __future__ import annotations

from pathlib import Path

from forge.intent.extractor import IntentExtractor
from forge.lang.python.parser import PythonParser
from forge.lang.python.to_uir import PythonToUIR
from forge.lang.uir import Purity
from forge.safety.gate_runner import GateRunner
from forge.utils.report import FunctionReport, ReportGenerator
from forge.verifier.orchestrator import Verifier, VerificationStatus


class Pipeline:
    """Run the full verification pipeline on a Python file."""

    def __init__(self):
        self._parser = PythonParser()
        self._to_uir = PythonToUIR()
        self._intent = IntentExtractor()
        self._verifier = Verifier()
        self._gate_runner = GateRunner()
        self._report = ReportGenerator()

    def run(self, path: Path) -> str:
        # Step 1: Parse
        parsed_functions = self._parser.parse(path)
        if not parsed_functions:
            return self._report.generate(
                file_path=str(path),
                function_reports=[],
                gate_summary={},
            )

        # Step 2: Convert to UIR
        uir_functions = self._to_uir.convert(
            parsed_functions, imports=self._parser.last_imports
        )
        for fn in uir_functions:
            fn.source_file = str(path)

        # Step 3: Safety gates
        gate_result = self._gate_runner.run(path)
        gate_summary = {
            name: status.name for name, status in gate_result.gates.items()
        }

        # Step 4: For each function, extract intent and verify
        function_reports: list[FunctionReport] = []
        module_path = self._path_to_module(path)
        project_root = self._find_project_root(path)

        for fn in uir_functions:
            properties = self._intent.extract(fn)
            results = []

            if fn.purity == Purity.PURE and properties:
                for prop in properties:
                    result = self._verifier.verify(
                        prop,
                        module_path=module_path,
                        project_root=project_root,
                    )
                    results.append(result)

            passed = sum(1 for r in results if r.status == VerificationStatus.PASSED)
            function_reports.append(FunctionReport(
                name=fn.name,
                purity=fn.purity,
                properties_checked=len(results),
                properties_passed=passed,
                results=results,
            ))

        # Step 5: Generate report
        return self._report.generate(
            file_path=str(path),
            function_reports=function_reports,
            gate_summary=gate_summary,
        )

    def _path_to_module(self, path: Path) -> str:
        """Convert file path to Python dotted module path."""
        path = path.resolve()
        # Try to find a reasonable module path relative to cwd
        try:
            rel = path.relative_to(Path.cwd())
        except ValueError:
            rel = path
        parts = rel.with_suffix("").parts
        return ".".join(parts)

    def _find_project_root(self, path: Path) -> Path:
        """Find the project root (directory with pyproject.toml or .git)."""
        current = path.resolve().parent
        for _ in range(10):  # max 10 levels up
            if (current / "pyproject.toml").exists() or (current / ".git").exists():
                return current
            parent = current.parent
            if parent == current:
                break
            current = parent
        return Path.cwd()
