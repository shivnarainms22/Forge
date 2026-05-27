# Forge — CLAUDE.md

## Project Overview

Forge is a Python code verification and hardening tool for LLM-generated code. It uses property-based testing (Hypothesis), purity analysis, rule-based fixes, and LLM-assisted fixes (Claude API) to find and fix bugs.

**Version:** 0.4.2
**Python:** >=3.13
**Package manager:** uv (NOT pip directly)

## Commands

```bash
# Run all tests (ALWAYS use uv run — see "Critical Gotchas")
uv run python -m pytest -v

# Run specific test file
uv run python -m pytest tests/unit/test_verifier.py -v

# Run the tool
uv run forge verify <file.py>
uv run forge verify <file.py> --accept    # apply fixes
uv run forge verify <file.py> --no-llm    # skip LLM fixes
uv run forge diff <file.py>               # show proposed fixes
uv run forge init                          # create forge.toml

# Sync dependencies after pyproject.toml changes
uv sync
```

## Architecture

```
Pipeline: parse → UIR → intent → cross-function intent → verify → rule-fix → LLM-fix → report
```

### Core Pipeline (`forge/pipeline.py`)
1. **Parse** — tree-sitter extracts functions from Python files
2. **UIR** — converts to Universal Intermediate Representation with purity analysis
3. **Intent** — infers testable properties from function signatures/docstrings
4. **Cross-function intent** — detects inverse pairs (encode/decode etc.) across functions in a file
5. **Verify** — generates and runs Hypothesis property tests in subprocess
6. **Rule-fix** — 8 fix rules (R001-R008); R001/R002 are line-based, R003-R008 are ast-based
7. **LLM-fix** — Claude API fixes for failed verifications (optional, needs API key)
8. **Report** — markdown summary with per-function results

### Key Modules

| Module | Responsibility |
|--------|---------------|
| `forge/lang/python/parser.py` | tree-sitter Python parsing |
| `forge/lang/python/to_uir.py` | Purity analysis + UIR conversion |
| `forge/lang/uir.py` | UIR data model (TypeKind, Purity, UIRFunction) |
| `forge/intent/extractor.py` | Property inference + cross-function analysis |
| `forge/intent/property.py` | PropertyKind enum + FormalProperty dataclass |
| `forge/verifier/orchestrator.py` | Hypothesis test generation + subprocess execution |
| `forge/verifier/numpy_detect.py` | Detect numpy ndarray params for test strategies |
| `forge/fixers/rule_engine.py` | Deterministic fix rules (registers all 8 rules) |
| `forge/fixers/rules/` | Individual rule modules (one per rule) |
| `forge/fixers/rules/_ast_utils.py` | Shared ast helpers for R003-R008 (parse, function iteration, optional/docstring detection, control-flow termination) |
| `forge/fixers/llm_fixer.py` | Claude API iterative fixer |
| `forge/fixers/prompt.py` | LLM prompt templates |
| `forge/patcher/applicator.py` | Patch application with safety gates + rollback |
| `forge/safety/gate_runner.py` | mypy + ruff validation; `run()` for report summary, `diagnostics()` for the applicator's before/after diff |
| `forge/config.py` | forge.toml loading |
| `forge/cli.py` | Click CLI |

### Purity Classification
- **PURE** — no side effects, deterministic (gets DETERMINISTIC + NO_CRASH tests)
- **READ_ONLY** — reads global state (e.g., module-level constants)
- **SIDE_EFFECTING** — I/O, mutations, randomness

### Property Kinds (12 total)

| Property | Detection | Test |
|----------|-----------|------|
| SORTED_OUTPUT | Name: sort, sorted, order | `result == sorted(result)` |
| PERMUTATION | Sort function + returns same collection type | `sorted(result) == sorted(input)` |
| BOUNDED_OUTPUT | Name: clamp, bound, clip | `lo <= result <= hi` |
| SEARCH_RESULT | Name: search, find, lookup | `result in collection if found` |
| DETERMINISTIC | Any PURE function | `f(x) == f(x)` |
| NO_CRASH | Any PURE function | `f(x)` doesn't raise |
| IDEMPOTENT | Name: normalize, clean, strip, flatten, format | `f(f(x)) == f(x)` |
| COMMUTATIVE | Name: add, merge, union + 2 same-type params | `f(a,b) == f(b,a)` |
| INVERSE_PAIR | Name pairs: encode/decode, serialize/deserialize, to_X/from_X | `g(f(x)) == x` |
| LENGTH_PRESERVED | Name: map, transform, double + list→list | `len(f(x)) == len(x)` |
| KEYS_PRESERVED | Name: transform, update, modify + dict→dict | `keys(f(d)) == keys(d)` |
| NO_DUPLICATES | Name: unique, distinct, dedup | `len(f(x)) == len(set(f(x)))` |

INVERSE_PAIR requires `extract_cross_function()` which sees all functions in a file.

