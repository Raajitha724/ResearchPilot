import asyncio
import json
import logging
import os
import sys
from unittest.mock import patch

import httpx

os.environ["GROQ_API_KEY"] = "gsk_super_secret_test_key_do_not_log"
os.environ["GROQ_MODEL"] = "openai/gpt-oss-120b"
os.environ["GROQ_FAST_MODEL"] = "openai/gpt-oss-20b"
os.environ["GROQ_MAX_RETRIES"] = "3"
os.environ["GROQ_MIN_REQUEST_INTERVAL_SECONDS"] = "0.0"

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.agents.summarization_agent import summarization_agent
from app.core.config import get_settings
from app.services.groq_service import (
    GroqAPIError,
    GroqRateLimitError,
    GroqService,
    _get_retry_delay,
)


class _ListLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(self.format(record))


def _make_response(status_code: int, body: dict, headers: dict | None = None) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        json=body,
        headers=headers or {},
        request=httpx.Request("POST", GroqService.BASE_URL),
    )


async def test_length_retry_and_reasoning_model_payload():
    get_settings.cache_clear()
    svc = GroqService()
    captured_payloads = []
    responses = [
        # First response: gpt-oss-120b burned budget in reasoning -> empty content + finish_reason=length
        _make_response(
            200,
            {
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "length",
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "reasoning": "Internal reasoning trace...",
                        },
                    }
                ],
                "usage": {
                    "prompt_tokens": 120,
                    "completion_tokens": 600,
                    "total_tokens": 720,
                    "completion_tokens_details": {"reasoning_tokens": 600},
                },
            },
        ),
        # Second response (with bumped token budget): valid JSON content
        _make_response(
            200,
            {
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"status": "ok", "summary": "Valid answer"}),
                        },
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 220, "total_tokens": 340},
            },
        ),
    ]

    async def fake_post(self, url, headers=None, json=None):
        captured_payloads.append(dict(json))
        return responses.pop(0)

    log_handler = _ListLogHandler()
    groq_logger = logging.getLogger("researchpilot.groq")
    groq_logger.addHandler(log_handler)
    groq_logger.setLevel(logging.WARNING)

    try:
        with patch.object(httpx.AsyncClient, "post", new=fake_post):
            result = await svc.chat_json(
                system_prompt="Return status JSON.",
                user_prompt="SENSITIVE_DOC_SECRET_TOKEN_XYZ",
                model="openai/gpt-oss-120b",
                max_tokens=600,
            )

        assert result == {"status": "ok", "summary": "Valid answer"}
        assert len(captured_payloads) == 2
        # First call uses reasoning model params
        assert captured_payloads[0]["reasoning_effort"] == "low"
        assert captured_payloads[0]["max_completion_tokens"] == 600
        assert "max_tokens" not in captured_payloads[0]
        # Second call bumped budget safely
        assert captured_payloads[1]["max_completion_tokens"] >= 1600

        joined_logs = "\n".join(log_handler.records)
        assert "finish_reason=length" in joined_logs
        assert "has_reasoning=True" in joined_logs
        assert "gsk_super_secret" not in joined_logs
        assert "SENSITIVE_DOC_SECRET_TOKEN_XYZ" not in joined_logs
        print("[PASS] Length retry with bumped max_completion_tokens & safe diagnostic logging")
    finally:
        groq_logger.removeHandler(log_handler)


async def test_truncated_json_retries_without_repair_call():
    get_settings.cache_clear()
    svc = GroqService()
    call_count = 0
    responses = [
        _make_response(
            200,
            {
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "length",
                        "message": {"role": "assistant", "content": '{"partial": "cut off'},
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 700, "total_tokens": 800},
            },
        ),
        _make_response(
            200,
            {
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": '{"complete": true}'},
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            },
        ),
    ]

    async def fake_post(self, url, headers=None, json=None):
        nonlocal call_count
        call_count += 1
        return responses.pop(0)

    with patch.object(httpx.AsyncClient, "post", new=fake_post):
        out = await svc.chat_json(
            system_prompt="Return JSON.",
            user_prompt="Test",
            model="openai/gpt-oss-120b",
            max_tokens=700,
        )
    assert out == {"complete": True}
    assert call_count == 2  # Retried directly with bumped budget; no separate repair call
    print("[PASS] Truncated JSON on finish_reason=length retries cleanly without repair call")


