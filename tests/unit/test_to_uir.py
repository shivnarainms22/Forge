from pathlib import Path

from forge.lang.python.parser import PythonParser
from forge.lang.python.to_uir import PythonToUIR
from forge.lang.uir import Purity, TypeKind


def _parse_and_convert(fixtures_dir: Path, filename: str):
    path = fixtures_dir / "python" / filename
    parser = PythonParser()
    parsed = parser.parse(path)
    converter = PythonToUIR()
    return converter.convert(parsed, imports=parser.last_imports)


def test_pure_function_detected(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "pure_functions.py")
    add_fn = next(f for f in functions if f.name == "add")
    assert add_fn.purity == Purity.PURE


def test_impure_function_detected(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "impure_functions.py")
    read_fn = next(f for f in functions if f.name == "read_file")
    assert read_fn.purity == Purity.SIDE_EFFECTING


def test_global_mutation_is_side_effecting(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "impure_functions.py")
    fn = next(f for f in functions if f.name == "increment_counter")
    assert fn.purity == Purity.SIDE_EFFECTING


def test_print_is_side_effecting(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "impure_functions.py")
    fn = next(f for f in functions if f.name == "log_message")
    assert fn.purity == Purity.SIDE_EFFECTING


def test_type_mapping_int(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "pure_functions.py")
    add_fn = next(f for f in functions if f.name == "add")
    assert add_fn.return_type.kind == TypeKind.INT
    assert add_fn.params[0].type.kind == TypeKind.INT


def test_type_mapping_list(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "pure_functions.py")
    fn = next(f for f in functions if f.name == "merge_sort")
    assert fn.return_type.kind == TypeKind.LIST
    assert fn.return_type.params[0].kind == TypeKind.INT


def test_type_mapping_optional(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "impure_functions.py")
    fn = next(f for f in functions if f.name == "get_env")
    assert fn.return_type.kind == TypeKind.OPTIONAL
    assert fn.return_type.nullable is True


def test_type_mapping_none_return(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "impure_functions.py")
    fn = next(f for f in functions if f.name == "log_message")
    assert fn.return_type.kind == TypeKind.VOID


def test_docstring_preserved(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "pure_functions.py")
    fn = next(f for f in functions if f.name == "add")
    assert fn.docstring == "Add two numbers."


def test_source_location_preserved(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "pure_functions.py")
    fn = next(f for f in functions if f.name == "add")
    assert fn.source_start > 0
    assert fn.source_end > fn.source_start


def test_mixed_file_purity(fixtures_dir):
    functions = _parse_and_convert(fixtures_dir, "mixed_file.py")
    double_fn = next(f for f in functions if f.name == "double")
    load_fn = next(f for f in functions if f.name == "load_config")
    max_fn = next(f for f in functions if f.name == "max_of_three")
    assert double_fn.purity == Purity.PURE
    assert load_fn.purity == Purity.SIDE_EFFECTING
    assert max_fn.purity == Purity.PURE
