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
def verify(path: str):
    """Verify a Python file."""
    from forge.pipeline import Pipeline

    file_path = Path(path)
    if file_path.suffix != ".py":
        click.echo("Error: Only Python files (.py) are supported in v0.1", err=True)
        raise SystemExit(1)

    click.echo(f"Verifying {file_path}...")
    click.echo()

    pipeline = Pipeline()
    report = pipeline.run(file_path)
    click.echo(report)
