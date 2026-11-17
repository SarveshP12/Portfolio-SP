"""AnthropicProvider behaviour against the real SDK with a mocked HTTP transport (no network)."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

import anthropic
import httpx2
import pytest

from app.llm.anthropic_provider import AnthropicProvider, validate_schema
from app.llm.base import LLMError

SCHEMA = {
    "type": "object",
    "properties": {"answer": {"type": "string"}, "level": {"type": "string", "enum": ["a", "b"]}},
    "required": ["answer", "level"],
    "additionalProperties": False,
}
SECRET_PROMPT = "PROMPT-CANARY-do-not-log"
FAKE_KEY = "sk-ant-api03-" + "x" * 40


def message(text: str, stop: str = "end_turn") -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 11, "output_tokens": 7},
    }


def error(status: int, kind: str, msg: str = "x", headers: dict | None = None) -> httpx2.Response:
    return httpx2.Response(
        status,
        json={"type": "error", "error": {"type": kind, "message": msg}},
        headers={"request-id": "req_test", **(headers or {})},
    )


def provider(responses: list[Callable[[httpx2.Request], httpx2.Response]], **kw) -> tuple[AnthropicProvider, list]:
    seen: list[httpx2.Request] = []
    sleeps: list[float] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return responses[min(len(seen) - 1, len(responses) - 1)](request)

    p = AnthropicProvider(
        model="claude-opus-5-5",
        effort="high",
        api_key=FAKE_KEY,
        max_retries=kw.pop("retries", 3),
        backoff_base=1.0,
        backoff_max=8.0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)),
        sleep=sleeps.append,
        **kw,
    )
    return p, [seen, sleeps]


def ok(text: str, stop: str = "end_turn") -> Callable[[httpx2.Request], httpx2.Response]:
    return lambda _r: httpx2.Response(200, json=message(text, stop), headers={"request-id": "req_ok"})


def call(p: AnthropicProvider):
    return p.generate_json(system="sys", prompt=SECRET_PROMPT, schema=SCHEMA, max_tokens=100)


def test_success_sends_expected_request():
    p, (seen, sleeps) = provider([ok('{"answer": "hi", "level": "a"}')])
    result = call(p)
    assert result.data == {"answer": "hi", "level": "a"} and result.usage.output_tokens == 7
    body = json.loads(seen[0].content)
    assert body["model"] == "claude-opus-5-5" and body["output_config"]["format"]["schema"] == SCHEMA
    assert body["fallbacks"] == "default" and "thinking" not in body
    auth = seen[0].headers.get("x-api-key") or seen[0].headers.get("authorization", "")
    assert FAKE_KEY in auth and sleeps == []  # the key from config/env is what authenticates


def test_rate_limit_retries_with_backoff_and_retry_after():
    p, (seen, sleeps) = provider(
        [
            lambda _r: error(429, "rate_limit_error", headers={"retry-after": "5"}),
            lambda _r: error(529, "overloaded_error"),
            ok('{"answer": "ok", "level": "b"}'),
        ]
    )
    assert call(p).data["answer"] == "ok"
    assert len(seen) == 3 and sleeps[0] >= 5 and 2 <= sleeps[1] <= 8


def test_outage_gives_up_after_max_retries():
    p, (seen, sleeps) = provider([lambda _r: error(500, "api_error")], retries=2)
    with pytest.raises(LLMError, match="gave up after 3 attempts"):
        call(p)
    assert len(seen) == 3 and len(sleeps) == 2
    assert sleeps[1] >= sleeps[0] * 1.5  # exponential


def test_connection_error_is_retried():
    calls = {"n": 0}

    def flaky(request: httpx2.Request) -> httpx2.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx2.ConnectError("boom", request=request)
        return httpx2.Response(200, json=message('{"answer": "x", "level": "a"}'))

    p, (seen, sleeps) = provider([flaky])
    assert call(p).data["answer"] == "x" and len(sleeps) == 1


@pytest.mark.parametrize(
    ("status", "kind", "msg", "expected"),
    [
        (401, "authentication_error", "invalid x-api-key", "credentials"),
        (403, "permission_error", "nope", "permission"),
        (404, "not_found_error", "model: nope", "was not found"),
        (400, "invalid_request_error", "prompt is too long: 2000000 tokens > 1000000 maximum", "context window"),
        (400, "invalid_request_error", "messages: bad", "rejected the request"),
    ],
)
def test_non_retryable_errors(status, kind, msg, expected):
    p, (seen, sleeps) = provider([lambda _r: error(status, kind, msg)])
    with pytest.raises(LLMError, match=expected):
        call(p)
    assert len(seen) == 1 and sleeps == []


@pytest.mark.parametrize(
    ("text", "stop", "expected"),
    [
        ("not json", "end_turn", "not valid JSON"),
        ("[1, 2]", "end_turn", "not a JSON object"),
        ('{"answer": 3, "level": "a"}', "end_turn", "did not match the schema"),
        ('{"answer": "x", "level": "zzz"}', "end_turn", "did not match the schema"),
        ('{"answer": "x", "level": "a", "extra": 1}', "end_turn", "did not match the schema"),
        ('{"answer": "x"', "max_tokens", "cut off"),
        ("", "refusal", "declined"),
        ("   ", "end_turn", "no text"),
    ],
)
def test_malformed_outputs_are_rejected(text, stop, expected):
    p, _ = provider([ok(text, stop)])
    with pytest.raises(LLMError, match=expected):
        call(p)


def test_logs_never_contain_key_or_prompt(caplog):
    caplog.set_level(logging.DEBUG)
    p, _ = provider([lambda _r: error(429, "rate_limit_error"), ok('{"answer": "hi", "level": "a"}')])
    call(p)
    text = "\n".join(f"{r.getMessage()} {r.__dict__}" for r in caplog.records)
    assert "anthropic request completed" in text and "req_ok" in text
    assert FAKE_KEY not in text and SECRET_PROMPT not in text


def test_validate_schema_unit():
    assert validate_schema({"answer": "x", "level": "a"}, SCHEMA) == []
    assert validate_schema({"level": "a"}, SCHEMA) == ["$: missing 'answer'"]
    nested = {"type": "array", "items": {"type": "integer"}}
    assert validate_schema([1, True], nested) == ["$[1]: expected integer"]
