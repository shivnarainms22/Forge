# Forge v0.4.1 — Rule Correctness & Honest Reporting

## Overview

A code review of the v0.4.0 rule work (R003–R008) found one design-level
problem and several correctness bugs, all reproduced by running the code. The
common root cause for most of them is that the rules do crude **regex/line-based
parsing** of Python source instead of parsing it. This spec replaces that
approach with Python's stdlib `ast` for the semantic rules, and makes the
patch-application pipeline **honest** about the difference between a fix and a
detection.

**Version bump:** 0.4.0 → 0.4.1

## Confirmed defects (with evidence)

| # | Severity | Defect | Evidence |
|---|----------|--------|----------|
| 1 | High | Detect-only rules (R004/R005/R007/R008) emit no-op patches (`new_code == old_code`); applicator reports `applied=True, "All gates passed"` while the file is unchanged | `applied=True gate_passed=True ... file changed: False` |
| 2 | High | R003 flags `name: str \| None = None` and injects `raise ValueError`, defeating the optional param | `R003 on optional-with-default: [...'name']` |
| 3 | High | R006 rewrites to `os.environ.get(...)` without ensuring `import os`; gate fails → always rolled back. Also changes type `str` → `str \| None` | code read + gate reasoning |
| 4 | High | Rules scan inside strings & comments (gotcha #5 not carried forward) | `R004 in string/comment: ['...b','...y']`; `R004 on % formatting: ['...s']` |
| 5 | Med | R008 flags `obj.exec()` / method calls as builtin; non-greedy `.+?` breaks on nested parens; misses zero-arg `eval()` | `R008 on method .exec: [...'exec()']` |
| 6 | Med | Line/regex function parsing misses `async def`, nested functions, multiline signatures, decorators; duplicated `_find_function_ranges` | code read |
| 7 | Low | R004 `_is_guarded` is order-insensitive & function-global; `%` formatting matched as division | code read + evidence above |
| 8 | Low | `unified_diff` uses approximate hunk headers | code read |

## Decisions

- **Use Python stdlib `ast`** for the semantic rules (R003/R004/R005/R007/R008),
  not regex and not tree-sitter. Rationale: these are Python-specific semantic
  checks. `ast` is a real parser — strings, comments, `async def`, nested
  functions, multiline signatures, and method-vs-builtin calls are handled
  correctly for free, with `lineno`/`end_lineno`/`col_offset` available for
  building patches. Zero new dependencies. tree-sitter remains the pipeline's
  multi-language front door; it is the wrong tool for precise single-language
  analysis. `ast.parse` is wrapped in `try/except SyntaxError` so a broken file
  degrades to "no findings" rather than crashing.
- **R004/R005/R007/R008 are legitimately detect-only.** There is no safe
  automatic choice for what a function should return, or whether deleting an
  unused assignment drops a side effect. They will be honest detections, not
  fake edits.

## Design

### 1. Honest detect-vs-fix — `Patch.auto_fixable`

Add `auto_fixable: bool = True` to `Patch` (`forge/patcher/patch.py`).

- Detect-only rules set `auto_fixable=False`. For these, `new_code` stays equal
  to `old_code` and the human-readable suggestion lives in `description`. The
  applicator keys off the flag, not the code equality.
- `PatchApplicator.apply_with_gates`:
  - If `not patch.auto_fixable`: never write; record
    `ApplyResult(applied=False, gate_passed=False, message="flagged — manual fix required")`.
  - If `auto_fixable=True` but `old_code == new_code`: treat as a rule bug —
    record `applied=False, message="no-op patch (rule error)"`, never report
    "applied".
- Report (`forge/utils/report.py`) separates **Fixes applied** from
  **Findings (manual review)**.

### 2. R003 (`none_check.py`) on `ast`

- Walk `FunctionDef`/`AsyncFunctionDef`. For each arg with an `Optional[X]` or
  `X | None` annotation:
  - **Skip** if its default is `None` (confirmed false positive).
  - Skip if the body already guards it (`if x is None`, `if x is not None`).
  - Otherwise emit an auto-fix inserting the guard after the docstring.
- Confidence stays 0.8. `auto_fixable=True`.

### 3. R006 (`hardcoded_secret.py`) on `ast`

- Detect assignments of string constants to secret-named targets, or string
  constants matching the secret patterns.
- Use `os.environ["VAR"]` (fail-loud, preserves `str`).
- If `import os` is absent, emit a second patch inserting it (after
  `from __future__` import / module docstring), deduped across multiple secrets.
- Confidence 0.85. `auto_fixable=True`.

### 4. R004 (`division_guard.py`) on `ast`

- Find `BinOp` with `Div`/`FloorDiv`/`Mod` operators where the divisor is a
  `Name` (skip numeric literal divisors).
- `Mod` with a `str`/bytes left operand is string formatting → ignored.
- Guard check uses real surrounding-function analysis (a guard `if`-test that
  references the divisor). Detect-only. Confidence 0.7. `auto_fixable=False`.

### 5. R005 (`unused_var.py`) on `ast`

- Per function scope, collect `Name` nodes in `Store` vs `Load` context.
  A simple `x = ...` target never loaded (and never `global`/`nonlocal`,
  not `_`-prefixed) is unused. Detect-only. Confidence 0.6. `auto_fixable=False`.

### 6. R007 (`missing_return.py`) on `ast`

- For a function that contains at least one `return <value>` and is not
  annotated `-> None`: determine whether every path terminates. A block
  "terminates" if its last statement is `return`/`raise`, or an `if` with an
  `else` where all branches terminate, or a `try` whose relevant clauses
  terminate. If the top-level body can fall through, flag it. Detect-only.
  Confidence 0.7. `auto_fixable=False`.

### 7. R008 (`unsafe_eval.py`) on `ast`

- `ast.Call` whose `func` is an `ast.Name` with id in `{eval, exec}` and whose
  argument is not a constant string literal. `ast.Attribute` calls
  (`obj.eval()`) are ignored. Detect-only. Confidence 0.9. `auto_fixable=False`.

### Shared helper

`forge/fixers/rules/_ast_utils.py` (new): `parse(source) -> ast.Module | None`
(swallows `SyntaxError`), plus small helpers for annotation/optional detection
and "block terminates" analysis. Removes the duplicated `_find_function_ranges`.

## Testing (TDD)

- Per-rule regression tests for every reproduced false positive:
  optional-with-`None`-default (R003), `obj.exec()` (R008), division & `%`
  inside strings/comments (R004), `async def` and nested functions (R005/R007).
- True-positive tests preserved against `tests/fixtures/python/buggy_code.py`.
- Applicator test: a detect-only patch is reported `applied=False` / flagged,
  **never** "applied" — locks in defect #1.
- R006 test: applied fix produces code that imports `os` and passes gates.
- Full suite must pass (`uv run python -m pytest -v`), exit code 0.

## Out of scope

- R001 (mutable default) and R002 (bare except) — not in the findings, working.
- LLM fixer, intent extraction, verifier — untouched.
- `unified_diff` (#8) — left as-is; preview-only, no functional impact. Noted.
