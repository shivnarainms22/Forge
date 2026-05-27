"""Apply patches with safety gates — snapshot, apply, verify, accept/reject."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from forge.patcher.patch import Patch
from forge.safety.gate_runner import GateRunner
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

            # Filter out patches that never write (reported individually). The
            # remaining "writable" patches are applied as a group and gated once
            # per file, so interdependent fixes (e.g. an `import os` insertion
            # plus the call that uses it) are validated against the final state
            # rather than inconsistent intermediate states.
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

            # Baseline diagnostics on the original file, before any writes.
            baseline = self._gate_runner.diagnostics(file_path)

            applied: list[Patch] = []
            for patch in writable:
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

            # Accept the patch set unless it *introduces* a new diagnostic. This
            # lets a valid fix land on a file that already has unrelated lint/type
            # issues, while still blocking any patch that breaks something. If a
            # tool failed to run (timeout / missing), the result is inconclusive
            # and we roll back to stay safe.
            after = self._gate_runner.diagnostics(file_path)
            if baseline.inconclusive or after.inconclusive:
                snapshot.restore(file_path)
                ok, message = False, "gate inconclusive (mypy/ruff failed to run) — not applied"
            else:
                introduced = after.introduced_over(baseline)
                if introduced:
                    snapshot.restore(file_path)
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
