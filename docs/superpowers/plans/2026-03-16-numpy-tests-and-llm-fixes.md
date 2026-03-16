# Forge v0.3 — Numpy-Aware Tests & LLM-Assisted Fixes

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Forge verify real ML code by generating numpy array inputs for Hypothesis tests, and propose LLM-assisted fixes for bugs that rule-based fixers can't handle.

**Architecture:** Feature 1 adds a detection module (`numpy_detect.py`) and extends the existing Hypothesis test templates in `orchestrator.py` to generate `numpy.ndarray` strategies. Feature 2 adds an LLM fixer (`llm_fixer.py` + `prompt.py`) that runs after rule-based fixes, calls Claude API for failed verifications, and validates fixes through existing safety gates. Both features are independent and sequenced: numpy first, then LLM.

**Tech Stack:** hypothesis.extra.numpy, anthropic SDK (optional), existing forge pipeline

---

## File Structure

**Feature 1 — Numpy-Aware Tests:**
- Create: `forge/verifier/numpy_detect.py` — detection logic: does a param need an ndarray strategy?
- Modify: `forge/verifier/orchestrator.py` — extend DETERMINISTIC and NO_CRASH templates with numpy strategy
- Create: `tests/unit/test_numpy_detect.py` — detection unit tests
- Create: `tests/fixtures/python/numpy_functions.py` — numpy test fixture

**Feature 2 — LLM-Assisted Fixes:**
- Create: `forge/fixers/llm_fixer.py` — LLMFixer class: prompt building, API calls, response parsing, iterative retry
- Create: `forge/fixers/prompt.py` — system prompt and user message templates
- Modify: `forge/config.py` — add LLM config fields
- Modify: `forge/pipeline.py` — add LLM fix step after rule-based fixes
- Modify: `forge/cli.py` — add `--no-llm` flag
- Modify: `forge/utils/report.py` — distinguish rule vs LLM fix sources
- Create: `tests/unit/test_llm_fixer.py` — LLM fixer unit tests (mocked API)
- Create: `tests/unit/test_prompt.py` — prompt template tests

**Shared:**
- Modify: `pyproject.toml` — add anthropic as optional dep, bump version
- Modify: `forge/__init__.py` — bump version to 0.3.0
- Modify: `forge/cli.py` — update init template with `[llm]` section
- Modify: `tests/e2e/test_cli.py` — update version test

---

## Chunk 1: Numpy-Aware Test Generation

### Task 1: Numpy detection module

**Files:**
- Create: `forge/verifier/numpy_detect.py`
- Create: `tests/unit/test_numpy_detect.py`

- [ ] **Step 1: Write the failing tests for annotation-based detection**

Create `tests/unit/test_numpy_detect.py`:

```python
from forge.verifier.numpy_detect import needs_numpy_strategy


def test_np_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="np.ndarray",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_numpy_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="numpy.ndarray",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="NDArray",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_npt_ndarray_annotation():
    assert needs_numpy_strategy(
        param_annotation="npt.NDArray[np.float64]",
        fn_body="return x + 1",
        imports=set(),
    ) is True


def test_int_annotation_no_numpy():
    assert needs_numpy_strategy(
        param_annotation="int",
        fn_body="return x + 1",
        imports=set(),
    ) is False


def test_no_annotation_with_numpy_heuristic():
    assert needs_numpy_strategy(
        param_annotation=None,
        fn_body="return np.dot(x, w) + b",
        imports={"numpy"},
    ) is True


def test_no_annotation_no_numpy():
    assert needs_numpy_strategy(
        param_annotation=None,
        fn_body="return x + 1",
        imports=set(),
    ) is False


def test_no_annotation_numpy_import_but_no_ops():
    assert needs_numpy_strategy(
        param_annotation=None,
        fn_body="return x + 1",
        imports={"numpy"},
    ) is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_numpy_detect.py -v`
Expected: FAIL with `ModuleNotFoundError` or `ImportError`

- [ ] **Step 3: Implement numpy detection**

Create `forge/verifier/numpy_detect.py`:

```python
"""Detect whether a function parameter needs a numpy ndarray strategy."""

from __future__ import annotations

import re

NDARRAY_ANNOTATIONS = {
    "np.ndarray",
    "numpy.ndarray",
    "ndarray",
    "NDArray",
}

NDARRAY_ANNOTATION_PREFIXES = (
    "npt.NDArray",
    "NDArray[",
)

NUMPY_OP_PATTERN = re.compile(r"\bnp\.\w+|\bnumpy\.\w+")


def needs_numpy_strategy(
    param_annotation: str | None,
    fn_body: str,
    imports: set[str],
) -> bool:
    """Return True if this parameter should use a numpy array strategy.

    Detection rules:
    1. Type annotation matches ndarray patterns -> True
    2. No annotation + file imports numpy + body uses numpy ops -> True
    3. Otherwise -> False
    """
    # Rule 1: annotation-based
    if param_annotation is not None:
        clean = param_annotation.strip()
        if clean in NDARRAY_ANNOTATIONS:
            return True
        if any(clean.startswith(prefix) for prefix in NDARRAY_ANNOTATION_PREFIXES):
            return True

    # Rule 2: heuristic — no annotation, numpy imported, numpy ops in body
    if param_annotation is None:
        has_numpy_import = "numpy" in imports or "np" in imports
        has_numpy_ops = bool(NUMPY_OP_PATTERN.search(fn_body))
        return has_numpy_import and has_numpy_ops

    return False
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_numpy_detect.py -v`
Expected: All 8 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/verifier/numpy_detect.py tests/unit/test_numpy_detect.py
git commit -m "feat: add numpy detection for hypothesis test generation"
```

### Task 2: Numpy test fixture

**Files:**
- Create: `tests/fixtures/python/numpy_functions.py`

- [ ] **Step 1: Create numpy fixture file**

```python
"""Pure numpy functions for testing numpy-aware verification."""

