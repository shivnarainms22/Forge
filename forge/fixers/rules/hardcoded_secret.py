"""Fix hardcoded secrets — detect API keys, passwords, tokens in source code."""

from __future__ import annotations

import re

from forge.patcher.patch import Patch, PatchKind

RULE_ID = "FORGE-R006-hardcoded-secret"
DESCRIPTION = "Hardcoded secret — use environment variable instead"

# Variable names that suggest secrets
SECRET_VAR_NAMES = re.compile(
    r"\b(password|passwd|secret|api_key|apikey|api_secret|token|auth_token|"
    r"access_token|private_key|secret_key)\b",
    re.IGNORECASE,
)

# String patterns that look like secrets
SECRET_PATTERNS = [
    re.compile(r"^sk-[a-zA-Z0-9\-]{20,}$"),
    re.compile(r"^pk-[a-zA-Z0-9\-]{20,}$"),
    re.compile(r"^ghp_[a-zA-Z0-9]{30,}$"),
    re.compile(r"^gho_[a-zA-Z0-9]{30,}$"),
    re.compile(r"^Bearer\s+[a-zA-Z0-9\-_.]{20,}$"),
    re.compile(r"^[a-fA-F0-9]{32,}$"),
]

# Match assignments like: VAR = "string" or var = 'string'
ASSIGN_STRING_RE = re.compile(r"""^(\s*)(\w+)\s*=\s*(["'])(.+?)\3\s*$""")


def detect(source: str, file_path: str) -> list[Patch]:
    """Find hardcoded secrets and propose environment variable replacements."""
    patches = []
    lines = source.splitlines(keepends=True)

    for i, line in enumerate(lines):
        m = ASSIGN_STRING_RE.match(line.rstrip("\n"))
        if not m:
            continue

        indent = m.group(1)
        var_name = m.group(2)
        value = m.group(4)

        is_secret = False

        if SECRET_VAR_NAMES.search(var_name):
            is_secret = True

        if not is_secret:
            for pattern in SECRET_PATTERNS:
                if pattern.match(value):
                    is_secret = True
                    break

        if not is_secret:
            continue

        env_var = var_name.upper()
        new_code = f'{indent}{var_name} = os.environ.get("{env_var}")  # FORGE: was hardcoded secret'

        patches.append(Patch(
            file=file_path,
            line_start=i + 1,
            line_end=i + 1,
            old_code=line.rstrip("\n"),
            new_code=new_code,
            rule_id=RULE_ID,
            description=f"{DESCRIPTION}: {var_name}",
            kind=PatchKind.SECURITY,
            confidence=0.85,
        ))

    return patches