async def test_empty_null_and_tool_calls_fail_loudly():
    get_settings.cache_clear()
    svc = GroqService()

    # Null content across all retries -> raises GroqAPIError
    async def fake_post_null(self, url, headers=None, json=None):
        return _make_response(
            200,
            {
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": None},
                    }
                ],
                "usage": {"prompt_tokens": 50, "completion_tokens": 0, "total_tokens": 50},
            },
        )

    with (
        patch.object(httpx.AsyncClient, "post", new=fake_post_null),
        patch("asyncio.sleep", return_value=None),
    ):
        try:
            await svc.chat_completion([{"role": "user", "content": "hi"}], model="openai/gpt-oss-20b")
            assert False, "Expected GroqAPIError for null content"
        except GroqAPIError as exc:
            assert "empty message content" in str(exc).lower()
            assert "finish_reason=stop" in str(exc)

    # Tool calls without content -> fails immediately without retrying
    calls = 0

    async def fake_post_tools(self, url, headers=None, json=None):
        nonlocal calls
        calls += 1
        return _make_response(
            200,
            {
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "message": {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]},
                    }
                ],
                "usage": {"prompt_tokens": 50, "completion_tokens": 12, "total_tokens": 62},
            },
        )

    with patch.object(httpx.AsyncClient, "post", new=fake_post_tools):
        try:
            await svc.chat_completion([{"role": "user", "content": "hi"}], model="openai/gpt-oss-20b")
            assert False, "Expected GroqAPIError for tool_calls"
        except GroqAPIError as exc:
            assert calls == 1
            assert "tool_calls" in str(exc)

    print("[PASS] Null/empty content and tool_calls fail loudly with diagnostics")


async def test_rate_limit_429_respects_retry_after_and_raises():
    get_settings.cache_clear()
    resp_header = _make_response(429, {"error": {"message": "Rate limit"}}, headers={"Retry-After": "12"})
    assert _get_retry_delay(resp_header, 1) >= 12.0

    resp_body = _make_response(429, {"error": {"message": "Please try again in 9.2625s"}})
    delay = _get_retry_delay(resp_body, 1)
    assert 9.5 <= delay <= 10.5

    svc = GroqService()
    sleep_delays = []

    async def fake_sleep(d):
        sleep_delays.append(d)

    async def fake_post_429(self, url, headers=None, json=None):
        return _make_response(429, {"error": {"message": "Please try again in 4.5s"}})

    with (
        patch.object(httpx.AsyncClient, "post", new=fake_post_429),
        patch("asyncio.sleep", side_effect=fake_sleep),
    ):
        try:
            await svc.chat_completion([{"role": "user", "content": "hi"}], model="openai/gpt-oss-20b")
            assert False, "Expected GroqRateLimitError"
        except GroqRateLimitError as exc:
            assert exc.retry_after >= 5.0
            assert len(sleep_delays) == 2  # GROQ_MAX_RETRIES=3 -> 2 sleeps between 3 attempts
            assert all(d >= 5.0 for d in sleep_delays)

    print("[PASS] 429 rate-limit delay parsing and non-immediate retries verified")


async def test_summarization_agent_rejects_empty_and_handles_long_pdf():
    get_settings.cache_clear()

    # Empty JSON object must NOT silently become a fake summary
    with patch("app.services.groq_service.groq_service.chat_json", return_value={}):
        try:
            await summarization_agent.summarize_text("Empty Test", "Short abstract text.")
            assert False, "Expected GroqAPIError on empty summary JSON"
        except GroqAPIError:
            pass

    # Long PDF (>5500 chars) uses GROQ_FAST_MODEL for chunks and GROQ_MODEL for consolidation
    used_models = []

    async def fake_completion(messages, model=None, **kwargs):
        used_models.append(("chunk", model))
        return "- Objective: Test\n- Limitation: Small sample"

    async def fake_json(system_prompt, user_prompt, model=None, **kwargs):
        used_models.append(("final", model))
        return {
            "research_objective": "Evaluate clinical LLMs.",
            "problem_statement": "Clinician burnout.",
            "methodology": "Retrospective study.",
            "dataset": "MIMIC-IV",
            "algorithms": "Transformer",
            "key_findings": "Accurate triage.",
            "results": "87% accuracy",
            "limitations": "Small sample",
            "conclusion": "Promising with oversight.",
        }

    long_text = ("Clinical AI study details and methods. " * 220).strip()
    with (
        patch("app.services.groq_service.groq_service.chat_completion", side_effect=fake_completion),
        patch("app.services.groq_service.groq_service.chat_json", side_effect=fake_json),
    ):
        res = await summarization_agent.summarize_text("Long Clinical Paper", long_text)

    assert res["hierarchical_chunking_used"] is True
    assert res["research_objective"] == "Evaluate clinical LLMs."
    chunk_models = [m for kind, m in used_models if kind == "chunk"]
    final_models = [m for kind, m in used_models if kind == "final"]
    assert chunk_models and all(m == "openai/gpt-oss-20b" for m in chunk_models)
    assert final_models == ["openai/gpt-oss-120b"]
    print("[PASS] Summarization agent hierarchical chunking & empty-JSON rejection verified")


async def main():
    await test_length_retry_and_reasoning_model_payload()
    await test_truncated_json_retries_without_repair_call()
    await test_empty_null_and_tool_calls_fail_loudly()
    await test_rate_limit_429_respects_retry_after_and_raises()
    await test_summarization_agent_rejects_empty_and_handles_long_pdf()
    print("\nALL GROQ SERVICE & SUMMARIZATION TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