## Critical Gotchas (Learned from Past Bugs)

### 1. ALWAYS use `uv run` for subprocess commands
The system Python (`C:\Python313\python.exe`) does NOT have project dependencies installed. The venv Python (`D:\Forge\.venv\Scripts\python.exe`) does. `sys.executable` inside `uv run` points to the venv, but outside it points to system Python.

**Wrong:** `python -m pytest ...`
**Right:** `uv run python -m pytest ...`

The orchestrator uses `sys.executable` to spawn subprocess pytest — this works correctly ONLY when the parent process is the venv Python (i.e., when run via `uv run`).

### 2. Hypothesis test templates use `.format()` — escape braces
The templates in `orchestrator.py` are Python code strings rendered via `.format(module=..., fn=...)`. Literal braces in the generated code (dict literals, f-string braces) MUST be doubled: `{{` and `}}`. Single `{module}` and `{fn}` are format placeholders. INVERSE_PAIR template also uses `{inverse}`.

### 3. Temp test file prefix must be `test_forge_`
Hypothesis test files are written to temp files and run with pytest. The prefix MUST start with `test_` (pytest's collection pattern). Previous bug: used `forge_test_` prefix which pytest ignored.

### 4. Subprocess pytest needs PYTHONPATH and clean addopts
The orchestrator sets `PYTHONPATH` to the project root so imports resolve. It also passes `--override-ini=addopts=` to avoid inheriting the parent pytest's configuration (which could break subprocess collection).

### 5. Purity analysis: strip strings/comments before scanning for globals
The regex that detects module-level variable references (ALL_CAPS patterns) will false-positive on English words in docstrings like "Add", "Return". The body text must be cleaned with `re.sub(r'"""[\s\S]*?"""|...', '', body)` BEFORE scanning.

### 6. Purity analysis global detection pattern
Use `[A-Z][A-Z0-9_]+|[A-Z]\d+|[a-z]\d+` — matches ALL_CAPS constants and short variable+digit patterns (W1, b2) common in ML code. Do NOT use `[A-Z]\w*` which matches English words.

### 7. Numpy type detection is annotation + heuristic
`forge/verifier/numpy_detect.py` checks: (1) annotation matches np.ndarray/NDArray etc., (2) fallback: no annotation + numpy imported + numpy ops in body. Both paths are needed because LLM-generated code is inconsistent about type annotations.

### 8. Numpy array comparison needs `assert_array_equal`
In the DETERMINISTIC template, `r1 == r2` returns an array for numpy, not a bool. Must use `numpy.testing.assert_array_equal(r1, r2)` when result is ndarray.

### 9. LLM fixer requires both `anthropic` package AND `ANTHROPIC_API_KEY`
`LLMFixer.available` checks both. If either is missing, LLM fixes are silently skipped. The `anthropic` package is an optional dependency: `pip install forge[llm]`.

### 10. Patches are gated per rule-group by a *diagnostic diff*, not whole-file cleanliness
`PatchApplicator` groups a file's writable patches **by `rule_id`**, applies each group bottom-up, then accepts it unless it **introduces a new mypy/ruff diagnostic** versus the pre-group state (`GateRunner.diagnostics()` → `DiagnosticSet.introduced_over()`). Rationale:
- **Diff, not absolute:** the old `all_passed()` rejected a valid fix whenever the file had *any* unrelated pre-existing lint/type issue — so fixes almost never applied on real code. The gate's job is "did this patch break anything," not "is the file perfect."
- **Per rule-group:** a rule's interdependent patches (R006's secret rewrite + its `import os`) are validated together; independent rules don't block each other. E.g. on a bug-riddled file R006 removes all secrets even though R003's guard reworded a pre-existing mypy error and rolled back.
- **Line-shift robust:** `Diagnostic` identity is `(tool, code, message)` with line/column dropped, compared as a multiset (catches fix-one-break-one).
- **Inconclusive = rollback:** if mypy/ruff fails to *run* (timeout/missing), `DiagnosticSet.inconclusive` is set and the group rolls back (don't silently accept). `GateRunner.run()`/`GateResult` are unchanged and still used by `pipeline.py` for the report summary.

### 11. R007 (missing return) uses ast control-flow analysis
R007 flags a value-returning function (not annotated `-> None`) only when `_ast_utils.block_terminates(func.body)` is False — i.e. some path can fall through to implicit None. `block_terminates` treats `return`/`raise`, `if`/`else` where all branches terminate, `try`/`except`/`finally`, and `while True` (no break) as terminal. Do NOT reintroduce the old line-by-line state machine.

### 12. Rule modules follow a strict interface
Each rule in `forge/fixers/rules/` must export `detect(source: str, file_path: str) -> list[Patch]`. Register new rules in `forge/fixers/rule_engine.py` by importing and adding to the `RULES` list. Detect-only rules set `auto_fixable=False` on every Patch they emit.

### 13. Rules R003–R008 parse via stdlib `ast` (see `_ast_utils.py`)
These rules use Python's `ast`, NOT regex line-scanning. `_ast_utils.parse()` returns `None` on `SyntaxError`, so a rule degrades to "no findings" rather than crashing. Never reintroduce regex scanning of raw source for these rules — that was the source of false positives on `/` and `%` inside strings/comments, `obj.eval()` method calls, `async def`, nested functions, and multiline signatures (the same class of bug as gotcha #5). `_ast_utils` provides `iter_functions`, `walk_local` (no nested-scope descent), `is_optional_annotation`, `is_docstring`, and `block_terminates`.

## Test Structure

```
tests/
├── conftest.py                    # fixtures_dir fixture
├── fixtures/python/
│   ├── pure_functions.py          # add, merge_sort, clamp, fibonacci
│   ├── impure_functions.py        # I/O, global state, side effects
│   ├── mixed_file.py              # mix of pure/impure
│   ├── fixable_code.py            # mutable defaults, bare excepts
│   ├── numpy_functions.py         # lrelu, sigmoid, normalize
│   ├── buggy_code.py              # intentional bugs for R003-R008
│   └── property_functions.py      # idempotent, commutative, inverse, etc.
├── unit/                          # 50+ unit tests
│   ├── test_verifier.py           # includes numpy + new property templates
│   ├── test_pipeline.py           # includes numpy e2e test
│   ├── test_intent.py             # includes 7 new property detection tests
│   ├── test_llm_fixer.py          # mocked API tests
│   ├── test_rules_none_check.py   # R003 tests
│   ├── test_rules_division.py     # R004 tests
│   ├── test_rules_unused_var.py   # R005 tests
│   ├── test_rules_secrets.py      # R006 tests
│   ├── test_rules_missing_return.py # R007 tests
│   ├── test_rules_eval.py         # R008 tests
│   ├── test_ast_utils.py          # shared ast helpers (R003-R008 foundation)
│   ├── test_applicator_honesty.py # detect-only / no-op patch reporting
│   └── ...
└── e2e/
    └── test_cli.py                # CLI integration tests
```

**190 tests total.** Pipeline/verifier tests are slow (full suite ~16 min) due to Hypothesis property testing in subprocesses.

## Configuration

### forge.toml
```toml
[forge]
version = "0.1.0"

[verify]
max_examples = 500
timeout_seconds = 60

[llm]
model = "claude-sonnet-4-6"
max_attempts = 3
enabled = true
```

### pyproject.toml
- Runtime deps: click, tree-sitter, tree-sitter-python
- Optional deps: `[llm]` = anthropic
- Dev deps: pytest, hypothesis, mypy, ruff, numpy

## Fix Rules

| Rule ID | Description | Confidence | Kind |
|---------|-------------|------------|------|
| FORGE-R001 | Mutable default arguments → None sentinel | 0.95 | CORRECTNESS |
| FORGE-R002 | Bare `except:` → `except Exception:` | 0.95 | CORRECTNESS |
| FORGE-R003 | Missing None check on Optional params (skips `= None` defaults) | 0.80 | CORRECTNESS |
| FORGE-R004 | Unguarded division (divisor may be zero) — *detect-only* | 0.70 | CORRECTNESS |
| FORGE-R005 | Unused variable (assigned, never read) — *detect-only* | 0.60 | STYLE |
| FORGE-R006 | Hardcoded secret → `os.environ["VAR"]` (+ inserts `import os`) | 0.85 | SECURITY |
| FORGE-R007 | Missing return in branch (implicit None) — *detect-only* | 0.70 | CORRECTNESS |
| FORGE-R008 | Unsafe eval/exec on non-literal input — *detect-only* | 0.90 | SECURITY |
| LLM-* | LLM-assisted fixes for failed verifications | 0.70 | varies |

**Detect-only rules** (R004, R005, R007, R008) set `Patch.auto_fixable=False`: there is
no safe automatic choice for what a function should return or whether deleting an
assignment drops a side effect. The applicator never writes them — it reports them
under "Findings — Manual Review" rather than claiming they were applied. R003/R006
are auto-fixable (`auto_fixable=True`).

### Confidence Tiers
- 0.85-0.95: Definite bugs or security issues (R001, R002, R006, R008)
- 0.7-0.8: Likely bugs with some ambiguity (R003, R004, R007)
- 0.6: Possible issues requiring human judgment (R005)
- 0.7: LLM-proposed fixes (always safety-gated)

## Conventions

- All modules use `from __future__ import annotations`
- Dataclasses for data structures (not NamedTuple or attrs)
- Click for CLI
- Tests use pytest fixtures, not unittest.TestCase
- Commit messages: `feat:`, `fix:`, `test:`, `chore:`, `docs:` prefixes
- Version in both `pyproject.toml` and `forge/__init__.py` — keep in sync
- Each fix rule gets its own file in `forge/fixers/rules/` + its own test file
