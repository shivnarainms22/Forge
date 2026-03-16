"""Snapshot management — save and restore file state."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FileSnapshot:
    path: Path
    content: str


@dataclass
class Snapshot:
    files: dict[str, FileSnapshot] = field(default_factory=dict)

    def capture(self, path: Path) -> None:
        """Capture current state of a file."""
        key = str(path.resolve())
        self.files[key] = FileSnapshot(
            path=path.resolve(),
            content=path.read_text(),
        )

    def restore(self, path: Path) -> None:
        """Restore a file to its captured state."""
        key = str(path.resolve())
        if key not in self.files:
            raise KeyError(f"No snapshot for {path}")
        snap = self.files[key]
        snap.path.write_text(snap.content)

    def restore_all(self) -> None:
        """Restore all captured files."""
        for snap in self.files.values():
            snap.path.write_text(snap.content)

    def get_content(self, path: Path) -> str | None:
        """Get captured content for a file."""
        key = str(path.resolve())
        snap = self.files.get(key)
        return snap.content if snap else None
