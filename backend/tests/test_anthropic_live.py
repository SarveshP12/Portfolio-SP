"""Live smoke test against the real Anthropic API.

Runs only when ANTHROPIC_API_KEY is set in the environment (it is skipped otherwise,
and a skip is never reported as a pass). It sends one small structured-output request
using the configured LLM_MODEL and validates the parsed result.

    ANTHROPIC_API_KEY=... pytest tests/test_anthropic_live.py -v
"""

from __future__ import annotations

import os

import pytest

from app.llm.anthropic_provider import AnthropicProvider

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"), reason="ANTHROPIC_API_KEY not set — real Anthropic API not verified"
)


def test_live_structured_output():
    provider = AnthropicProvider(
        model=os.environ.get("LLM_MODEL", "claude-opus-5-5"),
        effort="low",
        api_key=os.environ["ANTHROPIC_API_KEY"],
        timeout=120,
        max_retries=2,
    )
    schema = {
        "type": "object",
        "properties": {"capital": {"type": "string"}, "confidence": {"type": "string", "enum": ["high", "low"]}},
        "required": ["capital", "confidence"],
        "additionalProperties": False,
    }
    result = provider.generate_json(
        system="Answer factually.", prompt="What is the capital of France?", schema=schema, max_tokens=2000
    )
    assert "paris" in result.data["capital"].lower()
    assert result.usage.input_tokens > 0 and result.usage.output_tokens > 0
    assert result.model.startswith("claude-")
