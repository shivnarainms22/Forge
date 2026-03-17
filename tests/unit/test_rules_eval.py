from forge.fixers.rules import unsafe_eval


def test_detects_eval_on_variable():
    source = '''def run(code_str: str) -> None:
    result = eval(code_str)
    print(result)
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 1
    assert patches[0].confidence == 0.9


def test_detects_exec_on_variable():
    source = '''def execute(script: str) -> None:
    exec(script)
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 1


def test_ignores_eval_on_literal():
    source = '''def constant() -> int:
    return eval("1 + 2")
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 0


def test_ignores_eval_on_fstring_literal():
    source = '''def compute(x):
    return eval(f"{x} + 1")
'''
    patches = unsafe_eval.detect(source, "test.py")
    assert len(patches) == 1  # f-strings are NOT safe
