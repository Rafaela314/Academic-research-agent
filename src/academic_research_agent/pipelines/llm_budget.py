"""Per-run LLM budget tracking."""

from __future__ import annotations

from dataclasses import dataclass, field


class BudgetExhausted(Exception):
    """Raised when LLM call/token/cost limits are hit."""


@dataclass
class LlmBudget:
    max_calls: int
    max_input_tokens: int
    max_output_tokens: int
    max_cost_usd: float
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    events: list[dict] = field(default_factory=list)

    def check_can_call(self) -> None:
        if self.max_calls <= 0:
            raise BudgetExhausted("LLM calls disabled (max_calls=0)")
        if self.calls >= self.max_calls:
            raise BudgetExhausted("max LLM calls reached")
        if self.max_cost_usd > 0 and self.cost_usd >= self.max_cost_usd:
            raise BudgetExhausted("max LLM cost reached")

    def record(
        self,
        *,
        stage: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float = 0.0,
    ) -> None:
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cost_usd += cost_usd
        self.events.append(
            {
                "stage": stage,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost_usd": cost_usd,
            }
        )
