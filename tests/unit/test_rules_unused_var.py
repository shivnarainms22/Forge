from forge.fixers.rules import unused_var


def test_detects_unused_assignment():
    source = '''def process(items):
    temp = len(items)
    result = [x * 2 for x in items]
    return result
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 1
    assert "temp" in patches[0].description
    assert patches[0].confidence == 0.6


def test_ignores_used_variable():
    source = '''def process(items):
    count = len(items)
    return count * 2
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_underscore_prefix():
    source = '''def process(items):
    _ignored = len(items)
    return items
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_augmented_assignment():
    source = '''def process(items):
    total = 0
    for x in items:
        total += x
    return total
'''
    patches = unused_var.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_var_used_by_closure():
    src = "def outer():\n    cfg = load()\n    def inner():\n        return cfg\n    return inner\n"
    assert unused_var.detect(src, "test.py") == []


def test_ignores_global_declared():
    src = "def f():\n    global COUNT\n    COUNT = 1\n"
    assert unused_var.detect(src, "test.py") == []


def test_findings_are_not_auto_fixable():
    p = unused_var.detect("def f(xs):\n    t = len(xs)\n    return 1\n", "test.py")[0]
    assert p.auto_fixable is False
