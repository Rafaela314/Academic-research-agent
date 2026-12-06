"""OpenAlex adapter tests (mocked HTTP)."""

from academic_research_agent.tools.openalex import search_works, work_to_publication


def test_work_to_publication_maps_fields() -> None:
    work = {
        "id": "https://openalex.org/W1",
        "doi": "https://doi.org/10.1000/xyz",
        "display_name": "Sample Work",
        "publication_year": 2023,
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


def test_search_works_mocked(monkeypatch) -> None:
    payload = {
        "results": [
            {
                "id": "https://openalex.org/W1",
                "display_name": "Mock Paper",
                "publication_year": 2024,
                "authorships": [],
                "primary_location": {},
            }
        ]
    }

    def fake_get_json(client, url, *, params=None, max_retries=2):
        return payload

    monkeypatch.setattr(
        "academic_research_agent.tools.openalex.get_json", fake_get_json
    )
    pubs = search_works("tutors", mailto="test@example.com", limit=5)
    assert len(pubs) == 1
    assert pubs[0].title == "Mock Paper"
