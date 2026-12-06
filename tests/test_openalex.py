"""OpenAlex adapter tests (mocked HTTP)."""

from academic_research_agent.tools.openalex import (
    language_filter_param,
    search_works,
    work_to_publication,
)


def test_language_filter_param() -> None:
    assert language_filter_param(["en", "es"]) == "language:en|es"


def test_work_to_publication_maps_fields() -> None:
    work = {
        "id": "https://openalex.org/W1",
        "doi": "https://doi.org/10.1000/xyz",
        "display_name": "Sample Work",
        "publication_year": 2023,
        "language": "es",
        "authorships": [{"author": {"display_name": "A. Author"}}],
        "primary_location": {
            "landing_page_url": "https://example.org/p",
            "source": {"display_name": "Sample Journal"},
        },
    }
    pub = work_to_publication(work)
    assert pub is not None
    assert pub.doi == "10.1000/xyz"
    assert pub.journal == "Sample Journal"
    assert pub.authors == ["A. Author"]
    assert pub.source_ids.get("language") == "es"


def test_search_works_mocked(monkeypatch) -> None:
    captured: dict = {}
    payload = {
        "results": [
            {
                "id": "https://openalex.org/W1",
                "display_name": "Mock Paper",
                "publication_year": 2024,
                "language": "en",
                "authorships": [],
                "primary_location": {},
            },
            {
                "id": "https://openalex.org/W2",
                "display_name": "Chinese Paper",
                "publication_year": 2024,
                "language": "zh",
                "authorships": [],
                "primary_location": {},
            },
        ]
    }

    def fake_get_json(client, url, *, params=None, max_retries=2):
        captured["params"] = params
        return payload

    monkeypatch.setattr(
        "academic_research_agent.tools.openalex.get_json", fake_get_json
    )
    pubs = search_works(
        "tutors", mailto="test@example.com", limit=5, languages=["en", "es"]
    )
    assert captured["params"]["filter"] == "language:en|es"
    assert len(pubs) == 1
    assert pubs[0].title == "Mock Paper"
