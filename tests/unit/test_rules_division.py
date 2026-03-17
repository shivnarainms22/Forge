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
