"""Shared enums for pipeline and storage models."""

from __future__ import annotations

from enum import StrEnum


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ScreeningStatus(StrEnum):
    RELEVANT = "relevant"
    IRRELEVANT = "irrelevant"
    NEEDS_REVIEW = "needs_review"
    PENDING = "pending"
    # Back-compat aliases used in early PoC drafts
    INCLUDE = "relevant"
    EXCLUDE = "irrelevant"


class VerificationStatus(StrEnum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    FAILED = "failed"


class SourceApi(StrEnum):
    OPENALEX = "openalex"
    CROSSREF = "crossref"
    ERIC = "eric"
    EUROPE_PMC = "europe_pmc"
