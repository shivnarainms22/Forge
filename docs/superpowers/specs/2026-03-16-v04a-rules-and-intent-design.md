# Forge v0.4a — More Fix Rules & Smarter Intent Extraction

## Overview

Two features that strengthen Forge's deterministic (non-LLM) verification path:

1. **6 new fix rules (R003-R008)** — catch common LLM-generated bugs and security issues
2. **6 new property kinds** — infer more testable properties from function signatures and names

## Feature 1: Fix Rules

All rules follow the existing `detect(source: str, file_path: str) -> list[Patch]` pattern. Each is a standalone file in `forge/fixers/rules/`.

### FORGE-R003: Missing None Check
- **Detection:** Parameter has `Optional[X]` or `X | None` annotation, but function body uses it without `if x is None` guard
- **Fix:** Add `if param is None: raise ValueError("param must not be None")` at function start
- **Confidence:** 0.8

### FORGE-R004: Unguarded Division
- **Detection:** `x / y` or `x // y` or `x % y` where divisor variable isn't guarded by a zero check (`if y == 0`, `if y != 0`, `if y:`) in surrounding context
- **Fix:** Wrap in `if divisor == 0: raise ZeroDivisionError(...)`
- **Confidence:** 0.7

### FORGE-R005: Unused Variable
- **Detection:** Assignment `x = ...` where `x` is never referenced again in scope. Ignores `_` prefixed names.
- **Fix:** Remove the assignment. Keep the RHS if it could have side effects (function calls).
- **Confidence:** 0.6

### FORGE-R006: Hardcoded Secret
- **Detection:** String literals matching: long hex strings (32+ chars), base64 blobs (20+ chars), assignments to variables named `password`, `secret`, `api_key`, `token`, `auth`, patterns like `Bearer ...`, `sk-...`, `pk-...`
- **Fix:** Replace with `os.environ.get("VARIABLE_NAME")` placeholder + warning comment
- **Confidence:** 0.85

### FORGE-R007: Missing Return in Branch
- **Detection:** `if` block contains `return` but corresponding `else`/elif block doesn't (or vice versa), causing function to implicitly return None
- **Fix:** Add explicit `return None` at the fall-through point (flags as likely bug)
- **Confidence:** 0.7

### FORGE-R008: Unsafe eval/exec
- **Detection:** `eval()` or `exec()` called on anything that isn't a string literal
- **Fix:** Flag with warning comment. Cannot auto-fix safely.
- **Confidence:** 0.9

### Confidence Tiers
- 0.85-0.95: Definite bugs or security issues (secrets, eval, existing R001/R002)
- 0.7-0.8: Likely bugs with some ambiguity (None checks, division, missing return)
- 0.6: Possible issues (unused variables)

## Feature 2: Smarter Intent Extraction

### New Property Kinds

Added to `PropertyKind` enum with corresponding Hypothesis test templates.

#### IDEMPOTENT
- **Detection:** Name contains: normalize, clean, strip, flatten, deduplicate, dedupe, format, canonicalize, simplify, compact
- **Test:** `f(f(x)) == f(x)`

#### COMMUTATIVE
- **Detection:** Name contains: add, merge, combine, union, intersect, max, min, gcd, lcm — AND has exactly 2 parameters of the same type
- **Test:** `f(a, b) == f(b, a)`

#### INVERSE_PAIR
- **Detection:** Name pairs in the same file: encode/decode, serialize/deserialize, compress/decompress, encrypt/decrypt, to_X/from_X, pack/unpack, marshal/unmarshal
- **Test:** `g(f(x)) == x` (round-trip)
- **Special:** Requires `extract_cross_function(functions: list[UIRFunction])` method that sees all functions in a file

#### LENGTH_PRESERVED
- **Detection:** Name contains: map, transform, replace, translate, swap — AND input/output are both list types
- **Test:** `len(f(x)) == len(x)`

#### KEYS_PRESERVED
- **Detection:** Function takes and returns dict type, name suggests transformation (transform, update, modify, map_values, convert)
- **Test:** `set(f(d).keys()) == set(d.keys())`

#### NO_DUPLICATES
- **Detection:** Name contains: unique, distinct, deduplicate, dedup
- **Test:** `len(f(x)) == len(set(f(x)))`

### Integration Changes

- `IntentExtractor.extract()` — add detection for IDEMPOTENT, COMMUTATIVE, LENGTH_PRESERVED, KEYS_PRESERVED, NO_DUPLICATES
- `IntentExtractor.extract_cross_function(functions)` — new method for INVERSE_PAIR detection
- `Pipeline._run_file()` — call `extract_cross_function()` after extracting per-function properties
- `Verifier` — add 6 new test templates to `TEST_TEMPLATES`

## Testing

### Fixtures
- `tests/fixtures/python/buggy_code.py` — intentionally buggy code triggering R003-R008
- `tests/fixtures/python/property_functions.py` — idempotent, commutative, inverse pair, length-preserving, key-preserving, dedup functions

### Test Files
- `tests/unit/test_rules_none_check.py` — R003
- `tests/unit/test_rules_division.py` — R004
- `tests/unit/test_rules_unused_var.py` — R005
- `tests/unit/test_rules_secrets.py` — R006
- `tests/unit/test_rules_missing_return.py` — R007
- `tests/unit/test_rules_eval.py` — R008
- `tests/unit/test_intent.py` — extended with new property detection tests
- `tests/unit/test_verifier.py` — extended with new template generation + execution tests

## Version

0.3.0 -> 0.4.0

## No New Dependencies

All rules and properties use regex and pattern matching already available in the codebase.
