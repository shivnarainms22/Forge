# Forge v0.4a — Fix Rules & Smarter Intent Extraction

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add 6 new fix rules (R003-R008) for common LLM-generated bugs and 6 new property kinds for smarter intent extraction, strengthening Forge's deterministic verification path.

**Architecture:** Each fix rule is a standalone module in `forge/fixers/rules/` with a `detect(source, file_path) -> list[Patch]` function, registered in `rule_engine.py`. Each property kind gets a detection method in `IntentExtractor` and a Hypothesis test template in `orchestrator.py`. INVERSE_PAIR requires a new `extract_cross_function()` method.

**Tech Stack:** regex pattern matching, existing Patch/FormalProperty/UIRFunction data models, Hypothesis test templates

---

## File Structure

**New rule files (one per rule):**
- `forge/fixers/rules/none_check.py` — R003
- `forge/fixers/rules/division_guard.py` — R004
- `forge/fixers/rules/unused_var.py` — R005
- `forge/fixers/rules/hardcoded_secret.py` — R006
- `forge/fixers/rules/missing_return.py` — R007
- `forge/fixers/rules/unsafe_eval.py` — R008

**Modified:**
- `forge/fixers/rule_engine.py` — register all 6 new rules
- `forge/intent/property.py` — add 5 new PropertyKind values (LENGTH_PRESERVED already exists, add COMMUTATIVE, INVERSE_PAIR, KEYS_PRESERVED, NO_DUPLICATES)
- `forge/intent/extractor.py` — add detection for all 6 new properties + `extract_cross_function()`
- `forge/verifier/orchestrator.py` — add 6 new test templates
- `forge/pipeline.py` — call `extract_cross_function()` for INVERSE_PAIR
- `pyproject.toml` — bump version
- `forge/__init__.py` — bump version
- `tests/e2e/test_cli.py` — update version assertion

**New test files:**
- `tests/unit/test_rules_none_check.py`
- `tests/unit/test_rules_division.py`
- `tests/unit/test_rules_unused_var.py`
- `tests/unit/test_rules_secrets.py`
- `tests/unit/test_rules_missing_return.py`
- `tests/unit/test_rules_eval.py`

**New fixtures:**
- `tests/fixtures/python/buggy_code.py` — intentionally buggy code triggering R003-R008
- `tests/fixtures/python/property_functions.py` — idempotent, commutative, inverse, length-preserving, key-preserving, dedup functions

---

## Chunk 1: Fix Rules R003-R005 + Buggy Fixture

### Task 1: Buggy code fixture

**Files:**
- Create: `tests/fixtures/python/buggy_code.py`

- [ ] **Step 1: Create fixture with bugs for all 6 rules**

```python
"""Intentionally buggy Python code for testing fix rules R003-R008."""

import os


def fetch_user(user_id: int | None) -> str:
    """R003: Missing None check — user_id could be None."""
    return f"user_{user_id.strip()}"


def average(total: float, count: int) -> float:
    """R004: Unguarded division — count could be zero."""
    return total / count


def process_data(items: list[int]) -> list[int]:
    """R005: Unused variable — temp is assigned but never used."""
    temp = len(items)
    result = [x * 2 for x in items]
    return result


API_KEY = "sk-proj-abc123def456ghi789jkl012mno345pqr678"


def connect(url: str) -> None:
    """R006: Hardcoded secret — API key in variable."""
    password = "super_secret_password_12345"
    token = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"
    print(f"Connecting to {url}")


def classify(value: int) -> str:
    """R007: Missing return in branch — else branch has no return."""
    if value > 0:
        return "positive"
    elif value < 0:
        return "negative"


def run_user_code(code_str: str) -> None:
    """R008: Unsafe eval — eval on user input."""
    result = eval(code_str)
    print(result)


def safe_eval_example() -> int:
    """R008 negative case — eval on a string literal is safe."""
    return eval("1 + 2")
```

- [ ] **Step 2: Commit**

```bash
git add tests/fixtures/python/buggy_code.py
git commit -m "test: add buggy code fixture for rules R003-R008"
```

### Task 2: R003 — Missing None Check

**Files:**
- Create: `forge/fixers/rules/none_check.py`
- Create: `tests/unit/test_rules_none_check.py`

- [ ] **Step 1: Write failing tests**

```python
from forge.fixers.rules import none_check


def test_detects_optional_param_without_guard():
    source = '''def fetch(user_id: int | None) -> str:
    return f"user_{user_id.strip()}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 1
    assert "if user_id is None:" in patches[0].new_code
    assert patches[0].confidence == 0.8


def test_detects_optional_syntax():
    source = '''from typing import Optional
def process(data: Optional[str]) -> str:
    return data.upper()
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_already_guarded():
    source = '''def fetch(user_id: int | None) -> str:
    if user_id is None:
        return "unknown"
    return f"user_{user_id}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_non_optional():
    source = '''def fetch(user_id: int) -> str:
    return f"user_{user_id}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_rules_none_check.py -v`
Expected: FAIL with ImportError

- [ ] **Step 3: Implement R003**

