"""Load forge.toml configuration."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ForgeConfig:
    max_examples: int = 500
    timeout_seconds: int = 60
    llm_model: str = "claude-sonnet-4-6"
    llm_max_attempts: int = 3
    llm_enabled: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> ForgeConfig:
        if path is None:
            path = Path("forge.toml")
        if not path.exists():
            return cls()
        with open(path, "rb") as f:
            data = tomllib.load(f)
        verify = data.get("verify", {})
        llm = data.get("llm", {})
        return cls(
            max_examples=verify.get("max_examples", 500),
            timeout_seconds=verify.get("timeout_seconds", 60),
            llm_model=llm.get("model", "claude-sonnet-4-6"),
            llm_max_attempts=llm.get("max_attempts", 3),
            llm_enabled=llm.get("enabled", True),
        )