import numpy as np


def lrelu(x: np.ndarray, alpha: float = 0.01) -> np.ndarray:
    """Leaky ReLU activation."""
    return np.where(x > 0, x, alpha * x)


def sigmoid(x: np.ndarray) -> np.ndarray:
    """Sigmoid activation."""
    return 1.0 / (1.0 + np.exp(-x))


def normalize(x: np.ndarray) -> np.ndarray:
    """Normalize array to zero mean, unit variance."""
    mu = np.mean(x)
    std = np.std(x)
    if std == 0:
        return x - mu
    return (x - mu) / std
```

- [ ] **Step 2: Commit**

```bash
git add tests/fixtures/python/numpy_functions.py
git commit -m "test: add numpy function fixtures for verification tests"
```

### Task 3: Extend orchestrator with numpy strategies

**Files:**
- Modify: `forge/verifier/orchestrator.py:87-160` — DETERMINISTIC and NO_CRASH templates

The key change: the `_strategy_for_annotation` function inside the templates needs to detect numpy annotations and return `hnp.arrays(dtype=np.float64, shape=hnp.array_shapes(min_dims=1, max_dims=2, min_side=1, max_side=50), elements=st.floats(min_value=-100, max_value=100, allow_nan=False, allow_infinity=False))`.

- [ ] **Step 1: Write failing test for numpy strategy in generated code**

Add to `tests/unit/test_verifier.py`:

```python
def test_verifier_generates_numpy_strategy():
    """DETERMINISTIC template should include numpy strategy when function uses numpy."""
    prop = FormalProperty(
        kind=PropertyKind.DETERMINISTIC,
        description="same input same output",
        function_name="lrelu",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.numpy_functions")
    assert "hnp" in code or "hypothesis.extra.numpy" in code


def test_verifier_run_numpy_deterministic():
    """Verify a numpy function passes deterministic property test."""
    prop = FormalProperty(
        kind=PropertyKind.DETERMINISTIC,
        description="same input same output",
        function_name="lrelu",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.numpy_functions")
    assert result.status == VerificationStatus.PASSED


def test_verifier_run_numpy_no_crash():
    """Verify a numpy function passes no-crash property test."""
    prop = FormalProperty(
        kind=PropertyKind.NO_CRASH,
        description="should not raise",
        function_name="sigmoid",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.numpy_functions")
    assert result.status == VerificationStatus.PASSED
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_verifier.py::test_verifier_generates_numpy_strategy tests/unit/test_verifier.py::test_verifier_run_numpy_deterministic tests/unit/test_verifier.py::test_verifier_run_numpy_no_crash -v`
Expected: FAIL — templates don't generate numpy strategies yet

- [ ] **Step 3: Update DETERMINISTIC and NO_CRASH templates**

Replace both templates in `forge/verifier/orchestrator.py`. The key changes are:
1. Import `hypothesis.extra.numpy as hnp` and `numpy as np` in the generated test
2. Import and call `needs_numpy_strategy` from `forge.verifier.numpy_detect`
3. Extend `_strategy_for_annotation` to check for numpy annotations
4. Add a second pass: if no annotations matched numpy but the function body uses numpy ops, re-check unannotated params with heuristic

Replace the DETERMINISTIC template (line 87-122) with:

```python
    PropertyKind.DETERMINISTIC: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}
        import inspect
        import typing

        _NUMPY_AVAILABLE = False
        try:
            import numpy as np
            from hypothesis.extra import numpy as hnp
            from forge.verifier.numpy_detect import needs_numpy_strategy
            _NUMPY_AVAILABLE = True
        except ImportError:
            pass

        def _strategy_for_annotation(ann, param_name=None, fn_body="", imports=set()):
            if ann is int or ann is inspect.Parameter.empty:
                # Check numpy heuristic for unannotated params
                if ann is inspect.Parameter.empty and _NUMPY_AVAILABLE:
                    ann_str = None
                    if needs_numpy_strategy(ann_str, fn_body, imports):
                        return hnp.arrays(
                            dtype=np.float64,
                            shape=hnp.array_shapes(min_dims=1, max_dims=2, min_side=1, max_side=50),
                            elements=st.floats(min_value=-100, max_value=100, allow_nan=False, allow_infinity=False),
                        )
                return st.integers(min_value=-100, max_value=100)
            if ann is float:
                return st.floats(min_value=-100, max_value=100, allow_nan=False)
            if ann is str:
                return st.text(max_size=20)
            if ann is bool:
                return st.booleans()
            origin = getattr(ann, '__origin__', None)
            if origin is list:
                args = getattr(ann, '__args__', (int,))
                return st.lists(_strategy_for_annotation(args[0]), max_size=10)
            # Check annotation string for numpy types
            if _NUMPY_AVAILABLE:
                ann_str = getattr(ann, '__name__', str(ann)) if ann is not inspect.Parameter.empty else None
                if ann_str and needs_numpy_strategy(ann_str, "", set()):
                    return hnp.arrays(
                        dtype=np.float64,
                        shape=hnp.array_shapes(min_dims=1, max_dims=2, min_side=1, max_side=50),
                        elements=st.floats(min_value=-100, max_value=100, allow_nan=False, allow_infinity=False),
                    )
            return st.integers(min_value=-100, max_value=100)

        sig = inspect.signature({fn})
        hints = typing.get_type_hints({fn})
        # Read function source to detect numpy ops for heuristic
        _fn_source = ""
        _fn_imports = set()
        try:
            _fn_source = inspect.getsource({fn})
            _mod = inspect.getmodule({fn})
            if _mod:
                import importlib
                _src = importlib.util.find_spec(_mod.__name__)
                if _src and _src.origin:
                    with open(_src.origin) as _f:
                        _content = _f.read()
                    import re as _re
                    for _m in _re.findall(r'^import (\\w+)', _content, _re.MULTILINE):
                        _fn_imports.add(_m)
                    for _m in _re.findall(r'^from (\\w+)', _content, _re.MULTILINE):
                        _fn_imports.add(_m)
        except (OSError, TypeError):
            pass

        param_strategies = {{}}
        for name, param in sig.parameters.items():
            ann = hints.get(name, param.annotation)
            param_strategies[name] = _strategy_for_annotation(ann, name, _fn_source, _fn_imports)

        @settings(max_examples=200)
        @given(st.fixed_dictionaries(param_strategies))
        def test_deterministic(kwargs):
            r1 = {fn}(**kwargs)
            r2 = {fn}(**kwargs)
            if _NUMPY_AVAILABLE and isinstance(r1, np.ndarray):
                import numpy.testing
                numpy.testing.assert_array_equal(r1, r2)
            else:
                assert r1 == r2, f"Non-deterministic: {{r1}} != {{r2}}"
    """),
```

Replace the NO_CRASH template (line 124-160) with the same `_strategy_for_annotation` and numpy support — only the test function body differs:

```python
    PropertyKind.NO_CRASH: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}
        import inspect
        import typing

        _NUMPY_AVAILABLE = False
        try:
            import numpy as np
            from hypothesis.extra import numpy as hnp
            from forge.verifier.numpy_detect import needs_numpy_strategy
            _NUMPY_AVAILABLE = True
        except ImportError:
            pass

        def _strategy_for_annotation(ann, param_name=None, fn_body="", imports=set()):
            if ann is int or ann is inspect.Parameter.empty:
                if ann is inspect.Parameter.empty and _NUMPY_AVAILABLE:
                    ann_str = None
                    if needs_numpy_strategy(ann_str, fn_body, imports):
                        return hnp.arrays(
                            dtype=np.float64,
                            shape=hnp.array_shapes(min_dims=1, max_dims=2, min_side=1, max_side=50),
                            elements=st.floats(min_value=-100, max_value=100, allow_nan=False, allow_infinity=False),
                        )
                return st.integers(min_value=-100, max_value=100)
            if ann is float:
                return st.floats(min_value=-100, max_value=100, allow_nan=False)
            if ann is str:
                return st.text(max_size=20)
            if ann is bool:
                return st.booleans()
            origin = getattr(ann, '__origin__', None)
            if origin is list:
                args = getattr(ann, '__args__', (int,))
                return st.lists(_strategy_for_annotation(args[0]), max_size=10)
            if _NUMPY_AVAILABLE:
                ann_str = getattr(ann, '__name__', str(ann)) if ann is not inspect.Parameter.empty else None
                if ann_str and needs_numpy_strategy(ann_str, "", set()):
                    return hnp.arrays(
                        dtype=np.float64,
                        shape=hnp.array_shapes(min_dims=1, max_dims=2, min_side=1, max_side=50),
                        elements=st.floats(min_value=-100, max_value=100, allow_nan=False, allow_infinity=False),
                    )
            return st.integers(min_value=-100, max_value=100)

        sig = inspect.signature({fn})
        hints = typing.get_type_hints({fn})
        _fn_source = ""
        _fn_imports = set()
        try:
            _fn_source = inspect.getsource({fn})
            _mod = inspect.getmodule({fn})
            if _mod:
                import importlib
                _src = importlib.util.find_spec(_mod.__name__)
                if _src and _src.origin:
                    with open(_src.origin) as _f:
                        _content = _f.read()
                    import re as _re
                    for _m in _re.findall(r'^import (\\w+)', _content, _re.MULTILINE):
                        _fn_imports.add(_m)
                    for _m in _re.findall(r'^from (\\w+)', _content, _re.MULTILINE):
                        _fn_imports.add(_m)
        except (OSError, TypeError):
            pass

        param_strategies = {{}}
        for name, param in sig.parameters.items():
            ann = hints.get(name, param.annotation)
            param_strategies[name] = _strategy_for_annotation(ann, name, _fn_source, _fn_imports)

        @settings(max_examples=200)
        @given(st.fixed_dictionaries(param_strategies))
        def test_no_crash(kwargs):
            try:
                {fn}(**kwargs)
            except Exception as e:
                raise AssertionError(f"Crashed with: {{e}}")
    """),
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_verifier.py -v`
Expected: All tests PASS (existing + 3 new)

- [ ] **Step 5: Run full test suite to check no regressions**

Run: `python -m pytest -v`
Expected: All tests PASS

- [ ] **Step 6: Commit**

```bash
git add forge/verifier/orchestrator.py tests/unit/test_verifier.py
git commit -m "feat: numpy-aware hypothesis strategies for DETERMINISTIC and NO_CRASH tests"
```

### Task 4: End-to-end numpy verification test

**Files:**
- Modify: `tests/unit/test_pipeline.py`

- [ ] **Step 1: Write failing e2e test**

Add to `tests/unit/test_pipeline.py`:

```python
def test_pipeline_numpy_functions(fixtures_dir):
    """Pipeline should verify numpy functions with array strategies."""
    path = fixtures_dir / "python" / "numpy_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path)
    assert "lrelu" in result.report
    assert "sigmoid" in result.report
    # Pure numpy functions should have properties checked
    assert "PASSED" in result.report
```

- [ ] **Step 2: Run test to verify it fails (or passes — this is integration)**

Run: `python -m pytest tests/unit/test_pipeline.py::test_pipeline_numpy_functions -v`
Expected: Should PASS if Tasks 1-3 are correct. If it fails, debug.

- [ ] **Step 3: Commit**

```bash
git add tests/unit/test_pipeline.py
git commit -m "test: add pipeline integration test for numpy function verification"
```

---

## Chunk 2: LLM-Assisted Fixes

### Task 5: Config — add LLM section

**Files:**
- Modify: `forge/config.py`
- Create: `tests/unit/test_config_llm.py`

- [ ] **Step 1: Write failing test for LLM config**

Create `tests/unit/test_config_llm.py`:

```python
from pathlib import Path

from forge.config import ForgeConfig


def test_default_llm_config():
    config = ForgeConfig.load(Path("/nonexistent/forge.toml"))
    assert config.llm_model == "claude-sonnet-4-6"
    assert config.llm_max_attempts == 3
    assert config.llm_enabled is True


def test_llm_config_from_toml(tmp_path):
    toml_path = tmp_path / "forge.toml"
    toml_path.write_text("""\
[forge]
version = "0.1.0"

[verify]
max_examples = 500

[llm]
model = "claude-opus-4-6"
max_attempts = 5
enabled = false
""")
    config = ForgeConfig.load(toml_path)
    assert config.llm_model == "claude-opus-4-6"
    assert config.llm_max_attempts == 5
    assert config.llm_enabled is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_config_llm.py -v`
Expected: FAIL with `AttributeError: 'ForgeConfig' object has no attribute 'llm_model'`

- [ ] **Step 3: Implement LLM config fields**

Edit `forge/config.py` — add three fields to `ForgeConfig` and parse `[llm]` section:

```python
"""Load forge.toml configuration."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ForgeConfig:
    max_examples: int = 500
    timeout_seconds: int = 60
    llm_model: str = "claude-sonnet-4-6"
    llm_max_attempts: int = 3
    llm_enabled: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> ForgeConfig:
        if path is None:
            path = Path("forge.toml")
        if not path.exists():
            return cls()
        with open(path, "rb") as f:
            data = tomllib.load(f)
        verify = data.get("verify", {})
        llm = data.get("llm", {})
        return cls(
            max_examples=verify.get("max_examples", 500),
            timeout_seconds=verify.get("timeout_seconds", 60),
            llm_model=llm.get("model", "claude-sonnet-4-6"),
            llm_max_attempts=llm.get("max_attempts", 3),
            llm_enabled=llm.get("enabled", True),
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_config_llm.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add forge/config.py tests/unit/test_config_llm.py
git commit -m "feat: add LLM config section to ForgeConfig"
```

### Task 6: Prompt templates

**Files:**
- Create: `forge/fixers/prompt.py`
- Create: `tests/unit/test_prompt.py`

- [ ] **Step 1: Write failing tests for prompt building**

Create `tests/unit/test_prompt.py`:

```python
from forge.fixers.prompt import build_system_prompt, build_user_prompt_minimal, build_user_prompt_rich


def test_system_prompt_is_string():
    prompt = build_system_prompt()
    assert isinstance(prompt, str)
    assert "Forge" in prompt
    assert "function" in prompt.lower()


def test_minimal_user_prompt_contains_function():
    prompt = build_user_prompt_minimal(
        function_source="def add(a, b):\n    return a + b",
        property_name="DETERMINISTIC",
        error_message="Non-deterministic: 3 != 4",
        counterexample="a=1, b=2",
    )
    assert "def add(a, b)" in prompt
    assert "DETERMINISTIC" in prompt
    assert "Non-deterministic" in prompt


def test_rich_user_prompt_contains_context():
    prompt = build_user_prompt_rich(
        function_source="def add(a, b):\n    return a + b",
        property_name="DETERMINISTIC",
        error_message="Non-deterministic: 3 != 4",
        counterexample="a=1, b=2",
        imports=["import math", "import os"],
        related_functions=["def helper():\n    pass"],
        full_test_output="FAILED test_deterministic - assert 3 == 4",
    )
    assert "def add(a, b)" in prompt
    assert "import math" in prompt
    assert "def helper" in prompt
    assert "FAILED" in prompt


def test_rich_with_gate_feedback():
    prompt = build_user_prompt_rich(
        function_source="def add(a, b):\n    return a + b",
        property_name="DETERMINISTIC",
        error_message="Non-deterministic: 3 != 4",
        counterexample="a=1, b=2",
        gate_feedback="mypy: error: Incompatible return type",
    )
    assert "mypy" in prompt
    assert "Incompatible return type" in prompt
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_prompt.py -v`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Implement prompt templates**

Create `forge/fixers/prompt.py`:

```python
"""Prompt templates for LLM-assisted fixes."""

from __future__ import annotations


def build_system_prompt() -> str:
    return (
        "You are Forge, an automated code repair tool. "
        "You receive a Python function that fails a formal property test. "
        "Your job is to return a corrected version of the function that passes the test.\n\n"
        "Rules:\n"
        "- Return ONLY the corrected function inside a ```python code fence\n"
        "- Do not add explanations, comments about changes, or any text outside the code fence\n"
        "- Preserve the function signature (name, parameters, return type) exactly\n"
        "- Preserve the docstring if one exists\n"
        "- Make the minimal change needed to fix the failing property\n"
        "- Do not introduce new dependencies or imports inside the function"
    )


def build_user_prompt_minimal(
    function_source: str,
    property_name: str,
    error_message: str,
    counterexample: str | None = None,
) -> str:
    parts = [
        f"## Failing property: {property_name}\n",
        f"## Error:\n{error_message}\n",
    ]
    if counterexample:
        parts.append(f"## Counterexample:\n{counterexample}\n")
    parts.append(f"## Function:\n```python\n{function_source}\n```\n")
    parts.append("Return the corrected function.")
    return "\n".join(parts)


def build_user_prompt_rich(
    function_source: str,
    property_name: str,
    error_message: str,
    counterexample: str | None = None,
    imports: list[str] | None = None,
    related_functions: list[str] | None = None,
    full_test_output: str | None = None,
    gate_feedback: str | None = None,
) -> str:
    parts = [
        f"## Failing property: {property_name}\n",
        f"## Error:\n{error_message}\n",
    ]
    if counterexample:
        parts.append(f"## Counterexample:\n{counterexample}\n")
    if imports:
        parts.append(f"## File imports:\n```python\n" + "\n".join(imports) + "\n```\n")
    if related_functions:
        parts.append("## Related functions:\n")
        for fn in related_functions:
            parts.append(f"```python\n{fn}\n```\n")
    if full_test_output:
        parts.append(f"## Full test output:\n```\n{full_test_output}\n```\n")
    if gate_feedback:
        parts.append(f"## Previous fix attempt failed safety gates:\n{gate_feedback}\n")
    parts.append(f"## Function:\n```python\n{function_source}\n```\n")
    parts.append("Return the corrected function.")
    return "\n".join(parts)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_prompt.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/prompt.py tests/unit/test_prompt.py
git commit -m "feat: add prompt templates for LLM-assisted fixes"
```

### Task 7: LLM fixer core

**Files:**
- Create: `forge/fixers/llm_fixer.py`
- Create: `tests/unit/test_llm_fixer.py`

- [ ] **Step 1: Write failing tests with mocked API**

Create `tests/unit/test_llm_fixer.py`:

```python
from unittest.mock import MagicMock, patch

import pytest

from forge.fixers.llm_fixer import LLMFixer, LLMFixResult
from forge.verifier.orchestrator import VerificationResult, VerificationStatus
from forge.intent.property import FormalProperty, PropertyKind


@pytest.fixture
def mock_anthropic():
    """Mock the anthropic client."""
    with patch("forge.fixers.llm_fixer.anthropic") as mock:
        client = MagicMock()
        mock.Anthropic.return_value = client
        # Simulate a response with a code fence
        response = MagicMock()
        response.content = [MagicMock()]
        response.content[0].text = (
            "```python\n"
            "def add(a: int, b: int) -> int:\n"
            '    """Add two numbers."""\n'
            "    return a + b\n"
            "```"
        )
        client.messages.create.return_value = response
        yield client


def test_llm_fixer_not_available_without_key():
    """LLMFixer should report unavailable when no API key."""
    with patch.dict("os.environ", {}, clear=True):
        with patch("forge.fixers.llm_fixer.anthropic", None):
            fixer = LLMFixer()
            assert fixer.available is False


def test_llm_fixer_parses_code_fence(mock_anthropic):
    fixer = LLMFixer()
    result = fixer._call_llm("system", "user")
    assert "def add" in result
    assert "```" not in result


def test_llm_fixer_fix_returns_result(mock_anthropic):
    fixer = LLMFixer()
    verification = VerificationResult(
        status=VerificationStatus.FAILED,
        property=FormalProperty(
            kind=PropertyKind.DETERMINISTIC,
            description="same input same output",
            function_name="add",
        ),
        message="Non-deterministic: 3 != 4",
        counterexample="a=1, b=2",
    )
    result = fixer.fix(
        function_source="def add(a: int, b: int) -> int:\n    return a + b",
        verification_result=verification,
        file_path="test.py",
        line_start=1,
        line_end=2,
    )
    assert isinstance(result, LLMFixResult)
    assert result.fixed_source is not None
    assert "def add" in result.fixed_source


def test_llm_fixer_creates_patch(mock_anthropic):
    fixer = LLMFixer()
    verification = VerificationResult(
        status=VerificationStatus.FAILED,
        property=FormalProperty(
            kind=PropertyKind.DETERMINISTIC,
            description="same input same output",
            function_name="add",
        ),
        message="Non-deterministic",
    )
    result = fixer.fix(
        function_source="def add(a, b):\n    return a + b",
        verification_result=verification,
        file_path="test.py",
        line_start=1,
        line_end=2,
    )
    patch = result.to_patch()
    assert patch is not None
    assert patch.strategy.name == "LLM_ASSISTED"
    assert patch.confidence == 0.7
    assert patch.rule_id.startswith("LLM-")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_llm_fixer.py -v`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Implement LLMFixer**

Create `forge/fixers/llm_fixer.py`:

```python
"""LLM-assisted code fixer using Claude API."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from forge.fixers.prompt import (
    build_system_prompt,
    build_user_prompt_minimal,
    build_user_prompt_rich,
)
from forge.patcher.patch import FixStrategy, Patch, PatchKind
from forge.verifier.orchestrator import VerificationResult