```python
"""Fix missing None checks on Optional parameters."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R003-none-check"
DESCRIPTION = "Missing None check on Optional parameter"

# Match "param: X | None" or "param: Optional[X]" in function signatures
OPTIONAL_UNION_RE = re.compile(r"(\w+)\s*:\s*[^,=]+\|\s*None")
OPTIONAL_TYPING_RE = re.compile(r"(\w+)\s*:\s*Optional\[")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find Optional params used without None guards."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped.startswith("def "):
            continue

        # Find optional params in this function signature
        optional_params = set()
        for m in OPTIONAL_UNION_RE.finditer(line):
            optional_params.add(m.group(1))
        for m in OPTIONAL_TYPING_RE.finditer(line):
            optional_params.add(m.group(1))

        if not optional_params:
            continue

        # Find function body extent
        body_indent = ""
        body_start = i + 1
        body_end = len(lines)
        for j in range(i + 1, len(lines)):
            line_j = lines[j]
            if not line_j.strip():
                continue
            indent = len(line_j) - len(line_j.lstrip())
            if not body_indent:
                body_indent = line_j[:indent]
                body_start = j
            elif indent == 0 and line_j.strip():
                body_end = j
                break

        body_text = "".join(lines[body_start:body_end])

        # Check each optional param
        for param in optional_params:
            # Skip if already guarded
            if re.search(rf"\bif\b.*\b{param}\b\s+is\s+None\b", body_text):
                continue
            if re.search(rf"\bif\b.*\b{param}\b\s+is\s+not\s+None\b", body_text):
                continue

            # Find where to insert guard (after def line + docstring)
            insert_at = body_start
            for j in range(i + 1, min(i + 10, len(lines))):
                line_j = lines[j].strip()
                if line_j.startswith('"""') or line_j.startswith("'''"):
                    if line_j.count('"""') >= 2 or line_j.count("'''") >= 2:
                        insert_at = j + 1
                        break
                    quote = line_j[:3]
                    for k in range(j + 1, min(j + 20, len(lines))):
                        if quote in lines[k]:
                            insert_at = k + 1
                            break
                    break
                elif line_j:
                    insert_at = j
                    break

            if not body_indent:
                body_indent = "    "

            guard = f'{body_indent}if {param} is None:\n{body_indent}    raise ValueError("{param} must not be None")\n'

            # Build patch: insert guard at insert_at
            old_code = lines[insert_at] if insert_at < len(lines) else ""
            new_code = guard + old_code

            patches.append(Patch(
                file=file_path,
                line_start=insert_at + 1,
                line_end=insert_at + 1,
                old_code=old_code.rstrip("\n"),
                new_code=new_code.rstrip("\n"),
                rule_id=RULE_ID,
                description=f"{DESCRIPTION}: {param}",
                kind=PatchKind.CORRECTNESS,
                confidence=0.8,
            ))

    return patches
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_rules_none_check.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/rules/none_check.py tests/unit/test_rules_none_check.py
git commit -m "feat: add R003 — missing None check on Optional params"
```

### Task 3: R004 — Unguarded Division

**Files:**
- Create: `forge/fixers/rules/division_guard.py`
- Create: `tests/unit/test_rules_division.py`

- [ ] **Step 1: Write failing tests**

```python
from forge.fixers.rules import division_guard


def test_detects_unguarded_division():
    source = '''def average(total: float, count: int) -> float:
    return total / count
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.7
    assert "count" in patches[0].description or "zero" in patches[0].description.lower()


def test_detects_floor_division():
    source = '''def split(total: int, parts: int) -> int:
    return total // parts
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 1


def test_detects_modulo():
    source = '''def remainder(a: int, b: int) -> int:
    return a % b
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_guarded_division():
    source = '''def average(total: float, count: int) -> float:
    if count == 0:
        return 0.0
    return total / count
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_literal_divisor():
    source = '''def half(x: int) -> float:
    return x / 2
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_rules_division.py -v`
Expected: FAIL

- [ ] **Step 3: Implement R004**

```python
"""Fix unguarded division — detect x / y where y might be zero."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R004-division-guard"
DESCRIPTION = "Unguarded division — divisor may be zero"

# Match division operations: x / y, x // y, x % y
# Capture the divisor (group 2). Skip literal numbers as divisors.
DIVISION_RE = re.compile(r"(\w[\w.]*)\s*(//?|%)\s*(\w+)")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find unguarded divisions and propose zero-check guards."""
    patches = []
    lines = source.splitlines(keepends=True)

    # Track which functions have which guards
    in_function = False
    func_start = 0
    func_lines: list[str] = []

    for i, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith("def "):
            if in_function and func_lines:
                _check_function(func_lines, func_start, file_path, patches)
            in_function = True
            func_start = i
            func_lines = [line]
        elif in_function:
            # Check if we've left the function (non-indented non-empty line)
            if stripped and not line[0].isspace() and not stripped.startswith("def "):
                _check_function(func_lines, func_start, file_path, patches)
                in_function = False
                func_lines = []
            else:
                func_lines.append(line)

    # Handle last function
    if in_function and func_lines:
        _check_function(func_lines, func_start, file_path, patches)

    return patches


def _check_function(func_lines: list[str], func_start: int, file_path: str, patches: list[Patch]):
    """Check a function's lines for unguarded divisions."""
    func_text = "".join(func_lines)

    for j, line in enumerate(func_lines):
        for m in DIVISION_RE.finditer(line):
            divisor = m.group(3)

            # Skip literal numbers
            if divisor.isdigit() or divisor.replace(".", "", 1).isdigit():
                continue

            # Check if divisor is guarded anywhere in the function
            if _is_guarded(divisor, func_text):
                continue

            line_num = func_start + j + 1
            patches.append(Patch(
                file=file_path,
                line_start=line_num,
                line_end=line_num,
                old_code=line.rstrip("\n"),
                new_code=line.rstrip("\n"),  # We flag, not auto-fix complex cases
                rule_id=RULE_ID,
                description=f"{DESCRIPTION}: {divisor}",
                kind=PatchKind.CORRECTNESS,
                confidence=0.7,
            ))


def _is_guarded(divisor: str, func_text: str) -> bool:
    """Check if divisor has a zero-guard in the function."""
    guards = [
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*==\s*0",
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*!=\s*0",
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*>\s*0",
        rf"\bif\b.*\bnot\b.*\b{re.escape(divisor)}\b",
        rf"\bif\b.*\b{re.escape(divisor)}\b\s*:",
    ]
    return any(re.search(g, func_text) for g in guards)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_rules_division.py -v`
Expected: All 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/rules/division_guard.py tests/unit/test_rules_division.py
git commit -m "feat: add R004 — unguarded division detection"
```

### Task 4: R005 — Unused Variable

**Files:**
- Create: `forge/fixers/rules/unused_var.py`
- Create: `tests/unit/test_rules_unused_var.py`

- [ ] **Step 1: Write failing tests**

```python
from forge.fixers.rules import unused_var


