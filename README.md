# Forge

**Verify and harden LLM-generated Python code.**

Forge analyzes Python functions, infers what they're *supposed* to do, generates
property-based tests to check it, and applies safe, deterministic fixes for
common bugs and security issues — rolling back any change that would break the
code.

- **Property-based verification** with [Hypothesis](https://hypothesis.readthedocs.io/) — infers testable properties (sorted output, idempotence, inverse pairs, …) from signatures, names, and docstrings.
- **Purity analysis** — classifies functions as pure / read-only / side-effecting to decide which properties are safe to test.
- **8 deterministic fix rules** — mutable defaults, bare `except`, missing `None` checks, unguarded division, unused variables, hardcoded secrets, missing returns, unsafe `eval`/`exec`.
- **Optional LLM-assisted fixes** ([Claude](https://www.anthropic.com/)) for failures the rules can't repair.
- **A diagnostic-diff safety gate** — a fix is applied only if it introduces *no new* mypy/ruff diagnostics, so valid fixes land even on imperfect files and nothing that breaks code is ever written.

> Status: early (v0.4.2), Python ≥ 3.13.

## Installation

Forge uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/shivnarainms22/forge.git
cd forge
uv sync                 # install dependencies
uv sync --extra llm     # optional: include the Claude-based fixer
```

## Usage

```bash
# Verify a file: parse → infer properties → property-test → report
uv run forge verify path/to/file.py

# Show proposed fixes as a diff without touching anything
uv run forge diff path/to/file.py

# Apply fixes (each gated by the safety check; unsafe ones are flagged, not applied)
uv run forge verify path/to/file.py --accept

# Skip the LLM fixer (rule-based fixes only)
uv run forge verify path/to/file.py --no-llm

# Create a forge.toml in the current directory
uv run forge init
```

To use LLM-assisted fixes, install the `llm` extra and set `ANTHROPIC_API_KEY`.

## How it works

```
parse → UIR → intent → cross-function intent → verify → rule-fix → LLM-fix → report
```

1. **Parse** — tree-sitter extracts functions from the file.
2. **UIR** — convert to a Universal Intermediate Representation with purity analysis.
3. **Intent** — infer testable properties from signatures, names, and docstrings.
4. **Cross-function intent** — detect inverse pairs across functions (e.g. `encode`/`decode`).
5. **Verify** — generate and run Hypothesis property tests in a subprocess.
6. **Rule-fix** — apply deterministic pattern-based fixes (R001–R008).
7. **LLM-fix** — optionally ask Claude to repair remaining failures.
8. **Report** — a Markdown summary with per-function results, applied fixes, and manual-review findings.

## Fix rules

| Rule | Description | Confidence | Auto-fix |
|------|-------------|:---------:|:--------:|
| R001 | Mutable default argument → `None` sentinel | 0.95 | ✅ |
| R002 | Bare `except:` → `except Exception:` | 0.95 | ✅ |
| R003 | Missing `None` check on Optional parameter | 0.80 | ✅ |
| R004 | Unguarded division (divisor may be zero) | 0.70 | flag |
| R005 | Unused variable | 0.60 | flag |
| R006 | Hardcoded secret → `os.environ[...]` (+ inserts `import os`) | 0.85 | ✅ |
| R007 | Missing return in branch (implicit `None`) | 0.70 | flag |
| R008 | Unsafe `eval`/`exec` on non-literal input | 0.90 | flag |

Rules R003–R008 are implemented on Python's `ast` (not regex), so strings,
comments, `async def`, nested functions, and method calls are handled correctly.
"flag" rules detect issues that can't be auto-fixed safely (there's no single
correct return value, and deleting an assignment could drop a side effect) — they
are reported for manual review rather than applied.

## Inferred properties

Forge infers up to 12 property kinds, including: deterministic output, no-crash,
sorted output, permutation, bounded output, search-result membership,
idempotence, commutativity, inverse pairs, length preservation, key preservation,
and no-duplicates.

## The safety gate

Every applied fix passes a safety gate before it's kept:

- Forge records the mypy + ruff diagnostics **before** a fix and **after**, and
  accepts the fix only if it introduces **no new** diagnostic. Diagnostics are
  compared by identity (tool, code, message) independent of line numbers, so a
  valid fix lands even when the file already has unrelated lint/type issues.
- Fixes are grouped **by rule**, so a rule's interdependent edits (e.g. a secret
  rewrite plus the `import os` it needs) are validated together, while
  independent rules don't block one another.
- If mypy or ruff fails to run, the result is treated as inconclusive and the
  change is rolled back.

## Configuration

`forge.toml`:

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

## Development

```bash
uv run python -m pytest -v          # run the test suite
uv run ruff check forge tests       # lint
uv run mypy forge                   # type-check
```

Property-based and pipeline tests run Hypothesis in subprocesses and are slow;
the full suite takes several minutes.
