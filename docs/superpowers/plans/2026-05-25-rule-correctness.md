# Rule Correctness & Honest Reporting — Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the regex/line-based parsing in rules R003–R008 with Python's stdlib `ast`, and make the patch pipeline honest about detect-only findings vs. applied fixes.

**Architecture:** A new `forge/fixers/rules/_ast_utils.py` provides a shared `ast`-based foundation (safe parse, function iteration, scope-aware node walking, optional-annotation detection, control-flow termination). Each affected rule is rewritten on top of it. `Patch` gains an `auto_fixable` flag so the applicator and report stop claiming no-op detections were "applied."

**Tech Stack:** Python 3.13, stdlib `ast`, pytest. Run everything with `uv run`.

**Spec:** `docs/superpowers/specs/2026-05-25-rule-correctness-design.md`

**Conventions:** `from __future__ import annotations` at top of every module. Rule interface unchanged: `detect(source: str, file_path: str) -> list[Patch]`. Commit prefixes: `feat:`/`fix:`/`refactor:`/`test:`/`chore:`.

---

## Chunk 1: Foundation (helpers + honest reporting)

### Task 1: `_ast_utils.py` shared helpers

**Files:**
- Create: `forge/fixers/rules/_ast_utils.py`
- Test: `tests/unit/test_ast_utils.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/unit/test_ast_utils.py
import ast
from forge.fixers.rules import _ast_utils as au


def test_parse_returns_module():
    assert isinstance(au.parse("x = 1\n"), ast.Module)


def test_parse_swallows_syntax_error():
    assert au.parse("def (:\n") is None


def test_iter_functions_includes_async_and_nested():
    tree = au.parse(
        "async def a():\n"
        "    def inner():\n"
        "        return 1\n"
        "    return 2\n"
    )
    names = sorted(f.name for f in au.iter_functions(tree))
    assert names == ["a", "inner"]


def test_is_docstring():
    fn = au.parse('def f():\n    "doc"\n    return 1\n').body[0]
    assert au.is_docstring(fn.body[0])
    assert not au.is_docstring(fn.body[1])


def test_is_optional_annotation_union_and_typing():
    fn = au.parse(
        "from typing import Optional\n"
        "def f(a: int | None, b: Optional[str], c: int): ...\n"
    ).body[1]
    by_name = {a.arg: a.annotation for a in fn.args.args}
    assert au.is_optional_annotation(by_name["a"])
    assert au.is_optional_annotation(by_name["b"])
    assert not au.is_optional_annotation(by_name["c"])


def test_block_terminates():
    def body(src):
        return au.parse(src).body[0].body
    # if/else both return -> terminates
    assert au.block_terminates(body(
        "def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n"))
    # if without else -> falls through
    assert not au.block_terminates(body(
        "def f(x):\n    if x:\n        return 1\n"))
    # try/except both return -> terminates
    assert au.block_terminates(body(
        "def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n"))
    # raise terminates
    assert au.block_terminates(body("def f():\n    raise ValueError()\n"))
    # while True (no break) terminates
    assert au.block_terminates(body("def f():\n    while True:\n        return 1\n"))
```

- [ ] **Step 2: Run, expect fail** — `uv run python -m pytest tests/unit/test_ast_utils.py -v` → ImportError / fails.

- [ ] **Step 3: Implement**