def test_detects_unused_assignment():
    source = '''def process(items):
    temp = len(items)
    result = [x * 2 for x in items]
    return result
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 1
    assert "temp" in patches[0].description
    assert patches[0].confidence == 0.6


def test_ignores_used_variable():
    source = '''def process(items):
    count = len(items)
    return count * 2
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_underscore_prefix():
    source = '''def process(items):
    _ignored = len(items)
    return items
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_augmented_assignment():
    source = '''def process(items):
    total = 0
    for x in items:
        total += x
    return total
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_rules_unused_var.py -v`
Expected: FAIL

- [ ] **Step 3: Implement R005**

```python
"""Fix unused variables — detect assignments where the variable is never read."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R005-unused-var"
DESCRIPTION = "Unused variable"

# Match simple assignments: name = expr (not augmented like +=)
ASSIGN_RE = re.compile(r"^(\s+)(\w+)\s*=(?!=)\s*(.+)$")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find variables that are assigned but never used."""
    patches = []
    lines = source.splitlines(keepends=True)

    # Process function by function
    func_ranges = _find_function_ranges(lines)

    for start, end in func_ranges:
        func_lines = lines[start:end]
        _check_function(func_lines, start, file_path, patches)

    return patches


def _find_function_ranges(lines: list[str]) -> list[tuple[int, int]]:
    """Find (start, end) line indices for each function."""
    ranges = []
    func_start = None

    for i, line in enumerate(lines):
        if line.lstrip().startswith("def "):
            if func_start is not None:
                ranges.append((func_start, i))
            func_start = i
        elif func_start is not None and line.strip() and not line[0].isspace():
            ranges.append((func_start, i))
            func_start = None

    if func_start is not None:
        ranges.append((func_start, len(lines)))

    return ranges


def _check_function(func_lines: list[str], offset: int, file_path: str, patches: list[Patch]):
    """Check a function for unused variables."""
    assignments: list[tuple[int, str, str]] = []  # (line_idx, name, full_line)

    for j, line in enumerate(func_lines):
        m = ASSIGN_RE.match(line.rstrip("\n"))
        if m:
            name = m.group(2)
            # Skip _ prefixed, self, cls
            if name.startswith("_") or name in ("self", "cls"):
                continue
            assignments.append((j, name, line))

    func_text = "".join(func_lines)

    for j, name, line in assignments:
        # Count occurrences of the name as a whole word in the function
        # Exclude the assignment line itself
        other_lines = func_lines[:j] + func_lines[j + 1:]
        other_text = "".join(other_lines)

        # Check if name appears as a word boundary in remaining code
        if re.search(rf"\b{re.escape(name)}\b", other_text):
            continue

        line_num = offset + j + 1
        patches.append(Patch(
            file=file_path,
            line_start=line_num,
            line_end=line_num,
            old_code=line.rstrip("\n"),
            new_code=line.rstrip("\n"),  # Flag only — removing code needs human judgment
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}: {name}",
            kind=PatchKind.STYLE,
            confidence=0.6,
        ))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_rules_unused_var.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/rules/unused_var.py tests/unit/test_rules_unused_var.py
git commit -m "feat: add R005 — unused variable detection"
```

### Task 5: Register R003-R005 in rule engine

**Files:**
- Modify: `forge/fixers/rule_engine.py`

- [ ] **Step 1: Update rule engine imports and RULES list**

Add the three new imports and register them:

```python
"""Rule engine — run all fix rules against source code."""

from __future__ import annotations

from pathlib import Path

from forge.fixers.rules import bare_except, mutable_default, none_check, division_guard, unused_var
from forge.patcher.patch import Patch

# All available rules
RULES = [
    mutable_default,
    bare_except,
    none_check,
    division_guard,
    unused_var,
]
```

- [ ] **Step 2: Run existing rule engine tests + new rule tests**

Run: `uv run python -m pytest tests/unit/test_rule_engine.py tests/unit/test_rules.py tests/unit/test_rules_none_check.py tests/unit/test_rules_division.py tests/unit/test_rules_unused_var.py -v`
Expected: All PASS

- [ ] **Step 3: Commit**

```bash
git add forge/fixers/rule_engine.py
git commit -m "feat: register R003-R005 in rule engine"
```

---

## Chunk 2: Fix Rules R006-R008

### Task 6: R006 — Hardcoded Secret

**Files:**
- Create: `forge/fixers/rules/hardcoded_secret.py`
- Create: `tests/unit/test_rules_secrets.py`

- [ ] **Step 1: Write failing tests**

```python
from forge.fixers.rules import hardcoded_secret


def test_detects_api_key_pattern():
    source = '''API_KEY = "sk-proj-abc123def456ghi789jkl012mno345pqr678"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.85
    assert "os.environ" in patches[0].new_code or "environ" in patches[0].description


def test_detects_password_variable():
    source = '''def connect():
    password = "super_secret_password_12345"
    return password
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 1


