"""OpenAI-compatible / Ollama LLM client (Qwen3-8B)."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlparse

import httpx

from academic_research_agent.config import Settings
from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget
from academic_research_agent.tools.http_client import DEFAULT_TIMEOUT


class LlmFailure(Exception):
    """LLM stage failed after retries (fail-hard for PoC validation)."""

    def __init__(self, stage: str, message: str, cause: BaseException | None = None):
        self.stage = stage
        self.cause = cause
        super().__init__(f"[{stage}] {message}")


def _estimate_tokens(text: str) -> int:
    """Rough token estimate when the provider omits usage."""
    return max(1, len(text) // 4)


def _is_ollama(settings: Settings) -> bool:
    host = urlparse(settings.llm_base_url).hostname or ""
    return host in {"localhost", "127.0.0.1"} or "11434" in settings.llm_base_url


_RETRYABLE = (
    ValueError,
    OSError,
    httpx.HTTPError,
    httpx.RequestError,
    httpx.TimeoutException,
)


def chat(
    messages: list[dict[str, str]],
    *,
    settings: Settings,
    budget: LlmBudget,
    stage: str,
    client: httpx.Client | None = None,
) -> str:
    """Call the LLM and record usage against the run budget."""
    if not settings.llm_enabled:
        raise BudgetExhausted("LLM disabled (LLM_ENABLED=false)")

    budget.check_can_call()

    owns_client = client is None
    if _is_ollama(settings):
        # Native Ollama API — disable Qwen3 "thinking" so content is returned.
        http = client or httpx.Client(
            base_url="http://127.0.0.1:11434",
            timeout=DEFAULT_TIMEOUT,
        )
        payload: dict[str, Any] = {
            "model": settings.llm_model,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {
                "temperature": settings.llm_temperature,
                "num_predict": settings.llm_max_output_tokens,
            },
        }
        try:
            response = http.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
            content = ((data.get("message") or {}).get("content") or "").strip()
            if not content:
                raise ValueError("LLM response empty content")
            prompt_tokens = int(
                data.get("prompt_eval_count")
                or _estimate_tokens("".join(m.get("content", "") for m in messages))
            )
            completion_tokens = int(
                data.get("eval_count") or _estimate_tokens(content)
            )
            budget.record(
                stage=stage,
                input_tokens=prompt_tokens,
                output_tokens=completion_tokens,
                cost_usd=0.0,
                messages=messages,
                response=content,
            )
            return content
        finally:
            if owns_client:
                http.close()

    http = client or httpx.Client(
        base_url=settings.llm_base_url.rstrip("/"),
        timeout=DEFAULT_TIMEOUT,
        headers={
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        },
    )
    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
        "max_tokens": settings.llm_max_output_tokens,
    }
    try:
        response = http.post("/chat/completions", json=payload)
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("LLM response missing choices")
        message = choices[0].get("message") or {}
        content = (message.get("content") or "").strip()
        if not content:
            raise ValueError("LLM response empty content")

        usage = data.get("usage") or {}
        prompt_tokens = int(
            usage.get("prompt_tokens")
            or _estimate_tokens("".join(m.get("content", "") for m in messages))
        )
        completion_tokens = int(
            usage.get("completion_tokens") or _estimate_tokens(content)
        )
        budget.record(
            stage=stage,
            input_tokens=prompt_tokens,
            output_tokens=completion_tokens,
            cost_usd=0.0,
            messages=messages,
            response=content,
        )
        return content
    finally:
        if owns_client:
            http.close()


def chat_with_retries(
    messages: list[dict[str, str]],
    *,
    settings: Settings,
    budget: LlmBudget,
    stage: str,
    client: httpx.Client | None = None,
) -> str:
    """Call chat with retries; raise LlmFailure after exhaustion."""
    attempts = max(1, settings.llm_max_retries + 1)
    last_exc: BaseException | None = None
    for attempt in range(attempts):
        try:
            return chat(
                messages,
                settings=settings,
                budget=budget,
                stage=stage,
                client=client,
            )
        except BudgetExhausted:
            raise
        except _RETRYABLE as exc:
            last_exc = exc
            print(
                f"[llm:{stage}] attempt {attempt + 1}/{attempts} failed: "
                f"{type(exc).__name__}: {exc}",
                flush=True,
            )
            if attempt + 1 >= attempts:
                break
            time.sleep(min(2.0, 0.5 * (attempt + 1)))
    raise LlmFailure(
        stage,
        f"failed after {attempts} attempt(s): {last_exc}",
        cause=last_exc,
    )
