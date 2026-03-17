"""LLM-assisted code fixer using Claude API."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from forge.fixers.prompt import (
    build_system_prompt,
    build_user_prompt_minimal,
    build_user_prompt_rich,
)
from forge.patcher.patch import FixStrategy, Patch, PatchKind
from forge.verifier.orchestrator import VerificationResult

try:
    import anthropic
except ImportError:
    anthropic = None


@dataclass
class LLMFixResult:
    fixed_source: str | None
    attempts: int
    model: str
    error: str | None = None

    def to_patch(
        self,
        file_path: str | None = None,
        line_start: int = 0,
        line_end: int = 0,
        old_source: str = "",
    ) -> Patch | None:
        if self.fixed_source is None:
            return None
        return Patch(
            file=file_path or "",
            line_start=line_start,
            line_end=line_end,
            old_code=old_source,
            new_code=self.fixed_source,
            rule_id=f"LLM-{self.model}",
            description=f"LLM-assisted fix (model: {self.model}, attempts: {self.attempts})",
            kind=PatchKind.CORRECTNESS,
            strategy=FixStrategy.LLM_ASSISTED,
            confidence=0.7,
        )


class LLMFixer:
    """Fix code using Claude API with iterative refinement."""

    def __init__(
        self,
        model: str = "claude-sonnet-4-6",
        max_attempts: int = 3,
    ):
        self._model = model
        self._max_attempts = max_attempts
        self._client = None
        if anthropic is not None and os.environ.get("ANTHROPIC_API_KEY"):
            self._client = anthropic.Anthropic()

    @property
    def available(self) -> bool:
        return self._client is not None

    def fix(
        self,
        function_source: str,
        verification_result: VerificationResult,
        file_path: str,
        line_start: int,
        line_end: int,
        imports: list[str] | None = None,
        related_functions: list[str] | None = None,
    ) -> LLMFixResult:
        if not self.available:
            return LLMFixResult(
                fixed_source=None, attempts=0, model=self._model,
                error="LLM fixer unavailable (no API key or anthropic not installed)",
            )

        prop_name = verification_result.property.kind.name
        error_msg = verification_result.message
        counterexample = verification_result.counterexample
        system_prompt = build_system_prompt()
        gate_feedback = None

        for attempt in range(1, self._max_attempts + 1):
            if attempt == 1:
                user_prompt = build_user_prompt_minimal(
                    function_source=function_source,
                    property_name=prop_name,
                    error_message=error_msg,
                    counterexample=counterexample,
                )
            else:
                user_prompt = build_user_prompt_rich(
                    function_source=function_source,
                    property_name=prop_name,
                    error_message=error_msg,
                    counterexample=counterexample,
                    imports=imports,
                    related_functions=related_functions,
                    full_test_output=error_msg,
                    gate_feedback=gate_feedback,
                )

            fixed = self._call_llm(system_prompt, user_prompt)
            if fixed is None:
                continue

            return LLMFixResult(
                fixed_source=fixed,
                attempts=attempt,
                model=self._model,
            )

        return LLMFixResult(
            fixed_source=None, attempts=self._max_attempts, model=self._model,
            error=f"All {self._max_attempts} attempts failed",
        )

    def _call_llm(self, system_prompt: str, user_prompt: str) -> str | None:
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=4096,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            text = response.content[0].text
            return self._extract_code(text)
        except Exception:
            return None

    def _extract_code(self, text: str) -> str | None:
        match = re.search(r"```python\n(.*?)```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        match = re.search(r"```\n(.*?)```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return None
