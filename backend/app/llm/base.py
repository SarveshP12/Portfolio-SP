"""Provider-independent LLM interface.

The documentation engine only needs one capability: given a system prompt, a
user prompt (a compact evidence fact sheet) and a JSON schema, return a JSON
object that conforms to the schema. Any provider that can do that implements
`LLMProvider`; the rest of the code never imports a vendor SDK.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class LLMError(Exception):
    """Provider failure the caller should record (network, auth, quota, refusal, invalid output)."""


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class LLMResult:
    data: dict[str, Any]
    model: str
    usage: LLMUsage


class LLMProvider(Protocol):
    @property
    def name(self) -> str:
        """Stable identifier recorded on generated documentation, e.g. 'anthropic/claude-opus-5-5'."""
        ...

    def generate_json(self, *, system: str, prompt: str, schema: dict[str, Any], max_tokens: int) -> LLMResult:
        """Return an object conforming to `schema`. Raise LLMError on any failure."""
        ...
