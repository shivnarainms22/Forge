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

        def _strategy_for_annotation(ann):
            if ann is int or ann is inspect.Parameter.empty:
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
            return st.integers(min_value=-100, max_value=100)

        sig = inspect.signature({fn})
        hints = typing.get_type_hints({fn})
        param_strategies = {{}}
        for name, param in sig.parameters.items():
            ann = hints.get(name, param.annotation)
            param_strategies[name] = _strategy_for_annotation(ann)

        @settings(max_examples=200)
        @given(st.fixed_dictionaries(param_strategies))
        def test_deterministic(kwargs):
            r1 = {fn}(**kwargs)
            r2 = {fn}(**kwargs)
            assert r1 == r2, f"Non-deterministic: {{r1}} != {{r2}}"
    """),

    PropertyKind.NO_CRASH: textwrap.dedent("""\
        from hypothesis import given, settings
        from hypothesis import strategies as st
        from {module} import {fn}
        import inspect
        import typing

        def _strategy_for_annotation(ann):
            if ann is int or ann is inspect.Parameter.empty:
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
            return st.integers(min_value=-100, max_value=100)

        sig = inspect.signature({fn})
        hints = typing.get_type_hints({fn})
        param_strategies = {{}}
        for name, param in sig.parameters.items():
            ann = hints.get(name, param.annotation)
            param_strategies[name] = _strategy_for_annotation(ann)

        @settings(max_examples=200)
        @given(st.fixed_dictionaries(param_strategies))
        def test_no_crash(kwargs):
            try:
                {fn}(**kwargs)
            except Exception as e:
                raise AssertionError(f"Crashed with: {{e}}")
    """),
}


class Verifier:
    """Verify formal properties via hypothesis testing."""

    def generate_test_code(self, prop: FormalProperty, module_path: str) -> str:
        template = TEST_TEMPLATES.get(prop.kind)
        if not template:
            return f"# No test template for {prop.kind}"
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
