import ast

from forge.fixers.rules import _ast_utils as au


def test_parse_returns_module():
    assert isinstance(au.parse("x = 1\n"), ast.Module)


def test_parse_swallows_syntax_error():
    assert au.parse("def (:\n") is None


def test_iter_functions_includes_async_and_nested():
    tree = au.parse(
        "async def a():\n"
        "    def inner():\n"
        "        return 1\n"
        "    return 2\n"
    )
    names = sorted(f.name for f in au.iter_functions(tree))
    assert names == ["a", "inner"]


def test_is_docstring():
    fn = au.parse('def f():\n    "doc"\n    return 1\n').body[0]
    assert au.is_docstring(fn.body[0])
    assert not au.is_docstring(fn.body[1])


def test_is_optional_annotation_union_and_typing():
    fn = au.parse(
        "from typing import Optional\n"
        "def f(a: int | None, b: Optional[str], c: int): ...\n"
    ).body[1]
    by_name = {a.arg: a.annotation for a in fn.args.args}
    assert au.is_optional_annotation(by_name["a"])
    assert au.is_optional_annotation(by_name["b"])
    assert not au.is_optional_annotation(by_name["c"])


def test_block_terminates():
    def body(src):
        return au.parse(src).body[0].body

    # if/else both return -> terminates
    assert au.block_terminates(body(
        "def f(x):\n    if x:\n        return 1\n    else:\n        return 2\n"))
    # if without else -> falls through
    assert not au.block_terminates(body(
        "def f(x):\n    if x:\n        return 1\n"))
    # try/except both return -> terminates
    assert au.block_terminates(body(
        "def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n"))
    # raise terminates
    assert au.block_terminates(body("def f():\n    raise ValueError()\n"))
    # while True (no break) terminates
    assert au.block_terminates(body("def f():\n    while True:\n        return 1\n"))