```python
# forge/fixers/rules/_ast_utils.py
"""Shared ast-based helpers for fix rules."""

from __future__ import annotations

import ast
from collections.abc import Iterator

_NESTED_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def parse(source: str) -> ast.Module | None:
    """Parse source to a Module, or None on SyntaxError."""
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def iter_functions(tree: ast.AST) -> Iterator[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Yield every function/method/nested function in the tree."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node


def walk_local(func: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[ast.AST]:
    """Yield nodes inside func's body without descending into nested scopes."""
    def _walk(node: ast.AST) -> Iterator[ast.AST]:
        for child in ast.iter_child_nodes(node):
            yield child
            if not isinstance(child, _NESTED_SCOPES):
                yield from _walk(child)
    for stmt in func.body:
        yield stmt
        if not isinstance(stmt, _NESTED_SCOPES):
            yield from _walk(stmt)


def is_docstring(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def is_optional_annotation(annotation: ast.expr | None) -> bool:
    """True for `X | None` or `Optional[...]` annotations."""
    if annotation is None:
        return False
    # X | None  (and nested unions)
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        return _is_none(annotation.left) or _is_none(annotation.right) \
            or is_optional_annotation(annotation.left) \
            or is_optional_annotation(annotation.right)
    # Optional[...]
    if isinstance(annotation, ast.Subscript):
        base = annotation.value
        name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", None)
        return name == "Optional"
    return False


def _is_none(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def returns_none_annotation(func: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return _is_none(func.returns) if func.returns is not None else False


def block_terminates(body: list[ast.stmt]) -> bool:
    """True if every path through `body` ends in return/raise (or infinite loop)."""
    if not body:
        return False
    return _stmt_terminates(body[-1])


def _stmt_terminates(stmt: ast.stmt) -> bool:
    if isinstance(stmt, (ast.Return, ast.Raise)):
        return True
    if isinstance(stmt, ast.If):
        if not stmt.orelse:
            return False
        return block_terminates(stmt.body) and block_terminates(stmt.orelse)
    if isinstance(stmt, (ast.With, ast.AsyncWith)):
        return block_terminates(stmt.body)
    if isinstance(stmt, ast.Try):
        if stmt.finalbody and block_terminates(stmt.finalbody):
            return True
        main = stmt.orelse if stmt.orelse else stmt.body
        handlers_ok = all(block_terminates(h.body) for h in stmt.handlers)
        return block_terminates(main) and handlers_ok
    if isinstance(stmt, ast.While):
        # `while True:` with no break runs forever / only exits via return-inside
        if isinstance(stmt.test, ast.Constant) and stmt.test.value is True:
            return not _has_break(stmt)
    return False


def _has_break(loop: ast.stmt) -> bool:
    for node in ast.walk(loop):
        if isinstance(node, ast.Break):
            return True
    return False
```

- [ ] **Step 4: Run, expect pass** — `uv run python -m pytest tests/unit/test_ast_utils.py -v`

- [ ] **Step 5: Commit** — `git add forge/fixers/rules/_ast_utils.py tests/unit/test_ast_utils.py && git commit -m "feat: add ast-based shared helpers for fix rules"`

---

### Task 2: `Patch.auto_fixable` + honest applicator + report split (Defect #1)

**Files:**
- Modify: `forge/patcher/patch.py` (add field)
- Modify: `forge/patcher/applicator.py:57-95` (skip non-fixable; guard no-op)
- Modify: `forge/utils/report.py` (split applied vs flagged) — confirm structure first with Read
- Test: `tests/unit/test_applicator_honesty.py`

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_applicator_honesty.py
import tempfile
from pathlib import Path
from forge.patcher.patch import Patch, PatchKind
from forge.patcher.applicator import PatchApplicator


def _write(code):
    d = tempfile.mkdtemp()
    f = Path(d) / "m.py"
    f.write_text(code)
    return f


def test_detect_only_patch_is_flagged_not_applied():
    f = _write("def f(a, b):\n    return a / b\n")
    p = Patch(file=str(f), line_start=2, line_end=2,
              old_code="    return a / b", new_code="    return a / b",
              rule_id="FORGE-R004", description="div", kind=PatchKind.CORRECTNESS,
              confidence=0.7, auto_fixable=False)
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is False
    assert "manual" in res.message.lower()
    assert f.read_text() == "def f(a, b):\n    return a / b\n"


def test_auto_fixable_noop_is_reported_as_rule_error():
    f = _write("x = 1\n")
    p = Patch(file=str(f), line_start=1, line_end=1,
              old_code="x = 1", new_code="x = 1",
              rule_id="FORGE-RXXX", description="noop", kind=PatchKind.STYLE,
              confidence=0.9, auto_fixable=True)
    [res] = PatchApplicator().apply_with_gates([p])
    assert res.applied is False
    assert "no-op" in res.message.lower()
```

- [ ] **Step 2: Run, expect fail** (TypeError: unexpected `auto_fixable`).

- [ ] **Step 3: Implement** — add to `Patch` (after `confidence`):

```python
    auto_fixable: bool = True
