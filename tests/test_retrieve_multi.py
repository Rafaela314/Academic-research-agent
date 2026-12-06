"""Tests for multi-theme retrieve merge/dedupe and query plan parse."""

from academic_research_agent.models import Publication, ResearchRun, SourceApi
from academic_research_agent.pipelines.query_plan_llm import ThemeQuery, _clamp_themes
from academic_research_agent.pipelines.retrieve import (
    dedupe_publications,
    retrieve_multi_theme,
)
from academic_research_agent.store import SQLiteStore


def test_dedupe_by_doi_and_title_year() -> None:
    pubs = [
        Publication(
            doi="10.1/a",
            title="Same Title",
            authors=[],
            publication_year=2020,
            source_api=SourceApi.OPENALEX,
        ),
        Publication(
            doi="10.1/a",
            title="Same Title again",
            authors=[],
            publication_year=2020,
            source_api=SourceApi.OPENALEX,
        ),
        Publication(
            doi=None,
            title="Other Paper",
            authors=[],
            publication_year=2021,
            source_api=SourceApi.OPENALEX,
        ),
        Publication(
            doi=None,
            title=" other  paper ",
            authors=[],
            publication_year=2021,
            source_api=SourceApi.OPENALEX,
        ),
    ]
    out = dedupe_publications(pubs)
    assert len(out) == 2


def test_clamp_themes_limits_to_five() -> None:
    raw = [
        {"name": f"t{i}", "query": f"q{i}", "rationale": "r"} for i in range(8)
    ]
    themes = _clamp_themes(raw)
    assert len(themes) == 5
    assert themes[0].name == "t0"


def test_retrieve_multi_theme_merge(tmp_path) -> None:
    db = tmp_path / "t.sqlite"
    with SQLiteStore(str(db)) as store:
        run = store.save_research_run(
            ResearchRun(research_question="dyslexia games")
        )
        assert run.id is not None

        def fake_search(query, *, mailto, limit=8, languages=None):
            return [
                Publication(
                    doi=f"10.x/{query[:8]}",
                    title=f"Paper for {query}",
                    authors=["A"],
                    publication_year=2022,
                    source_api=SourceApi.OPENALEX,
                ),
                Publication(
                    doi="10.shared/dup",
                    title="Shared",
                    authors=["B"],
                    publication_year=2021,
                    source_api=SourceApi.OPENALEX,
                ),
            ]

        themes = [
            ThemeQuery(name="avg", query="action video games dyslexia"),
            ThemeQuery(name="serious", query="serious games reading dyslexia"),
        ]
        result = retrieve_multi_theme(
            store=store,
            run_id=run.id,
            themes=themes,
            mailto="t@example.com",
            per_theme_limit=8,
            search_fn=fake_search,
        )
        # 2 themes × (1 unique + 1 shared) → 3 after dedupe of shared DOI
        assert len(result.publications) == 3
        assert len(result.theme_queries) == 2
        assert all(p.id for p in result.publications)
