"""Offline LLM-as-a-judge for draft quality (distinct local model, $0)."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

from academic_research_agent.config import Settings, get_settings
from academic_research_agent.models import EvalRun, EvalRunResult
from academic_research_agent.pipelines.iteration_log import update_cycle_judge_mean
from academic_research_agent.pipelines.llm_budget import LlmBudget
from academic_research_agent.store import SQLiteStore
from academic_research_agent.tools.llm_client import chat

CRITERIA = ("faithfulness", "coverage", "honesty", "structure")

JUDGE_SYSTEM = (
    "You are an independent reviewer of a narrative-review draft. "
    "Score each criterion from 1 (poor) to 5 (excellent). "
    "JSON object only with keys faithfulness, coverage, honesty, structure; "
    'each value is {"score": int, "rationale": string}. '
    "Penalize invented citations. Be concise."
)


def _extract_json_object(text: str) -> dict:
    text = text.strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return {}
        data = json.loads(match.group(0))
        return data if isinstance(data, dict) else {}


def _resolve_draft_path(
    settings: Settings, run_id: str | None, draft: Path | None
) -> Path:
    if draft is not None:
        return draft
    if not run_id:
        raise ValueError("Provide --draft or --run-id")
    conn = sqlite3.connect(settings.sqlite_path)
    try:
        row = conn.execute(
            """
            SELECT markdown_path FROM drafts
            WHERE run_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (run_id,),
        ).fetchone()
    finally:
        conn.close()
    if not row or not row[0]:
        raise FileNotFoundError(f"No draft for run_id={run_id}")
    return Path(row[0])


def judge_draft(markdown: str, *, settings: Settings) -> dict:
    if not settings.judge_enabled:
        raise RuntimeError("JUDGE_ENABLED=false")
    if settings.judge_model.strip() == settings.llm_model.strip():
        raise ValueError(
            "Judge model must differ from generator model (bias guard)"
        )

    judge_settings = settings.model_copy(
        update={
            "llm_model": settings.judge_model,
            "llm_max_output_tokens": settings.judge_max_output_tokens,
            "llm_enabled": True,
        }
    )
    budget = LlmBudget(
        max_calls=1,
        max_input_tokens=settings.llm_max_input_tokens,
        max_output_tokens=settings.judge_max_output_tokens,
        max_cost_usd=0.0,
        prompt_log_dir=Path("data/processed/prompts") / "judge",
    )
    body = markdown[:6000]
    messages = [
        {"role": "system", "content": JUDGE_SYSTEM},
        {"role": "user", "content": f"Draft Markdown:\n{body}"},
    ]
    raw = chat(
        messages, settings=judge_settings, budget=budget, stage="llm_judge"
    )
    data = _extract_json_object(raw)
    scores: dict[str, dict] = {}
    for key in CRITERIA:
        item = data.get(key) or {}
        score = int(item.get("score", 0))
        score = max(1, min(5, score)) if score else 1
        scores[key] = {
            "score": score,
            "rationale": str(item.get("rationale") or "")[:300],
        }
    mean = sum(scores[k]["score"] for k in CRITERIA) / len(CRITERIA)
    return {
        "scores": scores,
        "mean": mean,
        "judge_model": settings.judge_model,
    }


def persist_judge_results(
    store: SQLiteStore,
    *,
    research_run_id: str | None,
    result: dict,
) -> str:
    eval_run = store.save_eval_run(
        EvalRun(
            name="llm-judge",
            notes=f"judge_model={result['judge_model']}",
        )
    )
    assert eval_run.id is not None
    for key in CRITERIA:
        store.save_eval_run_result(
            EvalRunResult(
                eval_run_id=eval_run.id,
                research_run_id=research_run_id,
                metric_name=f"judge_{key}",
                metric_value=float(result["scores"][key]["score"]),
                details={
                    "judge_model": result["judge_model"],
                    "rationale": result["scores"][key]["rationale"],
                },
            )
        )
    store.save_eval_run_result(
        EvalRunResult(
            eval_run_id=eval_run.id,
            research_run_id=research_run_id,
            metric_name="judge_mean",
            metric_value=float(result["mean"]),
            details={"judge_model": result["judge_model"]},
        )
    )
    return eval_run.id


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Offline LLM-as-a-judge ($0 local)"
    )
    parser.add_argument("--draft", type=Path, default=None)
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--cycle", type=int, default=None)
    parser.add_argument(
        "--no-iteration-log",
        action="store_true",
        help="Do not write judge_mean into docs/iteration-log.md",
    )
    args = parser.parse_args()

    settings = get_settings()
    path = _resolve_draft_path(settings, args.run_id, args.draft)
    markdown = path.read_text(encoding="utf-8")
    result = judge_draft(markdown, settings=settings)

    with SQLiteStore(settings.sqlite_path) as store:
        eval_id = persist_judge_results(
            store,
            research_run_id=args.run_id,
            result=result,
        )
        rows = store.list_eval_metrics(eval_id)

    print(f"eval_run_id: {eval_id}")
    print(f"judge_model: {result['judge_model']}")
    print(f"draft: {path}")
    for row in rows:
        print(f"{row.metric_name}: {row.metric_value:.2f}")

    if not args.no_iteration_log:
        cycle = update_cycle_judge_mean(
            judge_mean=float(result["mean"]),
            run_id=args.run_id,
            cycle=args.cycle,
            log_path=Path(settings.iteration_log_path),
        )
        if cycle is None:
            print("iteration-log: no matching cycle row found")
        else:
            print(f"iteration-log: updated cycle {cycle} judge_mean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
