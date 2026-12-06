"""Tests for LLM-as-a-judge guards and parsing (mocked chat)."""

import pytest

from academic_research_agent.config import Settings
from evals.llm_judge import judge_draft


def test_judge_rejects_same_model() -> None:
    settings = Settings(
        _env_file=None,
        llm_model="qwen3:8b",
        judge_model="qwen3:8b",
        judge_enabled=True,
    )
    with pytest.raises(ValueError, match="differ"):
        judge_draft("# Draft\n", settings=settings)


def test_judge_draft_mocked(monkeypatch) -> None:
    settings = Settings(
        _env_file=None,
        llm_model="qwen3:8b",
        judge_model="llama3.2:3b",
        judge_enabled=True,
    )

    def fake_chat(messages, *, settings, budget, stage):
        return (
            '{"faithfulness":{"score":4,"rationale":"ok"},'
            '"coverage":{"score":3,"rationale":"partial"},'
            '"honesty":{"score":5,"rationale":"limits noted"},'
            '"structure":{"score":4,"rationale":"sections present"}}'
        )

    monkeypatch.setattr("evals.llm_judge.chat", fake_chat)
    result = judge_draft("# Title\n## Abstract\nHi", settings=settings)
    assert result["judge_model"] == "llama3.2:3b"
    assert result["scores"]["faithfulness"]["score"] == 4
    assert result["mean"] == 4.0
