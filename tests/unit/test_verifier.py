from forge.intent.property import FormalProperty, PropertyKind
from forge.verifier.orchestrator import VerificationResult, Verifier, VerificationStatus


def test_verifier_generates_sort_test():
    prop = FormalProperty(
        kind=PropertyKind.SORTED_OUTPUT,
        description="output should be sorted",
        function_name="merge_sort",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.pure_functions")
    assert "sorted" in code
    assert "hypothesis" in code or "given" in code


def test_verifier_generates_permutation_test():
    prop = FormalProperty(
        kind=PropertyKind.PERMUTATION,
        description="output is permutation of input",
        function_name="merge_sort",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.pure_functions")
    assert "sorted" in code


def test_verifier_generates_bounded_test():
    prop = FormalProperty(
        kind=PropertyKind.BOUNDED_OUTPUT,
        description="output within bounds",
        function_name="clamp",
        params={"value": "value", "lo": "lower_bound", "hi": "upper_bound"},
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.pure_functions")
    assert "lo" in code or "lower" in code


def test_verifier_generates_deterministic_test():
    prop = FormalProperty(
        kind=PropertyKind.DETERMINISTIC,
        description="same input same output",
        function_name="add",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.pure_functions")
    assert "add" in code


def test_verifier_generates_no_crash_test():
    prop = FormalProperty(
        kind=PropertyKind.NO_CRASH,
        description="should not raise",
        function_name="fibonacci",
    )
    verifier = Verifier()
    code = verifier.generate_test_code(prop, module_path="tests.fixtures.python.pure_functions")
    assert "fibonacci" in code


def test_verifier_run_sort_property():
    prop = FormalProperty(
        kind=PropertyKind.SORTED_OUTPUT,
        description="output should be sorted",
        function_name="merge_sort",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.pure_functions")
    assert result.status == VerificationStatus.PASSED


def test_verifier_run_deterministic():
    prop = FormalProperty(
        kind=PropertyKind.DETERMINISTIC,
        description="same input same output",
        function_name="add",
    )
    verifier = Verifier()
    result = verifier.verify(prop, module_path="tests.fixtures.python.pure_functions")
    assert result.status == VerificationStatus.PASSED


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
