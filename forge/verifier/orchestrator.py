"""Verify properties using hypothesis property-based testing."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from forge.intent.property import FormalProperty, PropertyKind


class VerificationStatus(Enum):
    PASSED = auto()
    FAILED = auto()
    ERROR = auto()
    SKIPPED = auto()


@dataclass
class VerificationResult:
    status: VerificationStatus
    property: FormalProperty
    message: str = ""
    counterexample: str | None = None
    examples_tested: int = 0


TEST_TEMPLATES: dict[PropertyKind, str] = {
    PropertyKind.SORTED_OUTPUT: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=500)
        @given(st.lists(st.integers(min_value=-1000, max_value=1000)))
        def test_sorted_output(xs):
            result = {fn}(xs)
            assert result == sorted(result), f"Output not sorted: {{result}}"
    """),

    PropertyKind.PERMUTATION: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=500)
        @given(st.lists(st.integers(min_value=-1000, max_value=1000)))
        def test_permutation(xs):
            result = {fn}(xs)
            assert sorted(result) == sorted(xs), f"Not a permutation: {{result}} vs {{xs}}"
    """),

    PropertyKind.BOUNDED_OUTPUT: textwrap.dedent("""\
        from hypothesis import given, settings, assume
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=500)
        @given(
            st.integers(min_value=-1000, max_value=1000),
            st.integers(min_value=-1000, max_value=1000),
            st.integers(min_value=-1000, max_value=1000),
        )
        def test_bounded(value, lo, hi):
            assume(lo <= hi)
            result = {fn}(value, lo, hi)
            assert lo <= result <= hi, f"{{result}} not in [{{lo}}, {{hi}}]"
    """),

    PropertyKind.SEARCH_RESULT: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}

        @settings(max_examples=500)
        @given(st.lists(st.integers(min_value=-100, max_value=100), min_size=1))
        def test_search_finds_present(xs):
            target = xs[0]
            result = {fn}(sorted(xs), target)
            assert result is not None, f"Should find {{target}} in {{sorted(xs)}}"
    """),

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
                    if needs_numpy_strategy(None, fn_body, imports):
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
                    if needs_numpy_strategy(None, fn_body, imports):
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
}


class Verifier:
    """Verify formal properties via hypothesis testing."""

    def generate_test_code(self, prop: FormalProperty, module_path: str) -> str:
        template = TEST_TEMPLATES.get(prop.kind)
        if not template:
            return f"# No test template for {prop.kind}"
        if prop.kind == PropertyKind.INVERSE_PAIR:
            inverse = prop.params.get("inverse", "")
            return template.format(module=module_path, fn=prop.function_name, inverse=inverse)
        return template.format(module=module_path, fn=prop.function_name)

    def verify(
        self,
        prop: FormalProperty,
        module_path: str,
        project_root: str | Path | None = None,
    ) -> VerificationResult:
        code = self.generate_test_code(prop, module_path)
        if code.startswith("# No test"):
            return VerificationResult(
                status=VerificationStatus.SKIPPED,
                property=prop,
                message="No test template available",
            )

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", prefix="test_forge_", delete=False
        ) as f:
            f.write(code)
            f.flush()
            test_path = Path(f.name)

        # Ensure the project root is on PYTHONPATH so imports resolve
        import os
        env = os.environ.copy()
        root = str(project_root) if project_root else os.getcwd()
        env["PYTHONPATH"] = root + os.pathsep + env.get("PYTHONPATH", "")

        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", str(test_path), "-v", "--tb=short", "-x",
                 "--no-header", "--override-ini=addopts="],
                capture_output=True,
                text=True,
                timeout=60,
                env=env,
            )
            if result.returncode == 0:
                return VerificationResult(
                    status=VerificationStatus.PASSED,
                    property=prop,
                    message="All property tests passed",
                    examples_tested=500,
                )
            else:
                counterexample = self._extract_counterexample(result.stdout + result.stderr)
                return VerificationResult(
                    status=VerificationStatus.FAILED,
                    property=prop,
                    message=result.stdout[-500:] if result.stdout else result.stderr[-500:],
                    counterexample=counterexample,
                )
        except subprocess.TimeoutExpired:
            return VerificationResult(
                status=VerificationStatus.ERROR,
                property=prop,
                message="Test timed out after 60 seconds",
            )
        finally:
            test_path.unlink(missing_ok=True)

    def _extract_counterexample(self, output: str) -> str | None:
        for line in output.split("\n"):
            if "Falsifying example:" in line:
                return line.strip()
        return None
