"""Select the configured LLM provider. `LLM_PROVIDER=none` (the default) means
documentation is generated purely from static analysis — still complete and
fully evidenced, just without narrative prose."""

from __future__ import annotations

from collections.abc import Callable

from app.config import Settings
from app.llm.base import LLMProvider

# Tests (or future providers) can register a factory here.
_override: Callable[[], LLMProvider | None] | None = None


def set_provider_override(factory: Callable[[], LLMProvider | None] | None) -> None:
    global _override
    _override = factory


def get_provider(settings: Settings) -> LLMProvider | None:
    if _override is not None:
        return _override()
    provider = settings.llm_provider.strip().lower()
    if provider in ("", "none", "off"):
        return None
    if provider == "anthropic":
        from app.llm.anthropic_provider import AnthropicProvider

        return AnthropicProvider(
            model=settings.llm_model,
            effort=settings.llm_effort,
            api_key=settings.anthropic_api_key or None,
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            backoff_base=settings.llm_backoff_base_seconds,
            backoff_max=settings.llm_backoff_max_seconds,
        )
    raise ValueError(f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Supported: none, anthropic.")
