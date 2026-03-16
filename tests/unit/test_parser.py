from pathlib import Path

from forge.lang.python.parser import PythonParser


def test_parse_finds_all_functions(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    names = [f.name for f in functions]
    assert "add" in names
    assert "merge_sort" in names
    assert "_merge" in names
    assert "clamp" in names
    assert "fibonacci" in names


def test_parse_extracts_params(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    add_fn = next(f for f in functions if f.name == "add")
    assert len(add_fn.params) == 2
    assert add_fn.params[0] == ("a", "int")
    assert add_fn.params[1] == ("b", "int")


def test_parse_extracts_return_type(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    add_fn = next(f for f in functions if f.name == "add")
    assert add_fn.return_type == "int"


def test_parse_extracts_docstring(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    add_fn = next(f for f in functions if f.name == "add")
    assert add_fn.docstring == "Add two numbers."


def test_parse_extracts_body_text(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    add_fn = next(f for f in functions if f.name == "add")
    assert "return a + b" in add_fn.body_text


def test_parse_extracts_source_lines(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    add_fn = next(f for f in functions if f.name == "add")
    assert add_fn.start_line > 0
    assert add_fn.end_line > add_fn.start_line


def test_parse_complex_type_annotations(fixtures_dir):
    path = fixtures_dir / "python" / "pure_functions.py"
    parser = PythonParser()
    functions = parser.parse(path)
    merge_fn = next(f for f in functions if f.name == "merge_sort")
    assert merge_fn.params[0] == ("xs", "list[int]")
    assert merge_fn.return_type == "list[int]"


def test_parse_extracts_imports(fixtures_dir):
    path = fixtures_dir / "python" / "impure_functions.py"
    parser = PythonParser()
    parser.parse(path)
    assert "os" in parser.last_imports


def test_parse_no_functions(tmp_path):
    """Parsing a file with no functions returns empty list."""
    f = tmp_path / "empty.py"
    f.write_text("x = 1\ny = 2\n")
    parser = PythonParser()
    functions = parser.parse(f)
    assert functions == []
