from click.testing import CliRunner

from forge.cli import main


def test_verify_nonexistent_file():
    runner = CliRunner()
    result = runner.invoke(main, ["verify", "/nonexistent/file.py"])
    assert result.exit_code != 0


def test_version():
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert "0.4.1" in result.output


def test_diff_command(fixtures_dir):
    runner = CliRunner()
    path = str(fixtures_dir / "python" / "fixable_code.py")
    result = runner.invoke(main, ["diff", path])
    assert result.exit_code == 0
    assert "FORGE-R" in result.output


def test_diff_clean_file(fixtures_dir):
    runner = CliRunner()
    path = str(fixtures_dir / "python" / "pure_functions.py")
    result = runner.invoke(main, ["diff", path])
    assert result.exit_code == 0
    assert "No fixes" in result.output


def test_init_command(tmp_path):
    runner = CliRunner()
    result = runner.invoke(main, ["init", str(tmp_path)])
    assert result.exit_code == 0
    assert (tmp_path / "forge.toml").exists()


def test_init_already_exists(tmp_path):
    (tmp_path / "forge.toml").write_text("[forge]\n")
    runner = CliRunner()
    result = runner.invoke(main, ["init", str(tmp_path)])
    assert "already exists" in result.output
