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
