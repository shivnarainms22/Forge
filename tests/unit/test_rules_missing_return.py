from forge.fixers.rules import missing_return


def test_detects_missing_else_return():
    source = '''def classify(value: int) -> str:
    if value > 0:
        return "positive"
    elif value < 0:
        return "negative"
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.7


def test_ignores_complete_branches():
    source = '''def classify(value: int) -> str:
    if value > 0:
        return "positive"
    else:
        return "non-positive"
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_void_function():
    source = '''def greet(name: str) -> None:
    if name:
        print(f"Hello {name}")
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 0


def test_detects_if_return_no_else():
    source = '''def get_sign(x: int) -> str:
    if x >= 0:
        return "non-negative"
'''
    patches = missing_return.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_try_except_that_returns():
    src = ("def f(x):\n    try:\n        return int(x)\n"
           "    except ValueError:\n        return 0\n")
    assert missing_return.detect(src, "test.py") == []


def test_detects_in_nested_function():
    src = ("def outer(v):\n    def inner(x):\n        if x > 0:\n"
           "            return 1\n    return inner\n")
    assert len(missing_return.detect(src, "test.py")) == 1


def test_ignores_async_complete():
    src = "async def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n"
    assert missing_return.detect(src, "test.py") == []


def test_findings_are_not_auto_fixable():
    src = "def f(x):\n    if x > 0:\n        return 1\n"
    assert missing_return.detect(src, "test.py")[0].auto_fixable is False
