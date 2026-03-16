from pathlib import Path

from forge.lang.python.toolchain import PythonToolchain


def test_run_mypy(fixtures_dir):
    tc = PythonToolchain()
    result = tc.run_mypy(fixtures_dir / "python" / "pure_functions.py")
    assert result.returncode is not None
    assert isinstance(result.stdout, str)


def test_run_ruff(fixtures_dir):
    tc = PythonToolchain()
    result = tc.run_ruff(fixtures_dir / "python" / "pure_functions.py")
    assert result.returncode is not None
    assert isinstance(result.issues, list)


def test_run_pytest_on_missing_file():
    tc = PythonToolchain()
    result = tc.run_pytest(Path("/nonexistent/test_foo.py"))
    assert result.returncode != 0
