"""Functions with specific properties for testing intent extraction and verification."""


def normalize_text(text: str) -> str:
    """Normalize whitespace — idempotent."""
    return " ".join(text.split())


def flatten_list(xs: list[list[int]]) -> list[int]:
    """Flatten nested lists — idempotent on flat input is tricky, skip for now."""
    result = []
    for sublist in xs:
        result.extend(sublist)
    return result


def add_values(a: int, b: int) -> int:
    """Add two values — commutative."""
    return a + b


def merge_sets(a: list[int], b: list[int]) -> list[int]:
    """Merge two lists into sorted unique — commutative."""
    return sorted(set(a) | set(b))


def encode_text(text: str) -> str:
    """Simple ROT13 encode."""
    result = []
    for ch in text:
        if "a" <= ch <= "z":
            result.append(chr((ord(ch) - ord("a") + 13) % 26 + ord("a")))
        elif "A" <= ch <= "Z":
            result.append(chr((ord(ch) - ord("A") + 13) % 26 + ord("A")))
        else:
            result.append(ch)
    return "".join(result)


def decode_text(text: str) -> str:
    """Simple ROT13 decode (same as encode for ROT13)."""
    return encode_text(text)


def double_each(xs: list[int]) -> list[int]:
    """Double each element — length preserved."""
    return [x * 2 for x in xs]


def transform_values(data: dict[str, int]) -> dict[str, int]:
    """Double all values — keys preserved."""
    return {k: v * 2 for k, v in data.items()}


def unique_items(xs: list[int]) -> list[int]:
    """Remove duplicates preserving order."""
    seen = set()
    result = []
    for x in xs:
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result
