"""Pure, type-annotated Python functions for testing."""


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


def merge_sort(xs: list[int]) -> list[int]:
    """Sort a list using merge sort."""
    if len(xs) <= 1:
        return xs
    mid = len(xs) // 2
    left = merge_sort(xs[:mid])
    right = merge_sort(xs[mid:])
    return _merge(left, right)


def _merge(left: list[int], right: list[int]) -> list[int]:
    result: list[int] = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


def clamp(value: int, lo: int, hi: int) -> int:
    """Clamp value between lo and hi."""
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


def fibonacci(n: int) -> int:
    """Return the nth Fibonacci number."""
    if n <= 0:
        return 0
    if n == 1:
        return 1
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b
