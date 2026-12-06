"""Crossref adapter tests (mocked HTTP)."""

import httpx

from academic_research_agent.models import VerificationStatus
from academic_research_agent.tools.crossref import verify_doi


def test_verify_doi_empty() -> None:
    event = verify_doi("", mailto="t@e.com", publication_id="p1")
    assert event.status == VerificationStatus.FAILED


def test_verify_doi_ok(monkeypatch) -> None:
    def fake_get_json(client, url, *, params=None, max_retries=2):
        return {"message": {"DOI": "10.1000/xyz", "title": ["T"]}}

    monkeypatch.setattr(
        "academic_research_agent.tools.crossref.get_json", fake_get_json
    )
    event = verify_doi("10.1000/xyz", mailto="t@e.com", publication_id="p1")
    assert event.status == VerificationStatus.VERIFIED


def test_verify_doi_404(monkeypatch) -> None:
    def fake_get_json(client, url, *, params=None, max_retries=2):
        request = httpx.Request("GET", url)
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("missing", request=request, response=response)

    monkeypatch.setattr(
        "academic_research_agent.tools.crossref.get_json", fake_get_json
    )
    event = verify_doi("10.0/missing", mailto="t@e.com", publication_id="p1")
    assert event.status == VerificationStatus.UNVERIFIED
