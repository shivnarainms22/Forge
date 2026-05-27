from collections import Counter

from forge.safety.gate_runner import (
    Diagnostic,
    DiagnosticSet,
    GateResult,
    GateRunner,
    GateStatus,
)


def test_gate_result_all_passed():
    result = GateResult(gates={
        "type_check": GateStatus.PASSED,
        "lint": GateStatus.PASSED,
    })
    assert result.all_passed()


def test_gate_result_has_failure():
    result = GateResult(gates={
        "type_check": GateStatus.PASSED,
        "lint": GateStatus.FAILED,
    })
    assert not result.all_passed()
    assert result.failed_gates() == ["lint"]


def test_gate_result_with_messages():
    result = GateResult(
        gates={"type_check": GateStatus.FAILED},
        messages={"type_check": "error: Missing return type"},
    )
    assert result.messages["type_check"] == "error: Missing return type"


def test_gate_runner_on_clean_file(fixtures_dir):
    runner = GateRunner()
    path = fixtures_dir / "python" / "pure_functions.py"
    result = runner.run(path)
    assert isinstance(result, GateResult)
    assert "type_check" in result.gates
    assert "lint" in result.gates


def test_parse_mypy_diagnostics_drops_line():
    out = (
        'x.py:10: error: "int" has no attribute "strip"  [attr-defined]\n'
        "x.py:35: error: Missing return statement  [return]\n"
        "x.py:35: note: some note\n"
        "Found 2 errors in 1 file (checked 1 source file)\n"
    )
    diags = GateRunner._parse_mypy(out)
    assert Diagnostic("mypy", "attr-defined", '"int" has no attribute "strip"') in diags
    assert Diagnostic("mypy", "return", "Missing return statement") in diags
    assert len(diags) == 2  # note + summary line skipped


def test_parse_ruff_diagnostics():
    issues = [{
        "code": "F841",
        "message": "Local variable `temp` is assigned to but never used",
        "location": {"row": 18, "column": 5},
    }]
    diags = GateRunner._parse_ruff(issues)
    assert diags == [
        Diagnostic("ruff", "F841", "Local variable `temp` is assigned to but never used")
    ]


def test_introduced_over_multiset():
    base = DiagnosticSet(counts=Counter([Diagnostic("ruff", "F841", "a")]))
    after = DiagnosticSet(counts=Counter([
        Diagnostic("ruff", "F841", "a"),
        Diagnostic("ruff", "F841", "a"),
    ]))
    assert after.introduced_over(base) == [Diagnostic("ruff", "F841", "a")]


def test_introduced_over_subset_is_empty():
    base = DiagnosticSet(counts=Counter([
        Diagnostic("mypy", "x", "m"), Diagnostic("ruff", "F841", "a"),
    ]))
    after = DiagnosticSet(counts=Counter([Diagnostic("mypy", "x", "m")]))
    assert after.introduced_over(base) == []
