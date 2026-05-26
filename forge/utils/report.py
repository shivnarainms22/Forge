"""Generate markdown verification reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from forge.lang.uir import Purity
from forge.patcher.patch import FixStrategy
from forge.verifier.orchestrator import VerificationResult, VerificationStatus


@dataclass
class FunctionReport:
    name: str
    purity: Purity
    properties_checked: int
    properties_passed: int
    results: list[VerificationResult] = field(default_factory=list)


@dataclass
class VerificationSummary:
    total_functions: int
    pure_functions: int
    properties_checked: int
    properties_passed: int
    confidence: float


class ReportGenerator:
    """Generate markdown verification reports."""

    def compute_summary(
        self,
        total_functions: int,
        pure_functions: int,
        properties_checked: int,
        properties_passed: int,
    ) -> VerificationSummary:
        if properties_checked == 0:
            confidence = 0.0
        else:
            confidence = properties_passed / properties_checked
        return VerificationSummary(
            total_functions=total_functions,
            pure_functions=pure_functions,
            properties_checked=properties_checked,
            properties_passed=properties_passed,
            confidence=round(confidence, 2),
        )

    def generate(
        self,
        file_path: str,
        function_reports: list[FunctionReport],
        gate_summary: dict[str, str],
        patches: list | None = None,
        apply_results: list | None = None,
    ) -> str:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines: list[str] = []
        lines.append("# Forge Verification Report")
        lines.append("")
        lines.append(f"**File:** `{file_path}`")
        lines.append(f"**Date:** {now}")
        lines.append("**Tier:** Heuristic (property-tested)")
        lines.append("")

        # Gate results
        lines.append("## Safety Gates")
        lines.append("")
        if gate_summary:
            for gate, status in gate_summary.items():
                lines.append(f"- **{gate}**: {status}")
        else:
            lines.append("- No gates run")
        lines.append("")

        # Summary stats
        total_props = sum(fr.properties_checked for fr in function_reports)
        passed_props = sum(fr.properties_passed for fr in function_reports)
        total_fns = len(function_reports)
        pure_fns = sum(1 for fr in function_reports if fr.purity == Purity.PURE)

        lines.append("## Summary")
        lines.append("")
        lines.append(f"- **Functions analyzed:** {total_fns}")
        lines.append(f"- **Pure functions:** {pure_fns}")
        lines.append(f"- **Properties checked:** {total_props}")
        lines.append(f"- **Properties passed:** {passed_props}")
        if total_props > 0:
            pct = round(passed_props / total_props * 100, 1)
            lines.append(f"- **Confidence:** {pct}%")
        lines.append("")

        # Per-function details
        if function_reports:
            lines.append("## Functions")
            lines.append("")
            for fr in function_reports:
                purity_label = fr.purity.name.lower().replace("_", " ")
                lines.append(f"### `{fr.name}` ({purity_label})")
                lines.append("")
                if not fr.results:
                    lines.append("- No properties to verify")
                for r in fr.results:
                    status = r.status.name
                    lines.append(f"- **{r.property.kind.name}**: {status}")
                    if r.counterexample:
                        lines.append(f"  - Counterexample: `{r.counterexample}`")
                    if r.examples_tested:
                        lines.append(f"  - Tested {r.examples_tested} examples")
                lines.append("")

        # Proposed fixes vs. detect-only findings
        if patches:
            fixes = [p for p in patches if getattr(p, "auto_fixable", True)]
            findings = [p for p in patches if not getattr(p, "auto_fixable", True)]

            if fixes:
                lines.append("## Proposed Fixes")
                lines.append("")
                for p in fixes:
                    self._render_patch(lines, p, apply_results)
                lines.append("")

            if findings:
                lines.append("## Findings — Manual Review")
                lines.append("")
                lines.append("_These issues were detected but cannot be auto-fixed safely._")
                lines.append("")
                for p in findings:
                    self._render_patch(lines, p, apply_results)
                lines.append("")

        return "\n".join(lines)

    def _render_patch(self, lines: list[str], p, apply_results) -> None:
        source_label = "Rule" if p.strategy == FixStrategy.RULE_BASED else "LLM"
        lines.append(f"- **[{source_label}: {p.rule_id}]** `{p.file}:{p.line_start}` — {p.description}")
        lines.append(f"  - Confidence: {p.confidence}")
        if apply_results:
            matching = [r for r in apply_results if r.patch is p]
            if matching:
                r = matching[0]
                status = "APPLIED" if r.applied else "NOT APPLIED"
                lines.append(f"  - Status: {status} — {r.message}")