def test_detects_github_token():
    source = '''TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_short_strings():
    source = '''name = "hello"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_non_secret_variables():
    source = '''description = "This is a long description that happens to be over thirty characters"
'''
    patches = hardcoded_secret.detect(source, "test.py")
    assert len(patches) == 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_rules_secrets.py -v`
Expected: FAIL

- [ ] **Step 3: Implement R006**

```python
"""Fix hardcoded secrets — detect API keys, passwords, tokens in source code."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R006-hardcoded-secret"
DESCRIPTION = "Hardcoded secret — use environment variable instead"

# Variable names that suggest secrets
SECRET_VAR_NAMES = re.compile(
    r"\b(password|passwd|secret|api_key|apikey|api_secret|token|auth_token|"
    r"access_token|private_key|secret_key)\b",
    re.IGNORECASE,
)

# String patterns that look like secrets
SECRET_PATTERNS = [
    re.compile(r"^sk-[a-zA-Z0-9\-]{20,}$"),           # OpenAI-style keys
    re.compile(r"^pk-[a-zA-Z0-9\-]{20,}$"),           # Public keys
    re.compile(r"^ghp_[a-zA-Z0-9]{30,}$"),            # GitHub tokens
    re.compile(r"^gho_[a-zA-Z0-9]{30,}$"),            # GitHub OAuth
    re.compile(r"^Bearer\s+[a-zA-Z0-9\-_.]{20,}$"),   # Bearer tokens
    re.compile(r"^[a-fA-F0-9]{32,}$"),                 # Hex strings (API keys)
]

# Match assignments like: VAR = "string" or var = 'string'
ASSIGN_STRING_RE = re.compile(r"""^(\s*)(\w+)\s*=\s*(["'])(.+?)\3\s*$""")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find hardcoded secrets and propose environment variable replacements."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        m = ASSIGN_STRING_RE.match(line.rstrip("\n"))
        if not m:
            continue

        indent = m.group(1)
        var_name = m.group(2)
        quote = m.group(3)
        value = m.group(4)

        is_secret = False

        # Check if variable name suggests a secret
        if SECRET_VAR_NAMES.search(var_name):
            is_secret = True

        # Check if value matches secret patterns
        if not is_secret:
            for pattern in SECRET_PATTERNS:
                if pattern.match(value):
                    is_secret = True
                    break

        if not is_secret:
            continue

        env_var = var_name.upper()
        new_code = f'{indent}{var_name} = os.environ.get("{env_var}")  # FORGE: was hardcoded secret'

        patches.append(Patch(
            file=file_path,
            line_start=i + 1,
            line_end=i + 1,
            old_code=line.rstrip("\n"),
            new_code=new_code,
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}: {var_name}",
            kind=PatchKind.SECURITY,
            confidence=0.85,
        ))

    return patches
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_rules_secrets.py -v`
Expected: All 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/rules/hardcoded_secret.py tests/unit/test_rules_secrets.py
git commit -m "feat: add R006 — hardcoded secret detection"
```

### Task 7: R007 — Missing Return in Branch

**Files:**
- Create: `forge/fixers/rules/missing_return.py`
- Create: `tests/unit/test_rules_missing_return.py`

- [ ] **Step 1: Write failing tests**

```python
from forge.fixers.rules import missing_return


def test_detects_missing_else_return():
    source = '''def classify(value: int) -> str:
    if value > 0:
        return "positive"
    elif value < 0:
        return "negative"
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.7


def test_ignores_complete_branches():
    source = '''def classify(value: int) -> str:
    if value > 0:
        return "positive"
    else:
        return "non-positive"
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_void_function():
    source = '''def greet(name: str) -> None:
    if name:
        print(f"Hello {name}")
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 0


def test_detects_if_return_no_else():
    source = '''def get_sign(x: int) -> str:
    if x >= 0:
        return "non-negative"
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_rules_missing_return.py -v`
Expected: FAIL

- [ ] **Step 3: Implement R007**

```python
"""Fix missing return in branch — detect if/elif with return but no else return."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R007-missing-return"
DESCRIPTION = "Missing return in branch — function may return None implicitly"


def detect(source: str, file_path: str) -> list[Patch]:
    """Find functions where some branches return but others don't."""
    patches = []
    lines = source.splitlines(keepends=True)
    func_ranges = _find_function_ranges(lines)

    for start, end in func_ranges:
        func_lines = lines[start:end]
        _check_function(func_lines, start, file_path, patches)

    return patches


def _find_function_ranges(lines: list[str]) -> list[tuple[int, int]]:
    ranges = []
    func_start = None
    for i, line in enumerate(lines):
        if line.lstrip().startswith("def "):
            if func_start is not None:
                ranges.append((func_start, i))
            func_start = i
        elif func_start is not None and line.strip() and not line[0].isspace():
            ranges.append((func_start, i))
            func_start = None
    if func_start is not None:
        ranges.append((func_start, len(lines)))
    return ranges


def _check_function(func_lines: list[str], offset: int, file_path: str, patches: list[Patch]):
    """Check if a function has branches where some return and some don't."""
    if not func_lines:
        return

    def_line = func_lines[0]

    # Skip functions with -> None return type
    if re.search(r"->\s*None\s*:", def_line):
        return

    # Check if function has any return statements at all
    body_text = "".join(func_lines[1:])
    if not re.search(r"\breturn\b", body_text):
        return

    # Simple heuristic: find if blocks with returns that don't have matching else returns
    has_if_return = False
    has_else_or_final_return = False
    last_line_is_return = False

    for line in func_lines[1:]:
        stripped = line.strip()
        if re.match(r"if\b.*:", stripped) or re.match(r"elif\b.*:", stripped):
            pass
        elif stripped.startswith("return ") or stripped == "return":
            has_if_return = True
            last_line_is_return = True
        elif stripped.startswith("else:"):
            pass
        elif stripped:
            last_line_is_return = False

    # If there are return statements but the function doesn't end with one,
    # it may fall through to implicit None
    if has_if_return and not last_line_is_return:
        last_line_idx = offset + len(func_lines) - 1
        patches.append(Patch(
            file=file_path,
            line_start=last_line_idx + 1,
            line_end=last_line_idx + 1,
            old_code=func_lines[-1].rstrip("\n") if func_lines else "",
            new_code=func_lines[-1].rstrip("\n") if func_lines else "",
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}",
            kind=PatchKind.CORRECTNESS,
            confidence=0.7,
        ))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_rules_missing_return.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/rules/missing_return.py tests/unit/test_rules_missing_return.py
git commit -m "feat: add R007 — missing return in branch detection"
```

### Task 8: R008 — Unsafe eval/exec

**Files:**
- Create: `forge/fixers/rules/unsafe_eval.py`
- Create: `tests/unit/test_rules_eval.py`

- [ ] **Step 1: Write failing tests**

```python
from forge.fixers.rules import unsafe_eval


def test_detects_eval_on_variable():
    source = '''def run(code_str: str) -> None:
    result = eval(code_str)
    print(result)
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.9


def test_detects_exec_on_variable():
    source = '''def execute(script: str) -> None:
    exec(script)
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_eval_on_literal():
    source = '''def constant() -> int:
    return eval("1 + 2")
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_eval_on_fstring_literal():
    source = '''def compute(x):
    return eval(f"{x} + 1")
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 1  # f-strings are NOT safe — they contain user input
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_rules_eval.py -v`
Expected: FAIL

