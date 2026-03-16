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
