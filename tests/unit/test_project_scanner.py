from pathlib import Path

from forge.input.project_scanner import ProjectScanner


def test_scan_single_file(fixtures_dir):
    scanner = ProjectScanner()
    files = scanner.scan(fixtures_dir / "python" / "pure_functions.py")
    assert len(files) == 1


def test_scan_directory(fixtures_dir):
    scanner = ProjectScanner()
    files = scanner.scan(fixtures_dir / "python")
    assert len(files) >= 3
    names = [f.name for f in files]
    assert "pure_functions.py" in names
    assert "impure_functions.py" in names
    assert "mixed_file.py" in names


def test_scan_skips_pycache(tmp_path):
    (tmp_path / "good.py").write_text("x = 1")
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    (cache / "bad.py").write_text("x = 2")

    scanner = ProjectScanner()
    files = scanner.scan(tmp_path)
    names = [f.name for f in files]
    assert "good.py" in names
    assert "bad.py" not in names


def test_scan_skips_venv(tmp_path):
    (tmp_path / "app.py").write_text("x = 1")
    venv = tmp_path / ".venv" / "lib"
    venv.mkdir(parents=True)
    (venv / "stuff.py").write_text("x = 2")

    scanner = ProjectScanner()
    files = scanner.scan(tmp_path)
    assert len(files) == 1
    assert files[0].name == "app.py"


def test_scan_non_python_file(tmp_path):
    (tmp_path / "readme.md").write_text("hello")
    scanner = ProjectScanner()
    files = scanner.scan(tmp_path / "readme.md")
    assert files == []
