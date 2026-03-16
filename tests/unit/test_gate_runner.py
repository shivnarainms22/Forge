from forge.safety.gate_runner import GateResult, GateRunner, GateStatus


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
