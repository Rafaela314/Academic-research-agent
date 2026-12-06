"""LLM budget unit tests."""

import json

import pytest

from academic_research_agent.pipelines.llm_budget import BudgetExhausted, LlmBudget


def test_budget_blocks_when_max_calls_reached() -> None:
    budget = LlmBudget(
        max_calls=1,
        max_input_tokens=1000,
        max_output_tokens=100,
        max_cost_usd=0,
    )
    budget.record(stage="screen", input_tokens=10, output_tokens=5)
    with pytest.raises(BudgetExhausted):
        budget.check_can_call()


def test_budget_records_events() -> None:
    budget = LlmBudget(
        max_calls=3,
        max_input_tokens=1000,
        max_output_tokens=100,
        max_cost_usd=0,
    )
    budget.check_can_call()
    budget.record(stage="draft", input_tokens=20, output_tokens=40)
    assert budget.calls == 1
    assert budget.input_tokens == 20
    assert budget.events[0]["stage"] == "draft"


def test_budget_writes_prompt_log(tmp_path) -> None:
    budget = LlmBudget(
        max_calls=2,
        max_input_tokens=1000,
        max_output_tokens=100,
        max_cost_usd=0,
        prompt_log_dir=tmp_path,
    )
    messages = [
        {"role": "system", "content": "screen papers"},
        {"role": "user", "content": "Question: dyslexia + games"},
    ]
    budget.record(
        stage="screen",
        input_tokens=12,
        output_tokens=8,
        messages=messages,
        response='[{"status":"relevant"}]',
    )
    path = tmp_path / "01_screen.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["messages"][0]["content"] == "screen papers"
    assert data["response"].startswith("[")
    assert budget.events[0]["prompt_log_path"] == str(path)
