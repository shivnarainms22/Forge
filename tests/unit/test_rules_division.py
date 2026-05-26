from forge.fixers.rules import division_guard


def test_detects_unguarded_division():
    source = '''def average(total: float, count: int) -> float:
    return total / count
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.7
    assert "count" in patches[0].description or "zero" in patches[0].description.lower()


def test_detects_floor_division():
    source = '''def split(total: int, parts: int) -> int:
    return total // parts
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 1


def test_detects_modulo():
    source = '''def remainder(a: int, b: int) -> int:
    return a % b
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_guarded_division():
    source = '''def average(total: float, count: int) -> float:
    if count == 0:
        return 0.0
    return total / count
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_literal_divisor():
    source = '''def half(x: int) -> float:
    return x / 2
'''
    patches = division_guard.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_division_inside_string_or_comment():
    src = 'def f(a):\n    note = "compute a / b"  # ratio = x / y\n    return note\n'
    assert division_guard.detect(src, "test.py") == []


def test_ignores_percent_string_formatting():
    src = 'def g(name):\n    return "hello %s" % name\n'
    assert division_guard.detect(src, "test.py") == []


def test_detects_division_in_nested_function():
    src = "def outer(a, b):\n    def inner():\n        return a / b\n    return inner\n"
    assert len(division_guard.detect(src, "test.py")) == 1


def test_findings_are_not_auto_fixable():
    p = division_guard.detect("def f(a, b):\n    return a / b\n", "test.py")[0]
    assert p.auto_fixable is False