try:
    import anthropic
except ImportError:
    anthropic = None


@dataclass
class LLMFixResult:
    fixed_source: str | None
    attempts: int
    model: str
    error: str | None = None

    def to_patch(
        self,
        file_path: str | None = None,
        line_start: int = 0,
        line_end: int = 0,
        old_source: str = "",
    ) -> Patch | None:
        if self.fixed_source is None:
            return None
        return Patch(
            file=file_path or "",
            line_start=line_start,
            line_end=line_end,
            old_code=old_source,
            new_code=self.fixed_source,
            rule_id=f"LLM-{self.model}",
            description=f"LLM-assisted fix (model: {self.model}, attempts: {self.attempts})",
            kind=PatchKind.CORRECTNESS,
            strategy=FixStrategy.LLM_ASSISTED,
            confidence=0.7,
        )


class LLMFixer:
    """Fix code using Claude API with iterative refinement."""

    def __init__(
        self,
        model: str = "claude-sonnet-4-6",
        max_attempts: int = 3,
    ):
        self._model = model
        self._max_attempts = max_attempts
        self._client = None
        if anthropic is not None and os.environ.get("ANTHROPIC_API_KEY"):
            self._client = anthropic.Anthropic()

    @property
    def available(self) -> bool:
        return self._client is not None

    def fix(
        self,
        function_source: str,
        verification_result: VerificationResult,
        file_path: str,
        line_start: int,
        line_end: int,
        imports: list[str] | None = None,
        related_functions: list[str] | None = None,
    ) -> LLMFixResult:
        if not self.available:
            return LLMFixResult(
                fixed_source=None, attempts=0, model=self._model,
                error="LLM fixer unavailable (no API key or anthropic not installed)",
            )

        prop_name = verification_result.property.kind.name
        error_msg = verification_result.message
        counterexample = verification_result.counterexample
        system_prompt = build_system_prompt()
        gate_feedback = None

        for attempt in range(1, self._max_attempts + 1):
            if attempt == 1:
                user_prompt = build_user_prompt_minimal(
                    function_source=function_source,
                    property_name=prop_name,
                    error_message=error_msg,
                    counterexample=counterexample,
                )
            else:
                user_prompt = build_user_prompt_rich(
                    function_source=function_source,
                    property_name=prop_name,
                    error_message=error_msg,
                    counterexample=counterexample,
                    imports=imports,
                    related_functions=related_functions,
                    full_test_output=error_msg,
                    gate_feedback=gate_feedback,
                )

            fixed = self._call_llm(system_prompt, user_prompt)
            if fixed is None:
                continue

            return LLMFixResult(
                fixed_source=fixed,
                attempts=attempt,
                model=self._model,
            )

        return LLMFixResult(
            fixed_source=None, attempts=self._max_attempts, model=self._model,
            error=f"All {self._max_attempts} attempts failed",
        )

    def _call_llm(self, system_prompt: str, user_prompt: str) -> str | None:
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=4096,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            text = response.content[0].text
            return self._extract_code(text)
        except Exception:
            return None

    def _extract_code(self, text: str) -> str | None:
        match = re.search(r"```python\n(.*?)```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        match = re.search(r"```\n(.*?)```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_llm_fixer.py -v`
Expected: All 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add forge/fixers/llm_fixer.py tests/unit/test_llm_fixer.py
git commit -m "feat: add LLM fixer with Claude API integration and iterative retry"
```

### Task 8: Pipeline integration — add LLM fix step

**Files:**
- Modify: `forge/pipeline.py`
- Modify: `forge/cli.py`

- [ ] **Step 1: Write failing test for pipeline with LLM fixer**

Add to `tests/unit/test_pipeline.py`:

```python
from unittest.mock import patch, MagicMock


def test_pipeline_skips_llm_when_no_key(fixtures_dir):
    """Pipeline should run without LLM when no API key is set."""
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    # Even without API key, pipeline should complete
    result = pipeline.run(path)
    assert isinstance(result.report, str)


def test_pipeline_respects_no_llm_flag(fixtures_dir):
    """Pipeline should skip LLM fixes when no_llm=True."""
    path = fixtures_dir / "python" / "pure_functions.py"
    pipeline = Pipeline()
    result = pipeline.run(path, no_llm=True)
    assert isinstance(result.report, str)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/unit/test_pipeline.py::test_pipeline_respects_no_llm_flag -v`
Expected: FAIL with `TypeError: run() got an unexpected keyword argument 'no_llm'`

- [ ] **Step 3: Update Pipeline to support LLM fixes**

Edit `forge/pipeline.py` — add `no_llm` parameter to `run()` and `_run_file()`, add LLM fix step after rule-based fixes:

Add to imports at top:
```python
from forge.fixers.llm_fixer import LLMFixer
```

Update `Pipeline.__init__`:
```python
    def __init__(self):
        self._parser = PythonParser()
        self._to_uir = PythonToUIR()
        self._intent = IntentExtractor()
        self._verifier = Verifier()
        self._gate_runner = GateRunner()
        self._report = ReportGenerator()
        self._rule_engine = RuleEngine()
        self._scanner = ProjectScanner()
        self._applicator = PatchApplicator()
        self._llm_fixer = LLMFixer()
```

Update `run()` signature:
```python
    def run(
        self,
        path: Path,
        accept: bool = False,
        dry_run: bool = False,
        no_llm: bool = False,
    ) -> PipelineResult:
```

Update `_run_project()` to pass `no_llm`:
```python
    def _run_project(
        self, directory: Path, accept: bool, dry_run: bool, no_llm: bool = False
    ) -> PipelineResult:
        ...
        for file_path in files:
            result = self._run_file(file_path, accept=accept, dry_run=dry_run, no_llm=no_llm)
```

Update `_run_file()` — add after Step 5 (rule-based fix detection), before Step 6:

```python
    def _run_file(
        self, path: Path, accept: bool, dry_run: bool, no_llm: bool = False
    ) -> PipelineResult:
        ...

        # Step 5.5: LLM-assisted fixes for failed verifications
        llm_patches = []
        if not no_llm and self._llm_fixer.available:
            source = path.read_text()
            source_lines = source.splitlines(keepends=True)
            for fr in function_reports:
                for vr in fr.results:
                    if vr.status == VerificationStatus.FAILED:
                        # Find the function source from parsed functions
                        parsed_fn = next(
                            (pf for pf in parsed_functions if pf.name == fr.name),
                            None,
                        )
                        if parsed_fn is None:
                            continue
                        result = self._llm_fixer.fix(
                            function_source=parsed_fn.source_text,
                            verification_result=vr,
                            file_path=str(path),
                            line_start=parsed_fn.start_line,
                            line_end=parsed_fn.end_line,
                            imports=list(self._parser.last_imports) if self._parser.last_imports else None,
                        )
                        patch = result.to_patch(
                            file_path=str(path),
                            line_start=parsed_fn.start_line,
                            line_end=parsed_fn.end_line,
                            old_source=parsed_fn.source_text,
                        )
                        if patch is not None:
                            llm_patches.append(patch)

        all_patches = patches + llm_patches

        # Step 6: Apply fixes if requested (use all_patches instead of patches)
        apply_results = []
        if all_patches and (accept or dry_run):
            apply_results = self._applicator.apply_with_gates(
                all_patches, dry_run=dry_run
            )

        # Step 7: Generate report (use all_patches)
        report = self._report.generate(
            file_path=str(path),
            function_reports=function_reports,
            gate_summary=gate_summary,
            patches=all_patches,
            apply_results=apply_results if apply_results else None,
        )

        return PipelineResult(
            report=report,
            patches=all_patches,
            apply_results=apply_results,
        )
```

- [ ] **Step 4: Update CLI with --no-llm flag**

Edit `forge/cli.py` — add `--no-llm` option to `verify` command:

```python
@main.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--accept", is_flag=True, help="Apply fixes that pass safety gates.")
@click.option("--dry-run", is_flag=True, help="Report fixes without applying them.")
@click.option("--no-llm", is_flag=True, help="Skip LLM-assisted fixes.")
def verify(path: str, accept: bool, dry_run: bool, no_llm: bool):
    """Verify a Python file or directory."""
    from forge.pipeline import Pipeline

    file_path = Path(path)
    if file_path.is_file() and file_path.suffix != ".py":
        click.echo("Error: Only Python files (.py) are supported", err=True)
        raise SystemExit(1)

    click.echo(f"Verifying {file_path}...")
    click.echo()

    pipeline = Pipeline()
    result = pipeline.run(file_path, accept=accept, dry_run=dry_run, no_llm=no_llm)
    click.echo(result.report)

    if result.patches and not accept and not dry_run:
        n = len(result.patches)
        click.echo(f"\n{n} fix(es) available. Run with --accept to apply or --dry-run to preview.")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_pipeline.py -v`
Expected: All tests PASS

- [ ] **Step 6: Run full test suite**

Run: `python -m pytest -v`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add forge/pipeline.py forge/cli.py tests/unit/test_pipeline.py
git commit -m "feat: integrate LLM fixer into pipeline with --no-llm flag"
```

### Task 9: Report — distinguish fix sources

**Files:**
- Modify: `forge/utils/report.py`

- [ ] **Step 1: Write failing test**

Add to `tests/unit/test_report.py` (read it first to see existing patterns):

```python
def test_report_distinguishes_fix_sources():
    from forge.patcher.patch import FixStrategy, Patch, PatchKind

    rule_patch = Patch(
        file="test.py", line_start=1, line_end=2,
        old_code="old", new_code="new",
        rule_id="FORGE-R001", description="rule fix",
        strategy=FixStrategy.RULE_BASED,
    )
    llm_patch = Patch(
        file="test.py", line_start=5, line_end=6,
        old_code="old2", new_code="new2",
        rule_id="LLM-claude-sonnet-4-6", description="LLM fix",
        strategy=FixStrategy.LLM_ASSISTED,
        confidence=0.7,
    )
    gen = ReportGenerator()
    report = gen.generate(
        file_path="test.py",
        function_reports=[],
        gate_summary={},
        patches=[rule_patch, llm_patch],
    )
    assert "Rule" in report or "FORGE-R001" in report
    assert "LLM" in report
```

- [ ] **Step 2: Run test to verify current behavior**

Run: `python -m pytest tests/unit/test_report.py::test_report_distinguishes_fix_sources -v`
Expected: May pass already since rule_id contains "LLM". If so, enhance the test to check for explicit source labels.

- [ ] **Step 3: Update report to label fix sources**

Edit `forge/utils/report.py` — in the "Proposed Fixes" section, add a source label:

Find this line (around line 120):
```python
                lines.append(f"- **[{p.rule_id}]** `{p.file}:{p.line_start}` — {p.description}")
```

Replace with:
```python
                source_label = "Rule" if p.strategy == FixStrategy.RULE_BASED else "LLM"
                lines.append(f"- **[{source_label}: {p.rule_id}]** `{p.file}:{p.line_start}` — {p.description}")
```

Add import at top of `report.py`:
```python
from forge.patcher.patch import FixStrategy
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/unit/test_report.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add forge/utils/report.py tests/unit/test_report.py
git commit -m "feat: report distinguishes rule vs LLM fix sources"
```

### Task 10: Version bump and dependency update

**Files:**
- Modify: `pyproject.toml`
- Modify: `forge/__init__.py`
- Modify: `forge/cli.py` — update init template
- Modify: `tests/e2e/test_cli.py`

- [ ] **Step 1: Update pyproject.toml**

Change version to `"0.3.0"` on line 3.

Add optional dependency group after `dependencies`:
```toml
[project.optional-dependencies]
llm = ["anthropic>=0.40"]
```

Add `numpy` to dev dependencies for testing:
```toml
[dependency-groups]
dev = [
    "pytest>=8.0",
    "hypothesis>=6.100",
    "mypy>=1.10",
    "ruff>=0.5",
    "numpy>=2.0",
]
```

- [ ] **Step 2: Update forge/__init__.py**

Change `__version__ = "0.2.0"` to `__version__ = "0.3.0"`

- [ ] **Step 3: Update CLI init template**

In `forge/cli.py`, update the `init` command's template to include `[llm]` section:

```python
    config_path.write_text("""\
[forge]
version = "0.1.0"

[verify]
max_examples = 500
timeout_seconds = 60

[llm]
model = "claude-sonnet-4-6"
max_attempts = 3
enabled = true
""")
```

- [ ] **Step 4: Update version test**

In `tests/e2e/test_cli.py`, change `assert "0.2.0" in result.output` to `assert "0.3.0" in result.output`

- [ ] **Step 5: Install new dependencies**

Run: `uv sync` (or `pip install -e ".[llm]"` and `pip install numpy`)

- [ ] **Step 6: Run full test suite**

Run: `python -m pytest -v`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml forge/__init__.py forge/cli.py tests/e2e/test_cli.py
git commit -m "chore: bump to v0.3.0, add anthropic optional dep, numpy dev dep"
```
