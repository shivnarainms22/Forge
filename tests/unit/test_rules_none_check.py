from forge.fixers.rules import none_check


def test_detects_optional_param_without_guard():
    source = '''def fetch(user_id: int | None) -> str:
    return f"user_{user_id.strip()}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 1
    assert "if user_id is None:" in patches[0].new_code
    assert patches[0].confidence == 0.8


def test_detects_optional_syntax():
    source = '''from typing import Optional
def process(data: Optional[str]) -> str:
    return data.upper()
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_already_guarded():
    source = '''def fetch(user_id: int | None) -> str:
    if user_id is None:
        return "unknown"
    return f"user_{user_id}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_non_optional():
    source = '''def fetch(user_id: int) -> str:
    return f"user_{user_id}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 0


def test_skips_optional_param_with_none_default():
    source = '''def greet(name: str | None = None) -> str:
    return f"hi {name}"
'''
    assert none_check.detect(source, "test.py") == []


def test_handles_async_and_multiline_signature():
    source = '''async def fetch(
    user_id: int | None,
) -> str:
    return f"{user_id}"
'''
    patches = none_check.detect(source, "test.py")
    assert len(patches) == 1
    assert "if user_id is None:" in patches[0].new_code
