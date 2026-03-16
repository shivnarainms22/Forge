"""Top-level orchestrator: parse -> UIR -> intent -> verify -> fix -> report."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from forge.fixers.rule_engine import RuleEngine
from forge.input.project_scanner import ProjectScanner
from forge.intent.extractor import IntentExtractor
from forge.lang.python.parser import PythonParser
from forge.lang.python.to_uir import PythonToUIR
from forge.lang.uir import Purity
from forge.patcher.applicator import ApplyResult, PatchApplicator
from forge.patcher.patch import Patch
from forge.safety.gate_runner import GateRunner
from forge.utils.report import FunctionReport, ReportGenerator
from forge.verifier.orchestrator import Verifier, VerificationStatus


@dataclass
class PipelineResult:
    report: str
    patches: list[Patch] = field(default_factory=list)
    apply_results: list[ApplyResult] = field(default_factory=list)


class Pipeline:
    """Run the full verification pipeline on Python file(s)."""

    def __init__(self):
        self._parser = PythonParser()
        self._to_uir = PythonToUIR()
        self._intent = IntentExtractor()
        self._verifier = Verifier()
        self._gate_runner = GateRunner()
        self._report = ReportGenerator()
        self._rule_engine = RuleEngine()
        self._scanner = ProjectScanner()
        self._applicator = PatchApplicator()

    def run(
        self,
        path: Path,
        accept: bool = False,
        dry_run: bool = False,
    ) -> PipelineResult:
        """Run pipeline on a file or directory.

        accept: if True, apply fixes that pass safety gates
        dry_run: if True, report what would be fixed without changing anything
        """
        # Handle directory scanning
        if path.is_dir():
            return self._run_project(path, accept=accept, dry_run=dry_run)
        return self._run_file(path, accept=accept, dry_run=dry_run)

    def _run_project(
        self, directory: Path, accept: bool, dry_run: bool
    ) -> PipelineResult:
        """Run pipeline on all Python files in a directory."""
        files = self._scanner.scan(directory)
        if not files:
            return PipelineResult(
                report=self._report.generate(
                    file_path=str(directory),
                    function_reports=[],
                    gate_summary={},
                )
            )

        all_reports = []
        all_patches = []
        all_apply_results = []

        for file_path in files:
            result = self._run_file(file_path, accept=accept, dry_run=dry_run)
            all_reports.append(result.report)
            all_patches.extend(result.patches)
            all_apply_results.extend(result.apply_results)

        combined_report = "\n\n---\n\n".join(all_reports)
        return PipelineResult(
            report=combined_report,
            patches=all_patches,
            apply_results=all_apply_results,
        )

    def _run_file(
        self, path: Path, accept: bool, dry_run: bool
    ) -> PipelineResult:
        """Run pipeline on a single file."""
        # Step 1: Parse
        parsed_functions = self._parser.parse(path)
        if not parsed_functions:
            return PipelineResult(
                report=self._report.generate(
                    file_path=str(path),
                    function_reports=[],
                    gate_summary={},
                )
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

        # Step 5: Rule-based fix detection
        patches = self._rule_engine.scan(path)

        # Step 6: Apply fixes if requested
        apply_results = []
        if patches and (accept or dry_run):
            apply_results = self._applicator.apply_with_gates(
                patches, dry_run=dry_run
            )

        # Step 7: Generate report
        report = self._report.generate(
            file_path=str(path),
            function_reports=function_reports,
            gate_summary=gate_summary,
            patches=patches,
            apply_results=apply_results if apply_results else None,
        )

        return PipelineResult(
            report=report,
            patches=patches,
            apply_results=apply_results,
        )

    def _path_to_module(self, path: Path) -> str:
        """Convert file path to Python dotted module path."""
        path = path.resolve()
        try:
            rel = path.relative_to(Path.cwd())
        except ValueError:
            rel = path
        parts = rel.with_suffix("").parts
        return ".".join(parts)

    def _find_project_root(self, path: Path) -> Path:
        """Find the project root (directory with pyproject.toml or .git)."""
        current = path.resolve().parent
        for _ in range(10):
            if (current / "pyproject.toml").exists() or (current / ".git").exists():
                return current
            parent = current.parent
            if parent == current:
                break
            current = parent
        return Path.cwd()
