"""External API adapters."""

from academic_research_agent.tools.crossref import verify_doi
from academic_research_agent.tools.openalex import search_works, work_to_publication

__all__ = [
    "search_works",
    "verify_doi",
    "work_to_publication",
]
