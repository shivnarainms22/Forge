from forge.fixers.rules import bare_except, mutable_default


def test_bare_except_detected():
    source = '''def foo():
    try:
        pass
    except:
        pass
'''
    patches = bare_except.detect(source, "test.py")
    assert len(patches) == 1
    assert "except Exception:" in patches[0].new_code


def test_bare_except_ignores_specific():
    source = '''def foo():
    try:
        pass
    except ValueError:
        pass
'''
    patches = bare_except.detect(source, "test.py")
    assert len(patches) == 0


def test_bare_except_multiple():
    source = '''def foo():
    try:
        pass
    except:
        pass
    try:
        pass
    except:
        pass
'''
    patches = bare_except.detect(source, "test.py")
    assert len(patches) == 2


def test_mutable_default_list():
    source = '''def process(items=[]):
    items.append(1)
    return items
'''
    patches = mutable_default.detect(source, "test.py")
    assert len(patches) == 1
    assert "None" in patches[0].new_code
    assert "if items is None:" in patches[0].new_code


def test_mutable_default_dict():
    source = '''def process(data={}):
    data["key"] = 1
    return data
'''
    patches = mutable_default.detect(source, "test.py")
    assert len(patches) == 1
    assert "None" in patches[0].new_code


def test_mutable_default_ignores_immutable():
    source = '''def process(x=0, name="default"):
    return x
'''
    patches = mutable_default.detect(source, "test.py")
    assert len(patches) == 0


def test_mutable_default_with_docstring():
    source = '''def process(items=[]):
    """Process items."""
    items.append(1)
    return items
'''
    patches = mutable_default.detect(source, "test.py")
    assert len(patches) == 1
    assert "None" in patches[0].new_code
