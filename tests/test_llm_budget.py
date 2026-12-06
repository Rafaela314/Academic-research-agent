"""LLM budget unit tests."""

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
