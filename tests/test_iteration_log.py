"""Tests for auto iteration-log + refs export."""

from academic_research_agent.models import (
    Publication,
    RunPublication,
    ScreeningStatus,
    SourceApi,
)
from academic_research_agent.pipelines.iteration_log import (
    export_reference_lists,
    record_run_in_iteration_log,
    theme_coverage_report,
    update_cycle_eval_metrics,
    update_cycle_judge_mean,
    update_cycle_retrieval_hit_rate,
)


def test_theme_coverage_flags_thin_themes() -> None:
    summary, thin = theme_coverage_report(
        [
            {"name": "A", "results_count": 5},
            {"name": "B", "results_count": 1},
        ],
        min_pubs_per_theme=2,
        relevant_by_theme={"A": 3, "B": 0},
    )
    assert "A:hits=5,relevant=3" in summary
    assert "B:hits=1" in thin[0] or any("B:hits=1" in x for x in thin)
    assert any("B:relevant=0" in x for x in thin)


def test_record_run_fills_cycle_and_archive(tmp_path) -> None:
    log = tmp_path / "iteration-log.md"
    log.write_text(
        "# Log\n\n## Cycle summary table\n\n"
        "| Cycle | Date | Run ID | Stop reason | Pubs | Relevant | Needs review | "
        "LLM calls | Tokens in/out | Gold n | Precision | Recall | F1 | Dup rate | "
        "Crossref verified/attempted | Judge mean (llama3.2:3b) | "
        "What changed this cycle | Observation / next lever |\n"
        "|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|\n"
        "| 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | Baseline |  |\n"
        "| 2 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |\n",
        encoding="utf-8",
    )
    path, cycle, thin = record_run_in_iteration_log(
        run_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        question="q",
        stop_reason="draft_completed",
        pubs=20,
        relevant=4,
        needs_review=2,
        llm_calls=6,
        tokens_in=100,
        tokens_out=200,
        crossref_verified=18,
        crossref_attempted=20,
        theme_queries=[{"name": "Intervention", "results_count": 5}],
        draft_path="data/processed/x.md",
        refs_path="data/processed/refs_x.md",
        log_path=log,
    )
    text = path.read_text(encoding="utf-8")
    assert cycle == 1
    assert "aaaaaaaa" in text
    assert "draft_completed" in text
    assert "Baseline" in text
    assert "## Auto-recorded runs" in text
    assert thin == []


def test_update_cycle_eval_and_judge(tmp_path) -> None:
    log = tmp_path / "iteration-log.md"
    log.write_text(
        "| Cycle | Date | Run ID | Stop reason | Pubs | Relevant | Needs review | "
        "LLM calls | Tokens in/out | Gold n | Precision | Recall | F1 | Dup rate | "
        "Crossref verified/attempted | Judge mean (llama3.2:3b) | "
        "What changed this cycle | Observation / next lever |\n"
        "|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|\n"
        "| 1 | 2026-12-06 | 54cb6920 | draft_completed | 20 | 4 | 2 | 6 | 1/1 |  |  |  |  |  | 17/20 |  | Baseline |  |\n"
        "| 2 | 2026-12-06 | 3a6f5f0a | draft_completed | 20 | 11 | 0 | 6 | 1/1 |  |  |  |  |  | 17/20 |  |  |  |\n",
        encoding="utf-8",
    )
    c = update_cycle_eval_metrics(
        gold_n=20,
        precision=0.5714,
        recall=1.0,
        f1=0.7273,
        duplicate_rate=0.0,
        run_id="3a6f5f0a-19aa-4928-88ea-ab6c7cddb6fa",
        log_path=log,
    )
    assert c == 2
    j = update_cycle_judge_mean(
        judge_mean=4.5,
        run_id="3a6f5f0a",
        log_path=log,
    )
    assert j == 2
    text = log.read_text(encoding="utf-8")
    assert "| 20 | 0.57 | 1.00 | 0.73 | 0.00 |" in text
    assert "| 4.50 |" in text or "4.50" in text


def test_update_cycle_retrieval_hit_rate(tmp_path) -> None:
    log = tmp_path / "iteration-log.md"
    log.write_text(
        "| Cycle | Date | Run ID | Stop reason | Pubs | Relevant | Needs review | "
        "LLM calls | Tokens in/out | Gold n | Precision | Recall | F1 | Dup rate | "
        "Crossref verified/attempted | Judge mean (llama3.2:3b) | "
        "What changed this cycle | Observation / next lever |\n"
        "|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|\n"
        "| 3 | 2026-12-06 | 222e897b | draft_completed | 14 | 2 | 7 | 5 | 1/1 |  |  |  |  |  | 13/14 |  | rubric |  |\n"
        "\n## Auto-recorded runs\n\n"
        "### Cycle 3 — `222e897b-b7cc-4ee0-9117-c7c7f25ca861` (2026-12-06)\n\n"
        "- Question: q\n"
        "- Draft: `data/processed/x.md`\n",
        encoding="utf-8",
    )
    c = update_cycle_retrieval_hit_rate(
        hit_rate=0.2727,
        retrieved=3,
        gold_relevant=11,
        overlap_n=3,
        mode="run_overlap",
        run_id="222e897b",
        log_path=log,
    )
    assert c == 3
    text = log.read_text(encoding="utf-8")
    assert "retrieval hit-rate=0.27" in text
    assert "run_overlap" in text


def test_export_reference_lists(tmp_path) -> None:
    pubs = [
        Publication(
            id="p1",
            title="Relevant Paper",
            authors=["A"],
            publication_year=2020,
            doi="10.1/a",
            source_api=SourceApi.OPENALEX,
            metadata_verified=True,
        ),
        Publication(
            id="p2",
            title="Other Paper",
            authors=["B"],
            publication_year=2021,
            source_api=SourceApi.OPENALEX,
        ),
    ]
    screening = [
        RunPublication(
            run_id="r",
            publication_id="p1",
            screening_status=ScreeningStatus.RELEVANT,
        ),
        RunPublication(
            run_id="r",
            publication_id="p2",
            screening_status=ScreeningStatus.IRRELEVANT,
        ),
    ]
    path = export_reference_lists(
        run_id="r1",
        publications=pubs,
        screening=screening,
        output_dir=tmp_path,
    )
    body = path.read_text(encoding="utf-8")
    assert "## Relevant (1)" in body
    assert "Relevant Paper" in body
    assert "## All retrieved (2)" in body