```

In `applicator.py`, at the top of the `for patch in file_patches:` loop body (after the `dry_run` block, before "Read current content"):

```python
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
```

- [ ] **Step 4: Run, expect pass.**

- [ ] **Step 5: Update report** — Read `forge/utils/report.py`, then split the patch section into "Fixes applied" (`auto_fixable` and applied) vs "Findings — manual review" (`not auto_fixable`). Keep existing markdown style. Add/adjust a report unit test if one exists; otherwise a minimal assertion that both headings appear when both kinds are present.

- [ ] **Step 6: Commit** — `git add -A && git commit -m "feat: make patch pipeline honest about detect-only findings"`

---

## Chunk 2: Rewrite high-severity rules (R003, R006)

### Task 3: R003 `none_check` on ast (Defect #2)

**Files:**
- Rewrite: `forge/fixers/rules/none_check.py`
- Modify: `tests/unit/test_rules_none_check.py` (add false-positive regression)

- [ ] **Step 1: Add failing regression test** (keep the 4 existing tests):

```python
def test_skips_optional_param_with_none_default():
    source = '''def greet(name: str | None = None) -> str:
    return f"hi {name}"
'''
    assert none_check.detect(source, "test.py") == []


def test_handles_async_and_multiline_signature():
    source = '''async def fetch(
    user_id: int | None,
) -> str:
    return f"{user_id}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 1
    assert "if user_id is None:" in patches[0].new_code
```

- [ ] **Step 2: Run, expect fail** (current regex flags the `= None` default).

- [ ] **Step 3: Rewrite**

```python
"""Fix missing None checks on Optional parameters."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R003-none-check"
DESCRIPTION = "Missing None check on Optional parameter"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []

    for func in au.iter_functions(tree):
        candidates = _optional_params_needing_guard(func)
        if not candidates:
            continue

        anchor, append_after = _guard_anchor(func)
        if anchor is None:
            continue
        indent = " " * anchor.col_offset
        guards = "".join(
            f"{indent}if {p} is None:\n"
            f"{indent}    raise ValueError(\"{p} must not be None\")\n"
            for p in candidates
        )
        anchor_line = lines[anchor.lineno - 1] if anchor.lineno - 1 < len(lines) else ""
        new_code = (anchor_line + "\n" + guards.rstrip("\n")) if append_after \
            else (guards + anchor_line)

        patches.append(Patch(
            file=file_path, line_start=anchor.lineno, line_end=anchor.lineno,
            old_code=anchor_line, new_code=new_code,
            rule_id=RULE_ID, description=f"{DESCRIPTION}: {', '.join(candidates)}",
            kind=PatchKind.CORRECTNESS, confidence=0.8,
        ))
    return patches


def _optional_params_needing_guard(func) -> list[str]:
    guarded = _guarded_names(func)
    out: list[str] = []
    for arg, default in _args_with_defaults(func):
        if not au.is_optional_annotation(arg.annotation):
            continue
        if default is not None and au._is_none(default):  # `= None` is intentional
            continue
        if arg.arg in guarded:
            continue
        out.append(arg.arg)
    return out


def _args_with_defaults(func):
    """Yield (arg, default_or_None) for positional + kw-only args."""
    pos = func.args.posonlyargs + func.args.args
    defaults = func.args.defaults
    pad = len(pos) - len(defaults)
    for i, a in enumerate(pos):
        yield a, (defaults[i - pad] if i >= pad else None)
    for a, d in zip(func.args.kwonlyargs, func.args.kw_defaults):
        yield a, d


def _guarded_names(func) -> set[str]:
    names: set[str] = set()
    for node in au.walk_local(func):
        if isinstance(node, ast.If):
            for n in ast.walk(node.test):
                if isinstance(n, ast.Name):
                    names.add(n.id)
    return names


def _guard_anchor(func):
    """Return (anchor_stmt, append_after). Insert guard before anchor unless
    the only statement is a docstring, in which case append after it."""
    body = func.body
    if not body:
        return None, False
    if au.is_docstring(body[0]):
        return (body[1], False) if len(body) > 1 else (body[0], True)
    return body[0], False
```

- [ ] **Step 4: Run** — `uv run python -m pytest tests/unit/test_rules_none_check.py -v` → all pass.

- [ ] **Step 5: Commit** — `git commit -am "fix: rewrite R003 on ast; stop flagging None-defaulted optional params"`

---

### Task 4: R006 `hardcoded_secret` on ast (Defect #3)

**Files:**
- Rewrite: `forge/fixers/rules/hardcoded_secret.py`
- Modify: `tests/unit/test_rules_secrets.py` (account for the `import os` patch)

- [ ] **Step 1: Update/extend tests.** Existing single-secret tests run on sources with no `import os`, so they now yield 2 patches (secret + import). Rewrite assertions to target the secret patch and add import coverage:

```python
def _secret_patches(patches):
    return [p for p in patches if "R006" in p.rule_id]

def _import_patches(patches):
    return [p for p in patches if "import os" in p.new_code and "R006" in p.rule_id]

def test_detects_api_key_pattern():
    patches = hardcoded_secret.detect(
        'API_KEY = "sk-proj-abc123def456ghi789jkl012mno345pqr678"\n', "test.py")
    secret = _secret_patches(patches)
    assert len(secret) >= 1
    assert any('os.environ["API_KEY"]' in p.new_code for p in secret)
    assert any(p.confidence == 0.85 for p in secret)

def test_inserts_import_os_when_missing():
    patches = hardcoded_secret.detect('TOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n', "test.py")
    assert len(_import_patches(patches)) == 1

def test_no_duplicate_import_when_os_present():
    src = 'import os\nTOKEN = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"\n'
    assert len(_import_patches(hardcoded_secret.detect(src, "test.py"))) == 0

def test_uses_fail_loud_indexing():
    patches = hardcoded_secret.detect('import os\nAPI_KEY = "sk-proj-abc123def456ghi789jkl012mno"\n', "test.py")
    assert any('os.environ["API_KEY"]' in p.new_code for p in patches)
    assert all(".get(" not in p.new_code for p in patches)
```
Keep `test_ignores_short_strings` and `test_ignores_non_secret_variables` (expect `[]`). Keep `test_detects_password_variable` / `test_detects_github_token` but assert via `_secret_patches(...)` length `>= 1`.

- [ ] **Step 2: Run, expect fail.**

- [ ] **Step 3: Rewrite**

```python
"""Fix hardcoded secrets — detect API keys, passwords, tokens in source."""

from __future__ import annotations

import ast
import re

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R006-hardcoded-secret"
DESCRIPTION = "Hardcoded secret — use environment variable instead"

SECRET_VAR_NAMES = re.compile(
    r"(password|passwd|secret|api_key|apikey|api_secret|token|auth_token|"
    r"access_token|private_key|secret_key)", re.IGNORECASE)

SECRET_PATTERNS = [
    re.compile(r"^sk-[a-zA-Z0-9\-]{20,}$"),
    re.compile(r"^pk-[a-zA-Z0-9\-]{20,}$"),
    re.compile(r"^ghp_[a-zA-Z0-9]{30,}$"),
    re.compile(r"^gho_[a-zA-Z0-9]{30,}$"),
    re.compile(r"^Bearer\s+[a-zA-Z0-9\-_.]{20,}$"),
    re.compile(r"^[a-fA-F0-9]{32,}$"),
]


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    secret_lines: set[int] = set()

    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)):
            continue
        val = node.value
        if not (isinstance(val, ast.Constant) and isinstance(val.value, str)):
            continue
        target = node.targets[0].id
        if not (SECRET_VAR_NAMES.search(target)
                or any(p.match(val.value) for p in SECRET_PATTERNS)):
            continue

        ln = node.lineno
        if ln - 1 >= len(lines):
            continue
        indent = " " * node.col_offset
        env = target.upper()
        old = lines[ln - 1]
        new = f'{indent}{target} = os.environ["{env}"]  # FORGE: was hardcoded secret'
        secret_lines.add(ln)
        patches.append(Patch(
            file=file_path, line_start=ln, line_end=ln, old_code=old, new_code=new,
            rule_id=RULE_ID, description=f"{DESCRIPTION}: {target}",
            kind=PatchKind.SECURITY, confidence=0.85, auto_fixable=True,
        ))

    if patches and not _imports_os(tree):
        anchor = _import_anchor(tree)
        if anchor is not None and anchor.lineno - 1 < len(lines):
            aline = lines[anchor.lineno - 1]
            if anchor.lineno in secret_lines:
                # fold import into that secret patch to avoid same-line collision
                for p in patches:
                    if p.line_start == anchor.lineno:
                        p.new_code = "import os\n" + p.new_code
                        break
            else:
                patches.append(Patch(
                    file=file_path, line_start=anchor.lineno, line_end=anchor.lineno,
                    old_code=aline, new_code="import os\n" + aline,
                    rule_id=RULE_ID, description="Add missing `import os`",
                    kind=PatchKind.SECURITY, confidence=0.85, auto_fixable=True,
                ))
    return patches


def _imports_os(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name == "os" for a in node.names):
            return True
    return False


def _import_anchor(tree: ast.Module):
    """First module statement that import os may legally precede."""
    for stmt in tree.body:
        if au.is_docstring(stmt):
            continue
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            continue
        return stmt
    return None
```

- [ ] **Step 4: Run** — `uv run python -m pytest tests/unit/test_rules_secrets.py -v`.

- [ ] **Step 5: Apply-path sanity check** — quick manual run proving the fix compiles:

```bash
uv run python -c "
import tempfile,ast; from pathlib import Path
from forge.fixers.rule_engine import RuleEngine
from forge.patcher.applicator import PatchApplicator
f=Path(tempfile.mkdtemp())/'s.py'; f.write_text('TOKEN = \"ghp_1234567890abcdefghijklmnopqrstuvwxyz\"\n')
RuleEngine(); PatchApplicator().apply_with_gates(RuleEngine().scan(f))
ast.parse(f.read_text()); print('OK compiles:', 'import os' in f.read_text())
"
```
Expected: `OK compiles: True`.

- [ ] **Step 6: Commit** — `git commit -am "fix: rewrite R006 on ast; insert import os and use fail-loud environ[]"`

---

## Chunk 3: Rewrite detect-only rules (R008, R004, R005, R007)

### Task 5: R008 `unsafe_eval` on ast (Defect #5)

**Files:** Rewrite `forge/fixers/rules/unsafe_eval.py`; extend `tests/unit/test_rules_eval.py`.

- [ ] **Step 1: Add regression tests** (keep existing 4):

```python
def test_ignores_method_named_eval():
    src = "def f(m, obj, cmd):\n    m.eval()\n    obj.exec(cmd)\n    return 1\n"
    assert unsafe_eval.detect(src, "test.py") == []

def test_detects_zero_arg_eval():
    assert len(unsafe_eval.detect("def f():\n    return eval()\n", "test.py")) == 1

def test_handles_nested_parens():
    assert len(unsafe_eval.detect("def f(g, x):\n    return eval(g(x))\n", "test.py")) == 1

def test_findings_are_not_auto_fixable():
    p = unsafe_eval.detect("def f(c):\n    return eval(c)\n", "test.py")[0]
    assert p.auto_fixable is False
```

- [ ] **Step 2: Run, expect fail** (current regex flags `obj.exec()`).

- [ ] **Step 3: Rewrite**

```python
"""Flag unsafe eval/exec — builtin eval()/exec() on non-literal input."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R008-unsafe-eval"
DESCRIPTION = "Unsafe eval/exec — arbitrary code execution risk"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
            continue
        if node.func.id not in ("eval", "exec"):
            continue
        if node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            continue  # eval("literal") is safe
        ln = node.lineno
        line = lines[ln - 1] if ln - 1 < len(lines) else ""
        patches.append(Patch(
            file=file_path, line_start=ln, line_end=ln,
            old_code=line, new_code=line,
            rule_id=RULE_ID, description=f"{DESCRIPTION}: {node.func.id}()",
            kind=PatchKind.SECURITY, confidence=0.9, auto_fixable=False,
        ))
    return patches
```

- [ ] **Step 4: Run** — `uv run python -m pytest tests/unit/test_rules_eval.py -v`.
- [ ] **Step 5: Commit** — `git commit -am "fix: rewrite R008 on ast; ignore method calls, mark detect-only"`

---

### Task 6: R004 `division_guard` on ast (Defects #4, #7)

**Files:** Rewrite `forge/fixers/rules/division_guard.py`; extend `tests/unit/test_rules_division.py`.

- [ ] **Step 1: Add regression tests** (keep existing 5):

```python
def test_ignores_division_inside_string_or_comment():
    src = 'def f(a):\n    note = "compute a / b"  # ratio = x / y\n    return note\n'
    assert division_guard.detect(src, "test.py") == []

def test_ignores_percent_string_formatting():
    src = 'def g(name):\n    return "hello %s" % name\n'
    assert division_guard.detect(src, "test.py") == []

def test_detects_division_in_nested_function():
    src = "def outer(a, b):\n    def inner():\n        return a / b\n    return inner\n"
    assert len(division_guard.detect(src, "test.py")) == 1

def test_findings_are_not_auto_fixable():
    p = division_guard.detect("def f(a, b):\n    return a / b\n", "test.py")[0]
    assert p.auto_fixable is False
```

- [ ] **Step 2: Run, expect fail** (string/comment and `%` cases currently flag).

- [ ] **Step 3: Rewrite**

```python
"""Flag unguarded division — x / y where divisor may be zero."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R004-division-guard"
DESCRIPTION = "Unguarded division — divisor may be zero"

_DIV_OPS = (ast.Div, ast.FloorDiv, ast.Mod)


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for func in au.iter_functions(tree):
        guarded = _guarded_names(func)
        for node in au.walk_local(func):
            if not (isinstance(node, ast.BinOp) and isinstance(node.op, _DIV_OPS)):
                continue
            # `"fmt" % x` is string formatting, not division
            if isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant) \
                    and isinstance(node.left.value, (str, bytes)):
                continue
            divisor = node.right
            if not isinstance(divisor, ast.Name):
                continue  # only flag named divisors (skip literals/exprs)
            if divisor.id in guarded:
                continue
            ln = node.lineno
            line = lines[ln - 1] if ln - 1 < len(lines) else ""
            patches.append(Patch(
                file=file_path, line_start=ln, line_end=ln,
                old_code=line, new_code=line,
                rule_id=RULE_ID, description=f"{DESCRIPTION}: {divisor.id}",
                kind=PatchKind.CORRECTNESS, confidence=0.7, auto_fixable=False,
            ))
    return patches


def _guarded_names(func) -> set[str]:
    names: set[str] = set()
    for node in au.walk_local(func):
        if isinstance(node, ast.If):
            for n in ast.walk(node.test):
                if isinstance(n, ast.Name):
                    names.add(n.id)
    return names
```

- [ ] **Step 4: Run** — `uv run python -m pytest tests/unit/test_rules_division.py -v`.
- [ ] **Step 5: Commit** — `git commit -am "fix: rewrite R004 on ast; ignore strings/comments and % formatting"`

---

### Task 7: R005 `unused_var` on ast (Defect #6)

**Files:** Rewrite `forge/fixers/rules/unused_var.py`; extend `tests/unit/test_rules_unused_var.py`.

- [ ] **Step 1: Add regression tests** (keep existing 4):

```python
def test_ignores_var_used_by_closure():
    src = "def outer():\n    cfg = load()\n    def inner():\n        return cfg\n    return inner\n"
    assert unused_var.detect(src, "test.py") == []

def test_ignores_global_declared():
    src = "def f():\n    global COUNT\n    COUNT = 1\n"
    assert unused_var.detect(src, "test.py") == []

def test_findings_are_not_auto_fixable():
    p = unused_var.detect("def f(xs):\n    t = len(xs)\n    return 1\n", "test.py")[0]
    assert p.auto_fixable is False
```

- [ ] **Step 2: Run, expect fail.**

- [ ] **Step 3: Rewrite**

```python
"""Flag unused variables — simple assignment never read in its function."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R005-unused-var"
DESCRIPTION = "Unused variable"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for func in au.iter_functions(tree):
        # names loaded anywhere in the function (incl. nested closures) are "used"
        loaded = {n.id for n in ast.walk(func)
                  if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        declared: set[str] = set()
        for node in au.walk_local(func):
            if isinstance(node, (ast.Global, ast.Nonlocal)):
                declared.update(node.names)
        for node in au.walk_local(func):
            if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)):
                continue
            name = node.targets[0].id
            if name.startswith("_") or name in ("self", "cls") or name in declared:
                continue
            if name in loaded:
                continue
            ln = node.lineno
            line = lines[ln - 1] if ln - 1 < len(lines) else ""
            patches.append(Patch(
                file=file_path, line_start=ln, line_end=ln,
                old_code=line, new_code=line,
                rule_id=RULE_ID, description=f"{DESCRIPTION}: {name}",
                kind=PatchKind.STYLE, confidence=0.6, auto_fixable=False,
            ))
    return patches
```

- [ ] **Step 4: Run** — `uv run python -m pytest tests/unit/test_rules_unused_var.py -v`.
- [ ] **Step 5: Commit** — `git commit -am "fix: rewrite R005 on ast with real load/store scope analysis"`

---

### Task 8: R007 `missing_return` on ast (Defect #6)

**Files:** Rewrite `forge/fixers/rules/missing_return.py`; extend `tests/unit/test_rules_missing_return.py`.

- [ ] **Step 1: Add regression tests** (keep existing 4):

```python
def test_ignores_try_except_that_returns():
    src = ("def f(x):\n    try:\n        return int(x)\n"
           "    except ValueError:\n        return 0\n")
    assert missing_return.detect(src, "test.py") == []

def test_detects_in_nested_function():
    src = ("def outer(v):\n    def inner(x):\n        if x > 0:\n"
           "            return 1\n    return inner\n")
    assert len(missing_return.detect(src, "test.py")) == 1

def test_ignores_async_complete():
    src = ("async def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n")
    assert missing_return.detect(src, "test.py") == []

def test_findings_are_not_auto_fixable():
    src = "def f(x):\n    if x > 0:\n        return 1\n"
    assert missing_return.detect(src, "test.py")[0].auto_fixable is False
```

- [ ] **Step 2: Run, expect fail.**

- [ ] **Step 3: Rewrite**

```python
"""Flag missing return — a value-returning function that can fall through to None."""

from __future__ import annotations

import ast

from forge.fixers.rules import _ast_utils as au
from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R007-missing-return"
DESCRIPTION = "Missing return in branch — function may return None implicitly"


def detect(source: str, file_path: str) -> list[Patch]:
    tree = au.parse(source)
    if tree is None:
        return []
    lines = source.splitlines()
    patches: list[Patch] = []
    for func in au.iter_functions(tree):
        if au.returns_none_annotation(func):
            continue
        if not _has_value_return(func):
            continue
        if au.block_terminates(func.body):
            continue
        ln = func.end_lineno or func.lineno
        line = lines[ln - 1] if ln - 1 < len(lines) else ""
        patches.append(Patch(
            file=file_path, line_start=ln, line_end=ln,
            old_code=line, new_code=line,
            rule_id=RULE_ID, description=DESCRIPTION,
            kind=PatchKind.CORRECTNESS, confidence=0.7, auto_fixable=False,
        ))
    return patches


def _has_value_return(func) -> bool:
    for node in au.walk_local(func):
        if isinstance(node, ast.Return) and node.value is not None:
            return True
    return False
```

- [ ] **Step 4: Run** — `uv run python -m pytest tests/unit/test_rules_missing_return.py -v`.
- [ ] **Step 5: Commit** — `git commit -am "fix: rewrite R007 on ast with real control-flow termination analysis"`

---

## Chunk 4: Integration, docs, verification

### Task 9: Full-suite verification + docs

**Files:** `forge/__init__.py`, `pyproject.toml` (version), `CLAUDE.md`.

- [ ] **Step 1: Run rule + applicator unit tests fast** —
  `uv run python -m pytest tests/unit/test_rules_*.py tests/unit/test_ast_utils.py tests/unit/test_applicator_honesty.py -v`. All pass.

- [ ] **Step 2: Check downstream assumptions** — Read `tests/e2e/test_cli.py` and any pipeline test that runs `--accept` on `buggy_code.py`. If a test assumed R004/R005/R007/R008 produced *applied* changes, update it to expect them under "Findings — manual review" (detect-only). Re-run those tests.

- [ ] **Step 3: Run the full suite** —
  `uv run python -m pytest -v` (slow, ~8 min; Hypothesis). Confirm exit code 0. Capture the summary line.

- [ ] **Step 4: Update docs** — bump version 0.4.0 → 0.4.1 in `forge/__init__.py` and `pyproject.toml`; in `CLAUDE.md` update the Fix Rules table (R004/R005/R007/R008 are detect-only / `auto_fixable=False`; R006 now inserts `import os` + `environ[]`; R003 skips `=None` defaults) and add a gotcha: "Rules R003–R008 parse via stdlib `ast` (see `_ast_utils.py`); never reintroduce regex line-scanning — that was the source of the string/comment false positives."

- [ ] **Step 5: Commit + finish** —
  `git commit -am "chore: bump to v0.4.1; document ast-based rules and detect-only findings"`. Then invoke the `finishing-a-development-branch` skill.

---

## Notes / risks

- `ast` requires syntactically valid source; `au.parse` returns `None` on `SyntaxError`, so every `detect` degrades to "no findings" rather than crashing.
- R006 edge case (a module whose only statement is the secret) is handled by folding `import os` into the secret patch to avoid same-line patch collision in the bottom-up applicator.
- Per-rule line numbers come from `node.lineno`; multi-line statements use the statement's first line for the patch anchor, consistent with the existing line-based applicator.
