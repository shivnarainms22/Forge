"""Walk a project directory and find Python files to verify."""

from __future__ import annotations

from pathlib import Path

# Directories to always skip
SKIP_DIRS = {
    "__pycache__", ".git", ".hg", ".svn",
    "node_modules", ".venv", "venv", ".env",
    ".tox", ".mypy_cache", ".pytest_cache",
    ".ruff_cache", ".hypothesis",
    "dist", "build", ".eggs", "*.egg-info",
    ".forge",
}


class ProjectScanner:
    """Scan a project directory for Python files."""

    def __init__(self, skip_dirs: set[str] | None = None):
        self._skip_dirs = skip_dirs or SKIP_DIRS

    def scan(self, path: Path) -> list[Path]:
        """Return all .py files under path, sorted by path."""
        path = path.resolve()
        if path.is_file():
            return [path] if path.suffix == ".py" else []

        files = []
        for child in sorted(path.rglob("*.py")):
            if self._should_skip(child, path):
                continue
            files.append(child)
        return files

    def _should_skip(self, file_path: Path, root: Path) -> bool:
        """Check if file is in a directory we should skip."""
        try:
            rel = file_path.relative_to(root)
        except ValueError:
            return False
        for part in rel.parts[:-1]:  # check directory components
            if part in self._skip_dirs:
                return True
            # Handle wildcard patterns like *.egg-info
            for pattern in self._skip_dirs:
                if "*" in pattern and part.endswith(pattern.lstrip("*")):
                    return True
        return False