- [ ] **Step 3: Implement R008**

```python
"""Fix unsafe eval/exec — detect eval() or exec() on non-literal input."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R008-unsafe-eval"
DESCRIPTION = "Unsafe eval/exec — arbitrary code execution risk"

# Match eval(...) or exec(...) calls
EVAL_EXEC_RE = re.compile(r"\b(eval|exec)\s*\((.+?)\)")

# Match string literals (safe): "...", '...', but NOT f"..." or f'...'
SAFE_LITERAL_RE = re.compile(r"""^["'][^"']*["']$""")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find eval/exec calls on non-literal arguments."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        for m in EVAL_EXEC_RE.finditer(line):
            func_name = m.group(1)
            arg = m.group(2).strip()

            # Safe: eval("literal string")
            if SAFE_LITERAL_RE.match(arg):
                continue

            # Unsafe: f-strings, variables, expressions
            patches.append(Patch(
                file=file_path,
                line_start=i + 1,
                line_end=i + 1,
                old_code=line.rstrip("\n"),
                new_code=line.rstrip("\n"),  # Flag only — cannot auto-fix
                rule_id=RULE_ID,
                description=f"{DESCRIPTION}: {func_name}()",
                kind=PatchKind.SECURITY,
                confidence=0.9,
            ))

    return patches
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_rules_eval.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/rules/unsafe_eval.py tests/unit/test_rules_eval.py
git commit -m "feat: add R008 — unsafe eval/exec detection"
```

### Task 9: Register R006-R008 in rule engine

**Files:**
- Modify: `forge/fixers/rule_engine.py`

- [ ] **Step 1: Add imports and register**

Update the import line and RULES list:

```python
from forge.fixers.rules import (
    bare_except, mutable_default, none_check, division_guard,
    unused_var, hardcoded_secret, missing_return, unsafe_eval,
)

RULES = [
    mutable_default,
    bare_except,
    none_check,
    division_guard,
    unused_var,
    hardcoded_secret,
    missing_return,
    unsafe_eval,
]
```

- [ ] **Step 2: Run all rule tests**

Run: `uv run python -m pytest tests/unit/test_rules*.py tests/unit/test_rule_engine.py -v`
Expected: All PASS

- [ ] **Step 3: Commit**

```bash
git add forge/fixers/rule_engine.py
git commit -m "feat: register R006-R008 in rule engine"
```

---

## Chunk 3: New Property Kinds & Intent Extraction

### Task 10: Add new PropertyKind values

**Files:**
- Modify: `forge/intent/property.py`

- [ ] **Step 1: Add 5 new enum values**

The `LENGTH_PRESERVED` and `IDEMPOTENT` values already exist. Add `COMMUTATIVE`, `INVERSE_PAIR`, `KEYS_PRESERVED`, `NO_DUPLICATES`:

```python
class PropertyKind(Enum):
    SORTED_OUTPUT = auto()
    PERMUTATION = auto()
    BOUNDED_OUTPUT = auto()
    SEARCH_RESULT = auto()
    DETERMINISTIC = auto()
    NO_CRASH = auto()
    LENGTH_PRESERVED = auto()
    IDEMPOTENT = auto()
    COMMUTATIVE = auto()
    INVERSE_PAIR = auto()
    KEYS_PRESERVED = auto()
    NO_DUPLICATES = auto()
```

- [ ] **Step 2: Commit**

```bash
git add forge/intent/property.py
git commit -m "feat: add COMMUTATIVE, INVERSE_PAIR, KEYS_PRESERVED, NO_DUPLICATES property kinds"
```

### Task 11: Property functions fixture

**Files:**
- Create: `tests/fixtures/python/property_functions.py`

- [ ] **Step 1: Create fixture**

```python
"""Functions with specific properties for testing intent extraction and verification."""


def normalize_text(text: str) -> str:
    """Normalize whitespace — idempotent."""
    return " ".join(text.split())


def flatten_list(xs: list[list[int]]) -> list[int]:
    """Flatten nested lists — idempotent on flat input is tricky, skip for now."""
    result = []
    for sublist in xs:
        result.extend(sublist)
    return result


def add_values(a: int, b: int) -> int:
    """Add two values — commutative."""
    return a + b


def merge_sets(a: list[int], b: list[int]) -> list[int]:
    """Merge two lists into sorted unique — commutative."""
    return sorted(set(a) | set(b))


def encode_text(text: str) -> str:
    """Simple ROT13 encode."""
    result = []
    for ch in text:
        if "a" <= ch <= "z":
            result.append(chr((ord(ch) - ord("a") + 13) % 26 + ord("a")))
        elif "A" <= ch <= "Z":
            result.append(chr((ord(ch) - ord("A") + 13) % 26 + ord("A")))
        else:
            result.append(ch)
    return "".join(result)


def decode_text(text: str) -> str:
    """Simple ROT13 decode (same as encode for ROT13)."""
    return encode_text(text)


def double_each(xs: list[int]) -> list[int]:
    """Double each element — length preserved."""
    return [x * 2 for x in xs]


def transform_values(data: dict[str, int]) -> dict[str, int]:
    """Double all values — keys preserved."""
    return {k: v * 2 for k, v in data.items()}


def unique_items(xs: list[int]) -> list[int]:
    """Remove duplicates preserving order."""
    seen = set()
    result = []
    for x in xs:
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result
```

- [ ] **Step 2: Commit**

```bash
git add tests/fixtures/python/property_functions.py
git commit -m "test: add property functions fixture for intent extraction"
```

### Task 12: Extend IntentExtractor with new property detection

**Files:**
- Modify: `forge/intent/extractor.py`
- Modify: `tests/unit/test_intent.py`

- [ ] **Step 1: Write failing tests for new properties**

Append to `tests/unit/test_intent.py`:

```python
def test_idempotent_detected():
    fn = _make_fn(
        "normalize_text",
        [UIRParam("text", UIRType(kind=TypeKind.STRING))],
        UIRType(kind=TypeKind.STRING),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.IDEMPOTENT in kinds


def test_commutative_detected():
    fn = _make_fn(
        "add_values",
        [
            UIRParam("a", UIRType(kind=TypeKind.INT)),
            UIRParam("b", UIRType(kind=TypeKind.INT)),
        ],
        UIRType(kind=TypeKind.INT),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.COMMUTATIVE in kinds


def test_commutative_not_detected_different_types():
    fn = _make_fn(
        "add_values",
        [
            UIRParam("a", UIRType(kind=TypeKind.INT)),
            UIRParam("b", UIRType(kind=TypeKind.STRING)),
        ],
        UIRType(kind=TypeKind.INT),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.COMMUTATIVE not in kinds


def test_length_preserved_detected():
    fn = _make_fn(
        "double_each",
        [UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.LENGTH_PRESERVED in kinds


def test_keys_preserved_detected():
    fn = _make_fn(
        "transform_values",
        [UIRParam("data", UIRType(kind=TypeKind.MAP))],
        UIRType(kind=TypeKind.MAP),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.KEYS_PRESERVED in kinds


def test_no_duplicates_detected():
    fn = _make_fn(
        "unique_items",
        [UIRParam("xs", UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]))],
        UIRType(kind=TypeKind.LIST, params=[UIRType(kind=TypeKind.INT)]),
    )
    extractor = IntentExtractor()
    props = extractor.extract(fn)
    kinds = [p.kind for p in props]
    assert PropertyKind.NO_DUPLICATES in kinds


def test_inverse_pair_detected():
    fn_encode = _make_fn(
        "encode_text",
        [UIRParam("text", UIRType(kind=TypeKind.STRING))],
        UIRType(kind=TypeKind.STRING),
    )
    fn_decode = _make_fn(
        "decode_text",
        [UIRParam("text", UIRType(kind=TypeKind.STRING))],
        UIRType(kind=TypeKind.STRING),
    )
    extractor = IntentExtractor()
    props = extractor.extract_cross_function([fn_encode, fn_decode])
    kinds = [p.kind for p in props]
    assert PropertyKind.INVERSE_PAIR in kinds
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_intent.py -v`
Expected: FAIL — new property kinds not detected, `extract_cross_function` doesn't exist

- [ ] **Step 3: Implement new detection methods in IntentExtractor**

Update `forge/intent/extractor.py` — add detection for all 6 new properties:

