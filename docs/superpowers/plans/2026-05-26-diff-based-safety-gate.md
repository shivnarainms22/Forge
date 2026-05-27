# Diff-Based Safety Gate — Implementation Plan

> **For agentic workers:** execute with TDD (failing test → implement → pass → commit). Steps use `- [ ]`.

**Goal:** Make the safety gate accept a patch unless it *introduces a new diagnostic*, instead of requiring a globally clean file.

**Spec:** `docs/superpowers/specs/2026-05-26-diff-based-safety-gate-design.md`

**Tech:** Python 3.13, stdlib `re`/`collections.Counter`, pytest. Run via `uv run`.

---

### Task 1: Diagnostic identities + `GateRunner.diagnostics()`

**Files:** Modify `forge/safety/gate_runner.py`; extend `tests/unit/test_gate_runner.py`.

- [ ] **Step 1: Failing tests**

```python
from collections import Counter
from forge.safety.gate_runner import Diagnostic, DiagnosticSet, GateRunner


def test_parse_mypy_diagnostics_drops_line():
    out = (
        'x.py:10: error: "int" has no attribute "strip"  [attr-defined]\n'
        'x.py:35: error: Missing return statement  [return]\n'
        'x.py:35: note: some note\n'
        'Found 2 errors in 1 file (checked 1 source file)\n'
    )
    diags = GateRunner._parse_mypy(out)
    assert Diagnostic("mypy", "attr-defined", '"int" has no attribute "strip"') in diags
    assert Diagnostic("mypy", "return", "Missing return statement") in diags
    assert all(d.code != "" or "note" not in d.message for d in diags)  # notes skipped
    assert len(diags) == 2


def test_parse_ruff_diagnostics():
    issues = [{"code": "F841", "message": "Local variable `temp` is assigned to but never used",
               "location": {"row": 18, "column": 5}}]
    diags = GateRunner._parse_ruff(issues)
    assert diags == [Diagnostic("ruff", "F841", "Local variable `temp` is assigned to but never used")]


def test_introduced_over_multiset():
    base = DiagnosticSet(counts=Counter([Diagnostic("ruff", "F841", "a")]), inconclusive=False)
    after = DiagnosticSet(counts=Counter([Diagnostic("ruff", "F841", "a"),
                                          Diagnostic("ruff", "F841", "a")]), inconclusive=False)
    assert after.introduced_over(base) == [Diagnostic("ruff", "F841", "a")]  # the 2nd one is new


def test_introduced_over_subset_is_empty():
    base = DiagnosticSet(counts=Counter([Diagnostic("mypy", "x", "m"), Diagnostic("ruff", "F841", "a")]),
                         inconclusive=False)
    after = DiagnosticSet(counts=Counter([Diagnostic("mypy", "x", "m")]), inconclusive=False)
    assert after.introduced_over(base) == []
```

- [ ] **Step 2: Run, expect fail.**

- [ ] **Step 3: Implement** — add to `gate_runner.py` (keep existing `GateStatus`/`GateResult`/`run`):

```python
import re
from collections import Counter


@dataclass(frozen=True)
class Diagnostic:
    tool: str
    code: str
    message: str


@dataclass
class DiagnosticSet:
    counts: Counter
    inconclusive: bool = False

    def introduced_over(self, baseline: "DiagnosticSet") -> list:
        return list((self.counts - baseline.counts).elements())


_MYPY_RE = re.compile(
    r"^.+?:\d+:(?:\d+:)?\s*(?P<sev>error|warning):\s*(?P<msg>.*?)(?:\s+\[(?P<code>[\w-]+)\])?$"
)
```

Add methods to `GateRunner`:

```python
    @staticmethod
    def _parse_mypy(stdout: str) -> list[Diagnostic]:
        out = []
        for line in stdout.splitlines():
            m = _MYPY_RE.match(line.strip())
            if m and m.group("sev") == "error":
                out.append(Diagnostic("mypy", m.group("code") or "", m.group("msg").strip()))
        return out

    @staticmethod
    def _parse_ruff(issues: list[dict]) -> list[Diagnostic]:
        return [Diagnostic("ruff", i.get("code") or "", i.get("message", "")) for i in issues]

    def diagnostics(self, path: Path) -> DiagnosticSet:
        counts: Counter = Counter()
        inconclusive = False

        mypy = self._toolchain.run_mypy(path)
        mypy_diags = self._parse_mypy(mypy.stdout)
        if mypy.returncode != 0 and not mypy_diags:
            inconclusive = True
        counts.update(mypy_diags)

        ruff = self._toolchain.run_ruff(path)
        ruff_diags = self._parse_ruff(ruff.issues)
        if ruff.returncode not in (0, 1) or (ruff.returncode == 1 and not ruff_diags):
            inconclusive = True
        counts.update(ruff_diags)

        return DiagnosticSet(counts=counts, inconclusive=inconclusive)
```

