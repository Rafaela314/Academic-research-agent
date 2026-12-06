"""Tests for LLM retry + fail-hard."""

import pytest

from academic_research_agent.config import Settings
from academic_research_agent.pipelines.llm_budget import LlmBudget
from academic_research_agent.tools.llm_client import LlmFailure, chat_with_retries


def test_chat_with_retries_succeeds_on_second_attempt(monkeypatch) -> None:
    settings = Settings(_env_file=None, llm_enabled=True, llm_max_retries=2)
    budget = LlmBudget(
        max_calls=5,
        max_input_tokens=1000,
        max_output_tokens=100,
        max_cost_usd=0,
    )
    calls = {"n": 0}
    monkeypatch.setattr(
        "academic_research_agent.tools.llm_client.time.sleep", lambda *_: None
    )

    def fake_chat(messages, *, settings, budget, stage, client=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise ValueError("LLM response empty content")
        budget.record(stage=stage, input_tokens=1, output_tokens=1)
        return "ok"

    monkeypatch.setattr(
        "academic_research_agent.tools.llm_client.chat", fake_chat
    )
    out = chat_with_retries(
        [{"role": "user", "content": "hi"}],
        settings=settings,
        budget=budget,
        stage="screen",
    )
    assert out == "ok"
    assert calls["n"] == 2


def test_chat_with_retries_fail_hard(monkeypatch) -> None:
    settings = Settings(_env_file=None, llm_enabled=True, llm_max_retries=1)
    budget = LlmBudget(
        max_calls=5,
        max_input_tokens=1000,
        max_output_tokens=100,
        max_cost_usd=0,
    )
    monkeypatch.setattr(
        "academic_research_agent.tools.llm_client.time.sleep", lambda *_: None
    )

    def always_fail(messages, *, settings, budget, stage, client=None):
        raise ValueError("LLM response empty content")

    monkeypatch.setattr(
        "academic_research_agent.tools.llm_client.chat", always_fail
    )
    with pytest.raises(LlmFailure) as exc:
        chat_with_retries(
            [{"role": "user", "content": "hi"}],
            settings=settings,
            budget=budget,
            stage="draft",
        )
    assert exc.value.stage == "draft"
