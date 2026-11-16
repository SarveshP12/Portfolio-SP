"""Claude (Anthropic API) implementation of LLMProvider, via the official `anthropic` SDK.

- Structured outputs (`output_config.format` with a JSON schema) guarantee the
  response text is schema-valid JSON.
- Adaptive thinking is always on for Claude Opus 5.5; depth is set with
  `output_config.effort`.
- Server-side refusal fallbacks are enabled (`fallbacks="default"`), so a
  policy decline is retried on a fallback model inside the same call; a
  refusal from the whole chain is surfaced as LLMError.
"""

from __future__ import annotations

import json
from typing import Any

import anthropic

from app.llm.base import LLMError, LLMResult, LLMUsage

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider:
    def __init__(self, *, model: str, effort: str, api_key: str | None = None, timeout: float = 600.0) -> None:
        self._model = model
        self._effort = effort
        # With no explicit key the SDK resolves ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / an `ant auth login` profile.
        self._client = anthropic.Anthropic(api_key=api_key or None, timeout=timeout, max_retries=2)

    @property
    def name(self) -> str:
        return f"anthropic/{self._model}"

    def generate_json(self, *, system: str, prompt: str, schema: dict[str, Any], max_tokens: int) -> LLMResult:
        params: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
            "output_config": {"effort": self._effort, "format": {"type": "json_schema", "schema": schema}},
            "betas": [FALLBACK_BETA],
            "fallbacks": "default",
        }
        try:
            response = self._client.beta.messages.create(**params)
        except anthropic.AuthenticationError as exc:
            raise LLMError("Anthropic API rejected the credentials (check ANTHROPIC_API_KEY).") from exc
        except anthropic.PermissionDeniedError as exc:
            raise LLMError("Anthropic API key lacks permission for this model.") from exc
        except anthropic.NotFoundError as exc:
            raise LLMError(f"Model '{self._model}' was not found.") from exc
        except anthropic.RateLimitError as exc:
            raise LLMError("Anthropic API rate limit reached; try again later.") from exc
        except anthropic.BadRequestError as exc:
            raise LLMError(f"Anthropic API rejected the request: {exc.message}"[:300]) from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Anthropic API error {exc.status_code}.") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API.") from exc

        if response.stop_reason == "refusal":
            raise LLMError("The model declined to generate this section.")
        if response.stop_reason == "max_tokens":
            raise LLMError("The model output was cut off (max_tokens reached).")
        text = next((b.text for b in response.content if b.type == "text"), None)
        if not text:
            raise LLMError("The model returned no text output.")
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise LLMError("The model output was not valid JSON.") from exc
        if not isinstance(data, dict):
            raise LLMError("The model output was not a JSON object.")
        usage = LLMUsage(
            input_tokens=getattr(response.usage, "input_tokens", 0) or 0,
            output_tokens=getattr(response.usage, "output_tokens", 0) or 0,
        )
        return LLMResult(data=data, model=response.model, usage=usage)
