"""Claude (Anthropic API) implementation of LLMProvider, via the official `anthropic` SDK.

- Credentials: ANTHROPIC_API_KEY (or, when unset, whatever the SDK resolves:
  ANTHROPIC_AUTH_TOKEN / an `ant auth login` profile).
- Model, effort, timeout and retry policy come from settings (LLM_* env vars).
- Structured outputs (`output_config.format` with a JSON schema) constrain the
  response; the parsed object is validated against the same schema again here,
  so a malformed or truncated output is rejected instead of trusted.
- Adaptive thinking is always on for Claude Opus 5.5; depth is set with
  `output_config.effort`.
- Server-side refusal fallbacks are enabled (`fallbacks="default"`), so a
  policy decline is retried on a fallback model inside the same call; a
  refusal from the whole chain is surfaced as LLMError.
- Retries: the SDK's own retries are disabled and replaced by an explicit loop
  with exponential backoff + jitter (honouring `retry-after`) for rate limits,
  overload/5xx, timeouts and connection failures. Authentication, permission,
  bad-request and token-limit errors are never retried.
- Logging: one structured record per attempt with model, request id, token
  usage, stop reason and error type. Prompts, responses and keys are never logged.
"""

from __future__ import annotations

import json
import logging
import random
import time
from collections.abc import Callable
from typing import Any

import anthropic

from app.llm.base import LLMError, LLMResult, LLMUsage
from app.logging_config import quiet_third_party_loggers

FALLBACK_BETA = "server-side-fallback-2026-07-01"
log = logging.getLogger("sarvesh_os.llm")
quiet_third_party_loggers()  # the SDK logs request bodies (prompts) at DEBUG


class _Retryable(Exception):
    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


def _retry_after(exc: anthropic.APIStatusError) -> float | None:
    try:
        value = exc.response.headers.get("retry-after")
        return max(0.0, float(value)) if value is not None else None
    except (TypeError, ValueError):
        return None


