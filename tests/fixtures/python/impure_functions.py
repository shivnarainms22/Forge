"""Impure functions — I/O, mutation, global state."""

import os

counter = 0


def read_file(path: str) -> str:
    """Read a file from disk."""
    with open(path) as f:
        return f.read()


def increment_counter() -> int:
    """Modify global state."""
    global counter
    counter += 1
    return counter


def log_message(msg: str) -> None:
    """Print to stdout."""
    print(f"[LOG] {msg}")


def get_env(key: str) -> str | None:
    """Read environment variable."""
    return os.environ.get(key)