- [ ] **Step 4: Run, expect pass.**
- [ ] **Step 5: Commit** — `feat: add diagnostic-set extraction to GateRunner`

---

### Task 2: Applicator uses before/after diff

**Files:** Modify `forge/patcher/applicator.py`; add `tests/unit/test_applicator_gatediff.py`.

- [ ] **Step 1: Failing tests**

```python
import tempfile
from pathlib import Path
from forge.patcher.applicator import PatchApplicator
from forge.patcher.patch import Patch, PatchKind


def _write(code):
    f = Path(tempfile.mkdtemp()) / "m.py"
    f.write_text(code)
    return f


def test_fix_applies_despite_unrelated_preexisting_error():
    # pre-existing F841 (unused `dead`) is unrelated to the secret fix
    code = 'import os\n\n\ndef f():\n    dead = 1\n    return 2\n\n\nTOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n'
    f = _write(code)
    p = Patch(file=str(f), line_start=9, line_end=9,
              old_code='TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"',
              new_code='TOKEN = os.environ["TOKEN"]  # FORGE',
              rule_id="FORGE-R006", description="secret", kind=PatchKind.SECURITY,
              confidence=0.85, auto_fixable=True)
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is True
    assert 'os.environ["TOKEN"]' in f.read_text()


def test_patch_introducing_new_error_is_rolled_back():
    code = "def f():\n    return 1\n"
    f = _write(code)
    p = Patch(file=str(f), line_start=2, line_end=2,
              old_code="    return 1", new_code="    return undefined_name",
              rule_id="FORGE-RTEST", description="bad", kind=PatchKind.CORRECTNESS,
              confidence=0.9, auto_fixable=True)
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is False
    assert f.read_text() == code  # rolled back


def test_inconclusive_gate_rolls_back(monkeypatch):
    from collections import Counter
    from forge.safety.gate_runner import DiagnosticSet
    code = "x = 1\n"
    f = _write(code)
    p = Patch(file=str(f), line_start=1, line_end=1, old_code="x = 1", new_code="x = 2",
              rule_id="R", description="d", auto_fixable=True)
    app = PatchApplicator()
    monkeypatch.setattr(app._gate_runner, "diagnostics",
                        lambda path: DiagnosticSet(counts=Counter(), inconclusive=True))
    [res] = app.apply_with_gates([p])
    assert res.applied is False
    assert "inconclusive" in res.message.lower()
```

- [ ] **Step 2: Run, expect fail.**

- [ ] **Step 3: Implement** — in `applicator.py`, capture baseline before applying and diff after. Replace the `gate_result = self._gate_runner.run(...)` / `all_passed()` block:

```python
            snapshot.capture(file_path)
            baseline = self._gate_runner.diagnostics(file_path)
            # ... existing writable-filtering + apply loop producing `applied` ...

            if not applied:
                continue

            after = self._gate_runner.diagnostics(file_path)
            if baseline.inconclusive or after.inconclusive:
                snapshot.restore(file_path)
                msg = "gate inconclusive (mypy/ruff failed to run) — not applied"
                ok = False
            else:
                introduced = after.introduced_over(baseline)
                if introduced:
                    snapshot.restore(file_path)
                    msg = "would introduce: " + "; ".join(
                        f"{d.code} {d.message}".strip() for d in introduced)
                    ok = False
                else:
                    msg = "All gates passed (no new diagnostics)"
                    ok = True

            for patch in applied:
                results.append(ApplyResult(patch=patch, applied=ok, gate_passed=ok, message=msg))
```

Note: `snapshot.capture` must move to *before* the apply loop (it currently is); baseline runs right after capture. Remove the old `GateStatus` import if unused.

- [ ] **Step 4: Run, expect pass.** Also run `tests/unit/test_applicator.py tests/unit/test_applicator_honesty.py`.
- [ ] **Step 5: Commit** — `feat: gate patches by introduced-diagnostics diff, not whole-file cleanliness`

---

### Task 3: Integration + verification

- [ ] **Step 1:** Re-run rule-engine apply on a `buggy_code.py` copy; assert R003 + R006 now apply and the result still `ast.parse`s; R004/R005/R007/R008 remain flagged.
- [ ] **Step 2:** Fast suite — `uv run python -m pytest tests/unit/test_gate_runner.py tests/unit/test_applicator*.py tests/unit/test_rules_*.py tests/unit/test_report.py -v`.
- [ ] **Step 3:** Bump version 0.4.1 → 0.4.2 (`forge/__init__.py`, `pyproject.toml`, `tests/e2e/test_cli.py` assertion); update CLAUDE.md (gate is diff-based; new gotcha). 
- [ ] **Step 4:** Full suite `uv run python -m pytest -q > log 2>&1; echo $? ` — capture pytest's own exit code (not piped tail). Confirm green (account for environmental verifier timeouts per memory).
- [ ] **Step 5:** Commit, then `finishing-a-development-branch`.
