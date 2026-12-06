"""Per-run LLM budget tracking."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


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
    # When set, each call writes the exact messages + response for audit.
    prompt_log_dir: Path | None = None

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
        messages: list[dict[str, str]] | None = None,
        response: str | None = None,
    ) -> None:
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cost_usd += cost_usd
        event: dict = {
            "stage": stage,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": cost_usd,
        }
        if messages is not None:
            event["messages"] = messages
        if response is not None:
            event["response"] = response
        log_path = self._write_prompt_log(event)
        if log_path is not None:
            event["prompt_log_path"] = str(log_path)
        self.events.append(event)

    def _write_prompt_log(self, event: dict) -> Path | None:
        if self.prompt_log_dir is None:
            return None
        self.prompt_log_dir.mkdir(parents=True, exist_ok=True)
        path = self.prompt_log_dir / f"{self.calls:02d}_{event['stage']}.json"
        path.write_text(
            json.dumps(event, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path
