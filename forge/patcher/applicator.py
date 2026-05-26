"""Apply patches with safety gates — snapshot, apply, verify, accept/reject."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from forge.patcher.patch import Patch
from forge.safety.gate_runner import GateRunner, GateStatus
from forge.safety.snapshot import Snapshot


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
        """Apply patches one at a time, each going through safety gates.

        If dry_run=True, don't write anything — just report what would happen.
        """
        results = []
        snapshot = Snapshot()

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

            # Capture snapshot
            snapshot.capture(file_path)

            # Sort patches by line number descending so we apply bottom-up
            # (avoids line offset issues)
            file_patches.sort(key=lambda p: p.line_start, reverse=True)

            for patch in file_patches:
                if dry_run:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=True,
                        message="Dry run — not applied",
                    ))
                    continue

                if not patch.auto_fixable:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=False,
                        message="flagged — manual fix required",
                    ))
                    continue

                if patch.old_code == patch.new_code:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=False,
                        message="no-op patch (rule error) — skipped",
                    ))
                    continue

                # Read current content
                current = file_path.read_text()

                # Apply patch
                patched = self._apply_patch(current, patch)
                if patched is None:
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=False,
                        message="Could not locate code to patch",
                    ))
                    continue

                # Write patched version
                file_path.write_text(patched)

                # Run safety gates
                gate_result = self._gate_runner.run(file_path)

                if gate_result.all_passed():
                    results.append(ApplyResult(
                        patch=patch, applied=True, gate_passed=True,
                        message="All gates passed",
                    ))
                else:
                    # Rollback
                    snapshot.restore(file_path)
                    failed = ", ".join(gate_result.failed_gates())
                    results.append(ApplyResult(
                        patch=patch, applied=False, gate_passed=False,
                        message=f"Gate(s) failed: {failed}",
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
