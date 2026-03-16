"""Load forge.toml configuration."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ForgeConfig:
    max_examples: int = 500
    timeout_seconds: int = 60

    @classmethod
    def load(cls, path: Path | None = None) -> ForgeConfig:
        if path is None:
            path = Path("forge.toml")
        if not path.exists():
            return cls()
        with open(path, "rb") as f:
            data = tomllib.load(f)
        verify = data.get("verify", {})
        return cls(
            max_examples=verify.get("max_examples", 500),
            timeout_seconds=verify.get("timeout_seconds", 60),
        )
