"""Apply patches with safety gates — snapshot, apply, verify, accept/reject."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from forge.patcher.patch import Patch
from forge.safety.gate_runner import GateRunner


@dataclass
class ApplyResult:
    patch: Patch
    applied: bool
    gate_passed: bool
    message: str = ""


class PatchApplicator:
    """Apply patches to source files with safety gates."""

    def __init__(self):
        self._gate_runner = GateRunner()

    def apply_with_gates(self, patches: list[Patch], dry_run: bool = False) -> list[ApplyResult]:
        """Apply patches, gating each rule's patches as a group.

        A group is accepted unless it *introduces* a new mypy/ruff diagnostic
        versus the pre-group state — so a valid fix lands even on a file with
        unrelated pre-existing issues, while anything that breaks code rolls
        back. If dry_run=True, nothing is written.
        """
        results: list[ApplyResult] = []

        # Group patches by file
        by_file: dict[str, list[Patch]] = {}
        for p in patches:
            by_file.setdefault(p.file, []).append(p)

        for file_path_str, file_patches in by_file.items():
            file_path = Path(file_path_str)
            if not file_path.exists():
                for p in file_patches:
                    results.append(ApplyResult(
                        patch=p, applied=False, gate_passed=False,
                        message=f"File not found: {file_path}",
                    ))
                continue

            # Apply bottom-up so multi-line edits don't shift later targets.
            file_patches.sort(key=lambda p: p.line_start, reverse=True)

            # Filter out patches that never write (reported individually).
            writable: list[Patch] = []
            for patch in file_patches:
                if dry_run:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=True,
                        message="Dry run — not applied",
                    ))
                elif not patch.auto_fixable:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=False,
                        message="flagged — manual fix required",
                    ))
                elif patch.old_code == patch.new_code:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=False,
                        message="no-op patch (rule error) — skipped",
                    ))
                else:
                    writable.append(patch)

            if not writable:
                continue

            # Group by rule so a rule's interdependent patches (e.g. R006's
            # secret rewrite + its `import os`) are validated together, while
            # independent rules don't block one another.
            groups: dict[str, list[Patch]] = {}
            for patch in writable:
                groups.setdefault(patch.rule_id, []).append(patch)

            for group in groups.values():
                pre_group = file_path.read_text()
                baseline = self._gate_runner.diagnostics(file_path)

                applied: list[Patch] = []
                for patch in group:
                    patched = self._apply_patch(file_path.read_text(), patch)
                    if patched is None:
                        results.append(ApplyResult(
                            patch=patch, applied=False, gate_passed=False,
                            message="Could not locate code to patch",
                        ))
                        continue
                    file_path.write_text(patched)
                    applied.append(patch)

                if not applied:
                    continue

                after = self._gate_runner.diagnostics(file_path)
                if baseline.inconclusive or after.inconclusive:
                    file_path.write_text(pre_group)
                    ok, message = False, "gate inconclusive (mypy/ruff failed to run) — not applied"
                else:
                    introduced = after.introduced_over(baseline)
                    if introduced:
                        file_path.write_text(pre_group)
                        ok = False
                        message = "would introduce: " + "; ".join(
                            f"{d.code} {d.message}".strip() for d in introduced)
                    else:
                        ok, message = True, "All gates passed (no new diagnostics)"

                for patch in applied:
                    results.append(ApplyResult(
                        patch=patch, applied=ok, gate_passed=ok, message=message,
                    ))

        return results

    def _apply_patch(self, source: str, patch: Patch) -> str | None:
        """Apply a single patch to source text. Returns None if old_code not found."""
        if patch.old_code in source:
            return source.replace(patch.old_code, patch.new_code, 1)
        # Try line-based replacement
        lines = source.splitlines(keepends=True)
        start = patch.line_start - 1
        end = patch.line_end
        if start < 0 or end > len(lines):
            return None
        old_section = "".join(lines[start:end])
        if patch.old_code.strip() in old_section:
            new_lines = lines[:start] + [patch.new_code + "\n"] + lines[end:]
            return "".join(new_lines)
        return None

    def preview_patches(self, patches: list[Patch]) -> str:
        """Return a unified diff preview of all patches."""
        if not patches:
            return "No patches to apply."
        parts = []
        for p in patches:
            parts.append(f"[{p.rule_id}] {p.description}")
            parts.append(f"  File: {p.file}:{p.line_start}")
            parts.append(f"  Confidence: {p.confidence}")
            parts.append(p.unified_diff())
            parts.append("")
        return "\n".join(parts)
