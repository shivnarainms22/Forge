"""Forge CLI — verify and harden LLM-generated code."""

from pathlib import Path

import click

from forge import __version__


@click.group()
@click.version_option(version=__version__)
def main():
    """Forge — verify and harden LLM-generated code."""
    pass


@main.command()
@click.argument("path", type=click.Path(exists=True))
@click.option("--accept", is_flag=True, help="Apply fixes that pass safety gates.")
@click.option("--dry-run", is_flag=True, help="Report fixes without applying them.")
@click.option("--no-llm", is_flag=True, help="Skip LLM-assisted fixes.")
def verify(path: str, accept: bool, dry_run: bool, no_llm: bool):
    """Verify a Python file or directory."""
    from forge.pipeline import Pipeline

    file_path = Path(path)
    if file_path.is_file() and file_path.suffix != ".py":
        click.echo("Error: Only Python files (.py) are supported", err=True)
        raise SystemExit(1)

    click.echo(f"Verifying {file_path}...")
    click.echo()

    pipeline = Pipeline()
    result = pipeline.run(file_path, accept=accept, dry_run=dry_run, no_llm=no_llm)
    click.echo(result.report)

    if result.patches and not accept and not dry_run:
        n = len(result.patches)
        click.echo(f"\n{n} fix(es) available. Run with --accept to apply or --dry-run to preview.")


@main.command()
@click.argument("path", type=click.Path(exists=True))
def diff(path: str):
    """Show pending fixes for a file or directory."""
    from forge.fixers.rule_engine import RuleEngine
    from forge.input.project_scanner import ProjectScanner
    from forge.patcher.applicator import PatchApplicator

    file_path = Path(path)
    engine = RuleEngine()
    applicator = PatchApplicator()

    if file_path.is_dir():
        scanner = ProjectScanner()
        files = scanner.scan(file_path)
    else:
        files = [file_path]

    all_patches = []
    for f in files:
        all_patches.extend(engine.scan(f))

    if not all_patches:
        click.echo("No fixes to propose.")
        return

    click.echo(applicator.preview_patches(all_patches))
    click.echo(f"\n{len(all_patches)} fix(es) available. Run `forge verify {path} --accept` to apply.")


@main.command()
@click.argument("path", type=click.Path(), default=".")
def init(path: str):
    """Initialize forge.toml in a project directory."""
    target = Path(path)
    config_path = target / "forge.toml" if target.is_dir() else target

    if config_path.exists():
        click.echo(f"forge.toml already exists at {config_path}")
        return

    config_path.write_text("""\
[forge]
version = "0.1.0"

[verify]
max_examples = 500
timeout_seconds = 60

[llm]
model = "claude-sonnet-4-6"
max_attempts = 3
enabled = true
""")
    click.echo(f"Created {config_path}")
