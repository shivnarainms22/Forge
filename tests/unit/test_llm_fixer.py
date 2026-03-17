from unittest.mock import MagicMock, patch

import pytest

from forge.fixers.llm_fixer import LLMFixer, LLMFixResult
from forge.verifier.orchestrator import VerificationResult, VerificationStatus
from forge.intent.property import FormalProperty, PropertyKind


@pytest.fixture
def mock_anthropic():
    """Mock the anthropic client."""
    with patch("forge.fixers.llm_fixer.anthropic") as mock:
        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"}):
            client = MagicMock()
            mock.Anthropic.return_value = client
            # Simulate a response with a code fence
            response = MagicMock()
            response.content = [MagicMock()]
            response.content[0].text = (
                "```python\n"
                "def add(a: int, b: int) -> int:\n"
                '    \"\"\"Add two numbers.\"\"\"\n'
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
    patch = result.to_patch(
        file_path="test.py",
        line_start=1,
        line_end=2,
        old_source="def add(a, b):\n    return a + b",
    )
    assert patch is not None
    assert patch.strategy.name == "LLM_ASSISTED"
    assert patch.confidence == 0.7
    assert patch.rule_id.startswith("LLM-")
