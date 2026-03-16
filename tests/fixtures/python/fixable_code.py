"""Python code with common fixable issues."""


def process_items(items=[]):
    """Mutable default argument."""
    items.append("processed")
    return items


def divide(a: int, b: int) -> float:
    """Bare except clause."""
    try:
        return a / b
    except:
        return 0.0


def get_name(user) -> str:
    """Missing None check before attribute access."""
    return user.name.upper()


def calculate(data: list[int]) -> int:
    """Multiple issues: bare except + mutable default in helper."""
    try:
        return sum(data)
    except:
        return 0


def make_greeting(name: str, titles=[]) -> str:
    """Another mutable default."""
    titles.append(name)
    return ", ".join(titles)
