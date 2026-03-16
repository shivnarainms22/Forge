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