def validate_schema(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate `value` against the JSON-schema subset the documentation engine uses
    (type, properties, required, additionalProperties, items, enum). Returns problems."""
    problems: list[str] = []
    kind = schema.get("type")
    checks: dict[str, Callable[[Any], bool]] = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
    }
    if kind in checks and not checks[kind](value):
        return [f"{path}: expected {kind}"]
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{path}: value not in enum")
    if kind == "object":
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                problems.append(f"{path}: missing '{req}'")
        for k, v in value.items():
            if k in props:
                problems += validate_schema(v, props[k], f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                problems.append(f"{path}: unexpected '{k}'")
    elif kind == "array" and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            problems += validate_schema(item, schema["items"], f"{path}[{i}]")
    return problems[:20]


class AnthropicProvider:
    def __init__(
        self,
        *,
        model: str,
        effort: str,
        api_key: str | None = None,
        timeout: float = 120.0,
        max_retries: int = 4,
        backoff_base: float = 2.0,
        backoff_max: float = 60.0,
        http_client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._model = model
        self._effort = effort
        self._max_retries = max(0, max_retries)
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._sleep = sleep
        kwargs: dict[str, Any] = {"timeout": timeout, "max_retries": 0}
        if http_client is not None:
            kwargs["http_client"] = http_client
        # With no explicit key the SDK resolves ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / an `ant auth login` profile.
        self._client = anthropic.Anthropic(api_key=api_key or None, **kwargs)

    @property
    def name(self) -> str:
        return f"anthropic/{self._model}"

    def _delay(self, attempt: int, retry_after: float | None) -> float:
        backoff = min(self._backoff_max, self._backoff_base * (2 ** (attempt - 1)))
        backoff += random.uniform(0, backoff / 4)  # noqa: S311 — jitter, not cryptography
        return min(self._backoff_max, max(backoff, retry_after or 0.0))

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
        attempt = 0
        while True:
            attempt += 1
            started = time.monotonic()
            try:
                return self._attempt(params, schema, attempt, started)
            except _Retryable as exc:
                if attempt > self._max_retries:
                    raise LLMError(f"{exc} (gave up after {attempt} attempts)") from exc
                delay = self._delay(attempt, exc.retry_after)
                log.warning(
                    "anthropic request will be retried",
                    extra={
                        "provider": "anthropic",
                        "model": self._model,
                        "attempt": attempt,
                        "error_type": str(exc),
                        "retry_in_s": round(delay, 2),
                    },
                )
                self._sleep(delay)

    def _attempt(self, params: dict[str, Any], schema: dict[str, Any], attempt: int, started: float) -> LLMResult:
        def fail(kind: str, exc: Exception | None = None) -> None:
            log.warning(
                "anthropic request failed",
                extra={
                    "provider": "anthropic",
                    "model": self._model,
                    "attempt": attempt,
                    "error_type": kind,
                    "request_id": getattr(exc, "request_id", None),
                    "duration_ms": int((time.monotonic() - started) * 1000),
                },
            )

        try:
            response = self._client.beta.messages.create(**params)
        except anthropic.AuthenticationError as exc:
            fail("authentication", exc)
            raise LLMError("Anthropic API rejected the credentials (check ANTHROPIC_API_KEY).") from exc
        except anthropic.PermissionDeniedError as exc:
            fail("permission", exc)
            raise LLMError("Anthropic API key lacks permission for this model or feature.") from exc
        except anthropic.NotFoundError as exc:
            fail("not_found", exc)
            raise LLMError(f"Model '{self._model}' was not found (check LLM_MODEL).") from exc
        except anthropic.RateLimitError as exc:
            fail("rate_limit", exc)
            raise _Retryable("Anthropic API rate limit reached", _retry_after(exc)) from exc
        except (anthropic.RequestTooLargeError, anthropic.ContentTooLargeError) as exc:
            fail("request_too_large", exc)
            raise LLMError("The request exceeds the Anthropic API size limit.") from exc
        except anthropic.BadRequestError as exc:
            msg = str(exc.message or "")
            if "prompt is too long" in msg or "context" in msg.lower() and "token" in msg.lower():
                fail("token_limit", exc)
                raise LLMError("The prompt exceeds the model's context window.") from exc
            fail("bad_request", exc)
            raise LLMError(f"Anthropic API rejected the request: {msg}"[:300]) from exc
        except anthropic.APIStatusError as exc:
            fail(f"status_{exc.status_code}", exc)
            if exc.status_code >= 500 or exc.status_code in (408, 409):
                raise _Retryable(f"Anthropic API unavailable ({exc.status_code})", _retry_after(exc)) from exc
            raise LLMError(f"Anthropic API error {exc.status_code}.") from exc
        except anthropic.APITimeoutError as exc:
            fail("timeout", exc)
            raise _Retryable("Anthropic API request timed out") from exc
        except anthropic.APIConnectionError as exc:
            fail("connection", exc)
            raise _Retryable("Could not reach the Anthropic API") from exc

        usage = LLMUsage(
            input_tokens=getattr(response.usage, "input_tokens", 0) or 0,
            output_tokens=getattr(response.usage, "output_tokens", 0) or 0,
        )
        log.info(
            "anthropic request completed",
            extra={
                "provider": "anthropic",
                "model": getattr(response, "model", self._model),
                "attempt": attempt,
                "request_id": getattr(response, "_request_id", None),
                "stop_reason": response.stop_reason,
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "duration_ms": int((time.monotonic() - started) * 1000),
            },
        )

        if response.stop_reason == "refusal":
            raise LLMError("The model declined to generate this section.")
        if response.stop_reason == "max_tokens":
            raise LLMError("The model output was cut off (max_tokens reached); raise LLM_MAX_TOKENS.")
        text = "".join(b.text for b in response.content if getattr(b, "type", None) == "text")
        if not text.strip():
            raise LLMError("The model returned no text output.")
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise LLMError("The model output was not valid JSON.") from exc
        if not isinstance(data, dict):
            raise LLMError("The model output was not a JSON object.")
        problems = validate_schema(data, schema)
        if problems:
            raise LLMError(f"The model output did not match the schema: {'; '.join(problems[:3])}")
        return LLMResult(data=data, model=getattr(response, "model", self._model), usage=usage)
