# Forge v0.4.2 — Diff-Based Safety Gate

## Problem

The safety gate (`GateRunner`) runs mypy + ruff on the whole patched file and
requires a globally clean result (`all_passed()`). The applicator rolls a patch
back unless the entire file passes both tools.

This conflates two questions:
1. *"Did this patch break anything?"* — the gate's actual job.
2. *"Is this whole file perfect?"* — what it currently checks.

Consequence (observed by running `forge` on `tests/fixtures/python/buggy_code.py`):
a correct, mechanical fix like R006 (`SECRET = "..."` → `os.environ["SECRET"]`)
is **rejected** because *unrelated* pre-existing problems exist elsewhere in the
file:

```
ruff:  F841 'temp'/'password'/'token' assigned but never used
mypy:  line 10: "int" has no attribute "strip"
       line 35: Missing return statement
```

None are caused by the fix. But because the gate demands a globally clean file,
no auto-fix applies. Real-world files almost always have *some* lint/type nit, so
auto-fixes would rarely apply at all — defeating the tool's purpose.

## Why this is the root-cause fix (not a band-aid)

The fix is to make the gate's criterion **relative**: accept a patch unless it
**introduces a new diagnostic**. This aligns the mechanism with the gate's
purpose (regression guard on the patch), instead of overreaching to "file is
perfect."

A naive "compare error counts" would itself be a band-aid — it misses
*fix-one-break-one* (count nets to zero) and breaks under line shifts (inserting
a guard moves every diagnostic below it). The correct approach is a
**line-shift-robust diagnostic-set diff**:

1. Normalize each diagnostic to its identity `(tool, code, message)` with
   **line/column dropped** (so shifts don't matter; ruff `F841 Local variable
   'temp'...` and mypy `"int" has no attribute "strip"` are stable identities).
2. Compare as a **multiset** (Counter), so a second identical-message error is
   still caught as introduced.
3. Reject iff `after - before` (multiset difference) is non-empty.

### Known, accepted imprecision
Dropping line numbers means two *structurally distinct* errors that share
identical normalized text are treated as fungible. This only matters when counts
differ, and it errs toward rejecting (safe), never toward silently accepting a
real regression. Named explicitly rather than hidden.

### Tool-execution failure must be inconclusive (safety)
If mypy/ruff fails to *run* (timeout — exactly our current machine condition —
or not installed), the diff would see empty before/after and wrongly accept
everything. So `diagnostics()` reports a tool as **inconclusive** when it neither
ran clean (`returncode == 0`) nor produced any parseable diagnostics. The
applicator treats an inconclusive baseline or post-state as gate failure and
rolls back. This preserves today's conservative behavior during tool failure.

## Design

### `forge/safety/gate_runner.py`

```python
@dataclass(frozen=True)
class Diagnostic:
    tool: str       # "mypy" | "ruff"
    code: str       # e.g. "F841", "attr-defined", "" if none
    message: str    # line/column stripped

@dataclass
class DiagnosticSet:
    counts: Counter[Diagnostic]
    inconclusive: bool          # a tool failed to run

    def introduced_over(self, baseline: "DiagnosticSet") -> list[Diagnostic]:
        diff = self.counts - baseline.counts   # multiset difference
        return list(diff.elements())
```

- `GateRunner.diagnostics(path) -> DiagnosticSet`
  - Runs mypy + ruff via the toolchain (reuse existing `run_mypy`/`run_ruff`).
  - ruff: build `Diagnostic("ruff", issue["code"] or "", issue["message"])`
    from `ToolResult.issues`.
  - mypy: parse stdout lines `…:line[:col]: error: <msg>  [code]`; keep only
    `error` severity (skip `note`/summary); build
    `Diagnostic("mypy", code or "", msg)`.
  - A tool is conclusive iff `returncode == 0` or it produced ≥1 diagnostic;
    otherwise set `inconclusive = True`.
- `run()` / `GateResult` / `all_passed()` are **unchanged** — `pipeline.py`
  still uses `run()` for the report's gate summary.

### `forge/patcher/applicator.py`

Replace the post-apply `run().all_passed()` check with a before/after diff:

```python
snapshot.capture(file_path)
baseline = self._gate_runner.diagnostics(file_path)
# … apply writable patches …
after = self._gate_runner.diagnostics(file_path)

if baseline.inconclusive or after.inconclusive:
    snapshot.restore(file_path)
    msg = "gate inconclusive (mypy/ruff failed to run) — not applied"
    # mark all applied patches not-applied with msg
elif (introduced := after.introduced_over(baseline)):
    snapshot.restore(file_path)
    msg = "would introduce: " + "; ".join(f"{d.code} {d.message}" for d in introduced)
    # mark not-applied
else:
    # mark all applied, "All gates passed (no new diagnostics)"
```

Baseline runs once per file before applying (the batch model already groups
patches per file).

## Testing (TDD)

Unit (`tests/unit/test_gate_runner.py`):
- mypy stdout parsing → correct `Diagnostic` identities, line dropped.
- ruff issues → `Diagnostic` identities.
- `introduced_over`: empty when after ⊆ before; non-empty when a new identity
  appears; multiset catches a duplicated message.
- inconclusive flag set when a tool returns non-zero with no diagnostics.

Applicator (`tests/unit/test_applicator_gatediff.py`):
- A valid fix on a file with a **pre-existing unrelated error** is **applied**
  (regression for the observed bug). Use a small file: pre-existing `F841`
  unused var + a hardcoded secret; assert the secret patch applies.
- A patch that **introduces a new error** (e.g. references an undefined name) is
  **rolled back**; file unchanged.
- Inconclusive gate (monkeypatch `diagnostics` to return `inconclusive=True`)
  → rollback.

Integration: re-run rule-engine apply on a copy of `buggy_code.py`; R003/R006
now apply (file still compiles), R004/R005/R007/R008 remain flagged.

Full suite green (`uv run python -m pytest`), exit 0 (capture pytest's own code,
not a piped `tail`).

## Out of scope
- mypy structured JSON output (parse stdout text; mypy's `--output-format` is not
  reliably available across versions).
- Changing `run()`/report behavior.
- The verifier timeout (environmental).
