from click.testing import CliRunner

from forge.cli import main


FIXTURES_DIR = "tests/fixtures"


def test_verify_nonexistent_file():
    runner = CliRunner()
    result = runner.invoke(main, ["verify", "/nonexistent/file.py"])
    assert result.exit_code != 0


def test_version():
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert "0.1.0" in result.output
