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


def test_ignores_method_named_eval():
    src = "def f(m, obj, cmd):\n    m.eval()\n    obj.exec(cmd)\n    return 1\n"
    assert unsafe_eval.detect(src, "test.py") == []


def test_detects_zero_arg_eval():
    assert len(unsafe_eval.detect("def f():\n    return eval()\n", "test.py")) == 1


def test_handles_nested_parens():
    assert len(unsafe_eval.detect("def f(g, x):\n    return eval(g(x))\n", "test.py")) == 1


def test_findings_are_not_auto_fixable():
    p = unsafe_eval.detect("def f(c):\n    return eval(c)\n", "test.py")[0]
    assert p.auto_fixable is False
