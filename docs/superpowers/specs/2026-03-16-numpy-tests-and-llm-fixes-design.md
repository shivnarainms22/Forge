# Forge v0.3 — Numpy-Aware Tests & LLM-Assisted Fixes

## Overview

Two features that make Forge useful on real-world ML code:

1. **Numpy-aware test generation** — Hypothesis generates `numpy.ndarray` inputs for functions that expect them
2. **LLM-assisted fixes** — Claude proposes fixes for bugs that rule-based fixers can't handle

## Feature 1: Numpy-Aware Test Generation

### Detection

When to generate arrays instead of scalars for a parameter:

1. **Type annotation match** — param annotated as `np.ndarray`, `numpy.ndarray`, `NDArray`, or `npt.NDArray`
2. **Heuristic fallback** — file imports numpy AND function body uses numpy ops (`np.`, `numpy.`) AND param has no type annotation

### Strategy

- Use `hypothesis.extra.numpy` (`arrays` strategy) — Hypothesis has built-in numpy support
- Generate `float64` arrays
- Shapes: `(n,)` and `(n, m)` where n, m in [1, 50]
- Values: finite floats in [-100, 100] (no NaN/inf)

### Integration

- Extend `_strategy_for_annotation()` in DETERMINISTIC and NO_CRASH test templates
- New module `forge/verifier/numpy_detect.py` for detection logic
- Generated test code imports `hypothesis.extra.numpy as hnp` when needed

## Feature 2: LLM-Assisted Fixes

### Architecture

```
Pipeline: parse -> UIR -> intent -> verify -> rule-fix -> LLM-fix -> report
                                                           |
                                              only for failed verifications
                                              only if API key is set
```

### Iterative Fix Flow (max 3 attempts)

1. **Attempt 1 (minimal context):** Function source + failing property name + counterexample/error. Ask Claude to return only the fixed function.
2. **Attempt 2 (rich context):** Add imports, related functions, full test output.
3. **Attempt 3 (rich + error feedback):** Include gate failure messages from attempt 2.

### Prompt Design

- Structured system prompt establishing Forge's role
- User message with function and failure details
- Response: just the corrected function in a ```python``` code fence
- No explanation requested — makes parsing reliable

### Safety

Every LLM-proposed fix goes through the existing gate pipeline:

1. Apply patch to snapshot
2. Run mypy + ruff
3. Re-run the failing property test
4. All pass -> keep. Any fail -> rollback, try next attempt or give up.

### Graceful Degradation

- No API key = skip LLM fixes silently
- Report notes "LLM fixes unavailable (no API key)" when skipped
- `--no-llm` CLI flag to disable even when key is present

### New Components

- `forge/fixers/llm_fixer.py` — LLMFixer class: builds prompts, calls API, parses response, returns Patch
- `forge/fixers/prompt.py` — prompt templates (system + user message builders)

### Configuration (forge.toml)

```toml
[llm]
model = "claude-sonnet-4-6"
max_attempts = 3
enabled = true
```

### Dependencies

- `anthropic` SDK as optional dependency: `pip install forge[llm]`
- Core tool works without it

## CLI Changes

- `--no-llm` flag on `forge verify`
- Report distinguishes fix source: "Rule: FORGE-R001" vs "LLM: fixed failing DETERMINISTIC property"

## Config Changes

- `forge/config.py` — add `[llm]` section parsing
- `forge.toml` default template updated with `[llm]` section

## Version

0.2.0 -> 0.3.0

## Patch Metadata

LLM-generated patches:
- `strategy = FixStrategy.LLM_ASSISTED`
- `confidence = 0.7` (lower than rule-based 0.95)
