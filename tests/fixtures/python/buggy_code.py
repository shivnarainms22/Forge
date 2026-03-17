"""Intentionally buggy Python code for testing fix rules R003-R008."""

import os


def fetch_user(user_id: int | None) -> str:
    """R003: Missing None check — user_id could be None."""
    return f"user_{user_id.strip()}"


def average(total: float, count: int) -> float:
    """R004: Unguarded division — count could be zero."""
    return total / count


def process_data(items: list[int]) -> list[int]:
    """R005: Unused variable — temp is assigned but never used."""
    temp = len(items)
    result = [x * 2 for x in items]
    return result


API_KEY = "sk-proj-abc123def456ghi789jkl012mno345pqr678"


def connect(url: str) -> None:
    """R006: Hardcoded secret — API key in variable."""
    password = "super_secret_password_12345"
    token = "ghp_1234567890abcdefghijklmnopqrstuvwxyz"
    print(f"Connecting to {url}")


def classify(value: int) -> str:
    """R007: Missing return in branch — else branch has no return."""
    if value > 0:
        return "positive"
    elif value < 0:
        return "negative"


def run_user_code(code_str: str) -> None:
    """R008: Unsafe eval — eval on user input."""
    result = eval(code_str)
    print(result)


def safe_eval_example() -> int:
    """R008 negative case — eval on a string literal is safe."""
    return eval("1 + 2")