```python
"""Infer formal properties from UIR function signatures and docstrings."""

from __future__ import annotations

import re

from forge.intent.property import FormalProperty, PropertyKind
from forge.lang.uir import Purity, TypeKind, UIRFunction


# Inverse pair name mappings
INVERSE_PAIRS = {
    "encode": "decode", "decode": "encode",
    "serialize": "deserialize", "deserialize": "serialize",
    "compress": "decompress", "decompress": "compress",
    "encrypt": "decrypt", "decrypt": "encrypt",
    "pack": "unpack", "unpack": "pack",
    "marshal": "unmarshal", "unmarshal": "marshal",
}


class IntentExtractor:
    """Extract formal properties from UIR functions."""

    def extract(self, fn: UIRFunction) -> list[FormalProperty]:
        props: list[FormalProperty] = []
        name_lower = fn.name.lower()
        doc_lower = (fn.docstring or "").lower()

        if self._is_sort_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.SORTED_OUTPUT,
                description=f"{fn.name} output should be sorted",
                function_name=fn.name,
            ))
            if self._returns_same_collection_type(fn):
                props.append(FormalProperty(
                    kind=PropertyKind.PERMUTATION,
                    description=f"{fn.name} output should be a permutation of input",
                    function_name=fn.name,
                ))

        if self._is_clamp_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.BOUNDED_OUTPUT,
                description=f"{fn.name} output should be within bounds",
                function_name=fn.name,
                params=self._identify_bound_params(fn),
            ))

        if self._is_search_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.SEARCH_RESULT,
                description=f"{fn.name} result should be in collection if found",
                function_name=fn.name,
            ))

        if self._is_idempotent_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.IDEMPOTENT,
                description=f"{fn.name} should be idempotent: f(f(x)) == f(x)",
                function_name=fn.name,
            ))

        if self._is_commutative_function(name_lower, doc_lower, fn):
            props.append(FormalProperty(
                kind=PropertyKind.COMMUTATIVE,
                description=f"{fn.name} should be commutative: f(a,b) == f(b,a)",
                function_name=fn.name,
            ))

        if self._is_length_preserving(name_lower, doc_lower, fn):
            props.append(FormalProperty(
                kind=PropertyKind.LENGTH_PRESERVED,
                description=f"{fn.name} should preserve length",
                function_name=fn.name,
            ))

        if self._is_keys_preserving(name_lower, doc_lower, fn):
            props.append(FormalProperty(
                kind=PropertyKind.KEYS_PRESERVED,
                description=f"{fn.name} should preserve dict keys",
                function_name=fn.name,
            ))

        if self._is_dedup_function(name_lower, doc_lower):
            props.append(FormalProperty(
                kind=PropertyKind.NO_DUPLICATES,
                description=f"{fn.name} output should have no duplicates",
                function_name=fn.name,
            ))

        if fn.purity == Purity.PURE:
            props.append(FormalProperty(
                kind=PropertyKind.DETERMINISTIC,
                description=f"{fn.name} is pure — same input produces same output",
                function_name=fn.name,
            ))
            props.append(FormalProperty(
                kind=PropertyKind.NO_CRASH,
                description=f"{fn.name} should not raise on valid typed input",
                function_name=fn.name,
            ))

        return props

    def extract_cross_function(self, functions: list[UIRFunction]) -> list[FormalProperty]:
        """Extract properties that require seeing multiple functions (e.g., inverse pairs)."""
        props: list[FormalProperty] = []
        name_map = {fn.name.lower(): fn for fn in functions}

        for fn in functions:
            name_lower = fn.name.lower()
            # Check to_X / from_X pattern
            for prefix in ("to_", "from_"):
                if name_lower.startswith(prefix):
                    suffix = name_lower[len(prefix):]
                    inverse_prefix = "from_" if prefix == "to_" else "to_"
                    inverse_name = inverse_prefix + suffix
                    if inverse_name in name_map:
                        inverse_fn = name_map[inverse_name]
                        props.append(FormalProperty(
                            kind=PropertyKind.INVERSE_PAIR,
                            description=f"{fn.name} and {inverse_fn.name} should be inverses",
                            function_name=fn.name,
                            params={"inverse": inverse_fn.name},
                        ))

            # Check known inverse pairs
            for forward, backward in INVERSE_PAIRS.items():
                if forward in name_lower:
                    # Look for the inverse
                    for other_name, other_fn in name_map.items():
                        if backward in other_name and other_name != name_lower:
                            props.append(FormalProperty(
                                kind=PropertyKind.INVERSE_PAIR,
                                description=f"{fn.name} and {other_fn.name} should be inverses",
                                function_name=fn.name,
                                params={"inverse": other_fn.name},
                            ))
                            break

        # Deduplicate: if (A, B) and (B, A) both found, keep only one direction
        seen = set()
        deduped = []
        for p in props:
            pair_key = tuple(sorted([p.function_name, p.params.get("inverse", "")]))
            if pair_key not in seen:
                seen.add(pair_key)
                deduped.append(p)

        return deduped

    def _is_sort_function(self, name: str, doc: str) -> bool:
        sort_words = {"sort", "sorted", "order", "arrange"}
        return any(w in name for w in sort_words) or any(w in doc for w in sort_words)

    def _is_clamp_function(self, name: str, doc: str) -> bool:
        clamp_words = {"clamp", "bound", "constrain", "limit", "clip"}
        if any(w in name for w in clamp_words):
            return True
        return bool(re.search(r"\bbetween\b", doc))

    def _is_search_function(self, name: str, doc: str) -> bool:
        search_words = {"search", "find", "lookup", "locate", "index_of"}
        return any(w in name for w in search_words)

    def _is_idempotent_function(self, name: str, doc: str) -> bool:
        idem_words = {"normalize", "clean", "strip", "flatten", "deduplicate", "dedupe",
                      "format", "canonicalize", "simplify", "compact"}
        return any(w in name for w in idem_words) or any(w in doc for w in idem_words)

    def _is_commutative_function(self, name: str, doc: str, fn: UIRFunction) -> bool:
        comm_words = {"add", "merge", "combine", "union", "intersect", "max", "min", "gcd", "lcm"}
        if not any(w in name for w in comm_words):
            return False
        # Must have exactly 2 params of the same type
        if len(fn.params) != 2:
            return False
        return fn.params[0].type.kind == fn.params[1].type.kind

    def _is_length_preserving(self, name: str, doc: str, fn: UIRFunction) -> bool:
        lp_words = {"map", "transform", "replace", "translate", "swap", "double"}
        if not any(w in name for w in lp_words):
            return False
        # Input and output should both be list types
        has_list_input = any(p.type.kind == TypeKind.LIST for p in fn.params)
        has_list_output = fn.return_type.kind == TypeKind.LIST
        return has_list_input and has_list_output

    def _is_keys_preserving(self, name: str, doc: str, fn: UIRFunction) -> bool:
        kp_words = {"transform", "update", "modify", "map_values", "convert"}
        if not any(w in name for w in kp_words):
            return False
        has_map_input = any(p.type.kind == TypeKind.MAP for p in fn.params)
        has_map_output = fn.return_type.kind == TypeKind.MAP
        return has_map_input and has_map_output

    def _is_dedup_function(self, name: str, doc: str) -> bool:
        dedup_words = {"unique", "distinct", "deduplicate", "dedup"}
        return any(w in name for w in dedup_words) or any(w in doc for w in dedup_words)

    def _returns_same_collection_type(self, fn: UIRFunction) -> bool:
        if fn.return_type.kind != TypeKind.LIST:
            return False
        return any(p.type.kind == TypeKind.LIST for p in fn.params)

    def _identify_bound_params(self, fn: UIRFunction) -> dict[str, str]:
        params = {}
        for p in fn.params:
            name = p.name.lower()
            if name in ("lo", "low", "min", "minimum", "lower"):
                params[p.name] = "lower_bound"
            elif name in ("hi", "high", "max", "maximum", "upper"):
                params[p.name] = "upper_bound"
            elif name in ("value", "x", "v", "val", "num"):
                params[p.name] = "value"
        return params
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_intent.py -v`
Expected: All tests PASS (existing + 7 new)

- [ ] **Step 5: Commit**

```bash
git add forge/intent/extractor.py tests/unit/test_intent.py
git commit -m "feat: add detection for idempotent, commutative, inverse pair, length/keys preserved, no duplicates"
```

### Task 13: Add Hypothesis test templates for new properties

**Files:**
- Modify: `forge/verifier/orchestrator.py`
- Modify: `tests/unit/test_verifier.py`

- [ ] **Step 1: Write failing tests for new templates**

Append to `tests/unit/test_verifier.py`:

```python
def test_verifier_generates_idempotent_test():
    prop = FormalProperty(
        kind=PropertyKind.IDEMPOTENT,
        description="idempotent",
        function_name="normalize_text",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.property_functions")
    assert "normalize_text" in code
    assert "idempotent" in code.lower() or "f(f(" in code or "==" in code


def test_verifier_generates_commutative_test():
    prop = FormalProperty(
        kind=PropertyKind.COMMUTATIVE,
        description="commutative",
        function_name="add_values",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.property_functions")
    assert "add_values" in code


def test_verifier_generates_length_preserved_test():
    prop = FormalProperty(
        kind=PropertyKind.LENGTH_PRESERVED,
        description="length preserved",
        function_name="double_each",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.property_functions")
    assert "double_each" in code
    assert "len" in code


def test_verifier_run_idempotent():
    prop = FormalProperty(
        kind=PropertyKind.IDEMPOTENT,
        description="idempotent",
        function_name="normalize_text",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.property_functions")
    assert result.status == VerificationStatus.PASSED


def test_verifier_run_commutative():
    prop = FormalProperty(
        kind=PropertyKind.COMMUTATIVE,
        description="commutative",
        function_name="add_values",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.property_functions")
    assert result.status == VerificationStatus.PASSED


def test_verifier_run_length_preserved():
    prop = FormalProperty(
        kind=PropertyKind.LENGTH_PRESERVED,
        description="length preserved",
        function_name="double_each",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.property_functions")
    assert result.status == VerificationStatus.PASSED
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run python -m pytest tests/unit/test_verifier.py::test_verifier_generates_idempotent_test -v`
Expected: FAIL — no template for IDEMPOTENT

- [ ] **Step 3: Add test templates to orchestrator**

Add these entries to `TEST_TEMPLATES` dict in `forge/verifier/orchestrator.py` (after the NO_CRASH entry, before the closing `}`):

IMPORTANT: All literal braces must be doubled (`{{` / `}}`) because these are `.format()` templates.

```python
    PropertyKind.IDEMPOTENT: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=200)
        @given(st.text(max_size=50))
        def test_idempotent(x):
            r1 = {fn}(x)
            r2 = {fn}(r1)
            assert r1 == r2, f"Not idempotent: f(f(x))={{r2}} != f(x)={{r1}}"
    """),

    PropertyKind.COMMUTATIVE: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=200)
        @given(
            st.integers(min_value=-1000, max_value=1000),
            st.integers(min_value=-1000, max_value=1000),
        )
        def test_commutative(a, b):
            assert {fn}(a, b) == {fn}(b, a), f"Not commutative: f({{a}},{{b}}) != f({{b}},{{a}})"
    """),

    PropertyKind.INVERSE_PAIR: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}, {inverse}

        @settings(max_examples=200)
        @given(st.text(max_size=50))
        def test_inverse_pair(x):
            encoded = {fn}(x)
            decoded = {inverse}(encoded)
            assert decoded == x, f"Not inverse: decode(encode(x))={{decoded}} != {{x}}"
    """),

    PropertyKind.LENGTH_PRESERVED: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=200)
        @given(st.lists(st.integers(min_value=-100, max_value=100)))
        def test_length_preserved(xs):
            result = {fn}(xs)
            assert len(result) == len(xs), f"Length changed: {{len(result)}} != {{len(xs)}}"
    """),

    PropertyKind.KEYS_PRESERVED: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=200)
        @given(st.dictionaries(st.text(min_size=1, max_size=5), st.integers(min_value=-100, max_value=100)))
        def test_keys_preserved(d):
            result = {fn}(d)
            assert set(result.keys()) == set(d.keys()), f"Keys changed: {{set(result.keys())}} != {{set(d.keys())}}"
    """),

    PropertyKind.NO_DUPLICATES: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=200)
        @given(st.lists(st.integers(min_value=-100, max_value=100)))
        def test_no_duplicates(xs):
            result = {fn}(xs)
            assert len(result) == len(set(result)), f"Duplicates found in {{result}}"
    """),
```

Also update `generate_test_code` to handle INVERSE_PAIR (which needs an `{inverse}` placeholder):

In the `generate_test_code` method, change:
```python
    def generate_test_code(self, prop: FormalProperty, module_path: str) -> str:
        template = TEST_TEMPLATES.get(prop.kind)
        if not template:
            return f"# No test template for {prop.kind}"
        if prop.kind == PropertyKind.INVERSE_PAIR:
            inverse = prop.params.get("inverse", "")
            return template.format(module=module_path, fn=prop.function_name, inverse=inverse)
        return template.format(module=module_path, fn=prop.function_name)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run python -m pytest tests/unit/test_verifier.py -v`
Expected: All tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/verifier/orchestrator.py tests/unit/test_verifier.py
git commit -m "feat: add hypothesis test templates for 6 new property kinds"
```

---

## Chunk 4: Pipeline Integration & Version Bump

### Task 14: Pipeline — call extract_cross_function for inverse pairs

**Files:**
- Modify: `forge/pipeline.py`

- [ ] **Step 1: Update _run_file to use extract_cross_function**

In `forge/pipeline.py`, in the `_run_file` method, after the loop that extracts per-function properties and before "Step 5", add:

```python
        # Step 4.5: Cross-function properties (inverse pairs)
        cross_props = self._intent.extract_cross_function(uir_functions)
        for prop in cross_props:
            if prop.function_name in {fn.name for fn in uir_functions}:
                result = self._verifier.verify(
                    prop,
                    module_path=module_path,
                    project_root=project_root,
                )
                # Find the matching function report and add the result
                for fr in function_reports:
                    if fr.name == prop.function_name:
                        fr.results.append(result)
                        fr.properties_checked += 1
                        if result.status == VerificationStatus.PASSED:
                            fr.properties_passed += 1
                        break
```

- [ ] **Step 2: Run pipeline tests**

Run: `uv run python -m pytest tests/unit/test_pipeline.py -v`
Expected: All PASS

- [ ] **Step 3: Commit**

```bash
git add forge/pipeline.py
git commit -m "feat: integrate cross-function property extraction for inverse pairs"
```

### Task 15: Version bump

**Files:**
- Modify: `pyproject.toml`
- Modify: `forge/__init__.py`
- Modify: `tests/e2e/test_cli.py`

- [ ] **Step 1: Bump versions**

In `pyproject.toml`: change `version = "0.3.0"` to `version = "0.4.0"`
In `forge/__init__.py`: change `__version__ = "0.3.0"` to `__version__ = "0.4.0"`
In `tests/e2e/test_cli.py`: change `assert "0.3.0"` to `assert "0.4.0"`

- [ ] **Step 2: Sync and run full test suite**

Run: `uv sync && uv run python -m pytest -v`
Expected: All tests PASS

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml forge/__init__.py tests/e2e/test_cli.py
git commit -m "chore: bump to v0.4.0"
```
