"""SQLite persistence for research runs, publications, and eval metrics."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from academic_research_agent.models import (
    Claim,
    Draft,
    EvalGoldItem,
    EvalRun,
    EvalRunResult,
    PicoLite,
    Publication,
    ResearchRun,
    RunEvent,
    RunPublication,
    SearchQuery,
    ThemeMap,
    VerificationEvent,
)
from academic_research_agent.models.enums import ScreeningStatus, SourceApi

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS research_runs (
    id TEXT PRIMARY KEY,
    research_question TEXT NOT NULL,
    clarified_question TEXT,
    themes_json TEXT NOT NULL DEFAULT '[]',
    time_window_start INTEGER,
    time_window_end INTEGER,
    exclusions_json TEXT NOT NULL DEFAULT '[]',
    pico_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL,
    stop_reason TEXT,
    model_name TEXT,
    max_steps INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS publications (
    id TEXT PRIMARY KEY,
    doi TEXT,
    title TEXT NOT NULL,
    abstract TEXT,
    authors_json TEXT NOT NULL DEFAULT '[]',
    publication_year INTEGER,
    journal TEXT,
    source_url TEXT,
    source_api TEXT NOT NULL,
    source_ids_json TEXT NOT NULL DEFAULT '{}',
    metadata_verified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS search_queries (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id),
    query_text TEXT NOT NULL,
    source_api TEXT NOT NULL,
    revision_of TEXT,
    results_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS run_publications (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id),
    publication_id TEXT NOT NULL REFERENCES publications(id),
    screening_status TEXT NOT NULL,
    screening_reason TEXT NOT NULL DEFAULT '',
    theme_tags_json TEXT NOT NULL DEFAULT '[]',
    reviewed_by_human INTEGER NOT NULL DEFAULT 0,
    screened_at TEXT
);

CREATE TABLE IF NOT EXISTS claims (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id),
    publication_id TEXT,
    statement TEXT NOT NULL,
    theme_tags_json TEXT NOT NULL DEFAULT '[]',
    limitations_json TEXT NOT NULL DEFAULT '[]',
    is_inference INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS theme_maps (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE REFERENCES research_runs(id),
    themes_json TEXT NOT NULL DEFAULT '[]',
    tensions_json TEXT NOT NULL DEFAULT '[]',
    gaps_json TEXT NOT NULL DEFAULT '[]',
    insufficient_evidence_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS drafts (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id),
    title TEXT NOT NULL,
    markdown_path TEXT,
    markdown TEXT NOT NULL DEFAULT '',
    sections_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS verification_events (
    id TEXT PRIMARY KEY,
    publication_id TEXT NOT NULL REFERENCES publications(id),
    provider TEXT NOT NULL,
    status TEXT NOT NULL,
    detail TEXT,
    checked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS run_events (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id),
    step TEXT NOT NULL,
    tool_name TEXT,
    message TEXT NOT NULL,
    payload_json TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_gold_items (
    id TEXT PRIMARY KEY,
    doi TEXT,
    title TEXT NOT NULL,
    abstract TEXT,
    relevant INTEGER NOT NULL,
    theme_tags_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS eval_run_results (
    id TEXT PRIMARY KEY,
    eval_run_id TEXT NOT NULL REFERENCES eval_runs(id),
    research_run_id TEXT,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    details_json TEXT,
    created_at TEXT NOT NULL
);
"""


def _new_id() -> str:
    return str(uuid.uuid4())


def _dumps(value: Any) -> str:
    return json.dumps(value, default=str)


def _loads(value: str | None, default: Any) -> Any:
    if value is None:
        return default
    return json.loads(value)


class SQLiteStore:
    """File-backed store (no Docker)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self.init_schema()

    def init_schema(self) -> None:
        self._conn.executescript(SCHEMA_SQL)
        self._migrate_schema()
        self._conn.commit()

    def _migrate_schema(self) -> None:
        cols = {
            row["name"]
            for row in self._conn.execute("PRAGMA table_info(research_runs)").fetchall()
        }
        if "pico_json" not in cols:
            self._conn.execute(
                "ALTER TABLE research_runs ADD COLUMN pico_json TEXT NOT NULL DEFAULT '{}'"
            )

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> SQLiteStore:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    # --- research runs ---

    def save_research_run(self, run: ResearchRun) -> ResearchRun:
        run_id = run.id or _new_id()
        data = run.model_copy(update={"id": run_id})
        self._conn.execute(
            """
            INSERT INTO research_runs (
                id, research_question, clarified_question, themes_json,
                time_window_start, time_window_end, exclusions_json, pico_json,
                status, stop_reason, model_name, max_steps, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                research_question=excluded.research_question,
                clarified_question=excluded.clarified_question,
                themes_json=excluded.themes_json,
                time_window_start=excluded.time_window_start,
                time_window_end=excluded.time_window_end,
                exclusions_json=excluded.exclusions_json,
                pico_json=excluded.pico_json,
                status=excluded.status,
                stop_reason=excluded.stop_reason,
                model_name=excluded.model_name,
                max_steps=excluded.max_steps
            """,
            (
                data.id,
                data.research_question,
                data.clarified_question,
                _dumps(data.themes),
                data.time_window_start,
                data.time_window_end,
                _dumps(data.exclusions),
                _dumps(data.pico.model_dump()),
                data.status.value,
                data.stop_reason,
                data.model_name,
                data.max_steps,
                data.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    def get_research_run(self, run_id: str) -> ResearchRun | None:
        row = self._conn.execute(
            "SELECT * FROM research_runs WHERE id = ?", (run_id,)
        ).fetchone()
        if row is None:
            return None
        pico_raw = _loads(row["pico_json"] if "pico_json" in row.keys() else None, {})
        return ResearchRun(
            id=row["id"],
            research_question=row["research_question"],
            clarified_question=row["clarified_question"],
            themes=_loads(row["themes_json"], []),
            time_window_start=row["time_window_start"],
            time_window_end=row["time_window_end"],
            exclusions=_loads(row["exclusions_json"], []),
            pico=PicoLite.model_validate(pico_raw or {}),
            status=row["status"],
            stop_reason=row["stop_reason"],
            model_name=row["model_name"],
            max_steps=row["max_steps"],
            created_at=row["created_at"],
        )

    # --- publications ---

    def save_publication(self, publication: Publication) -> Publication:
        pub_id = publication.id or _new_id()
        data = publication.model_copy(update={"id": pub_id})
        self._conn.execute(
            """
            INSERT INTO publications (
                id, doi, title, abstract, authors_json, publication_year,
                journal, source_url, source_api, source_ids_json,
                metadata_verified, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                doi=excluded.doi,
                title=excluded.title,
                abstract=excluded.abstract,
                authors_json=excluded.authors_json,
                publication_year=excluded.publication_year,
                journal=excluded.journal,
                source_url=excluded.source_url,
                source_api=excluded.source_api,
                source_ids_json=excluded.source_ids_json,
                metadata_verified=excluded.metadata_verified
            """,
            (
                data.id,
                data.doi,
                data.title,
                data.abstract,
                _dumps(data.authors),
                data.publication_year,
                data.journal,
                data.source_url,
                data.source_api.value,
                _dumps(data.source_ids),
                int(data.metadata_verified),
                data.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    def get_publication(self, publication_id: str) -> Publication | None:
        row = self._conn.execute(
            "SELECT * FROM publications WHERE id = ?", (publication_id,)
        ).fetchone()
        if row is None:
            return None
        return self._publication_from_row(row)

    def _publication_from_row(self, row: sqlite3.Row) -> Publication:
        source_api = row["source_api"]
        try:
            api = SourceApi(source_api)
        except ValueError:
            api = SourceApi.OPENALEX
        return Publication(
            id=row["id"],
            doi=row["doi"],
            title=row["title"],
            abstract=row["abstract"],
            authors=_loads(row["authors_json"], []),
            publication_year=row["publication_year"],
            journal=row["journal"],
            source_url=row["source_url"],
            source_api=api,
            source_ids=_loads(row["source_ids_json"], {}),
            metadata_verified=bool(row["metadata_verified"]),
            created_at=row["created_at"],
        )

    def list_run_publications(self, run_id: str) -> list[RunPublication]:
        rows = self._conn.execute(
            """
            SELECT * FROM run_publications
            WHERE run_id = ?
            ORDER BY screened_at
            """,
            (run_id,),
        ).fetchall()
        out: list[RunPublication] = []
        for row in rows:
            try:
                status = ScreeningStatus(row["screening_status"])
            except ValueError:
                status = ScreeningStatus.NEEDS_REVIEW
            out.append(
                RunPublication(
                    id=row["id"],
                    run_id=row["run_id"],
                    publication_id=row["publication_id"],
                    screening_status=status,
                    screening_reason=row["screening_reason"] or "",
                    theme_tags=_loads(row["theme_tags_json"], []),
                    reviewed_by_human=bool(row["reviewed_by_human"]),
                    screened_at=row["screened_at"],
                )
            )
        return out

    def list_publications_for_run(self, run_id: str) -> list[Publication]:
        rows = self._conn.execute(
            """
            SELECT p.* FROM publications p
            JOIN run_publications rp ON rp.publication_id = p.id
            WHERE rp.run_id = ?
            ORDER BY p.title
            """,
            (run_id,),
        ).fetchall()
        return [self._publication_from_row(row) for row in rows]

    def resolve_run_id(self, run_id_or_prefix: str) -> str | None:
        """Resolve full run id from exact id or unique 8-char prefix."""
        row = self._conn.execute(
            "SELECT id FROM research_runs WHERE id = ?",
            (run_id_or_prefix,),
        ).fetchone()
        if row:
            return str(row["id"])
        rows = self._conn.execute(
            "SELECT id FROM research_runs WHERE id LIKE ?",
            (f"{run_id_or_prefix}%",),
        ).fetchall()
        if len(rows) == 1:
            return str(rows[0]["id"])
        return None

    # --- search / screening / events ---

    def save_search_query(self, query: SearchQuery) -> SearchQuery:
        query_id = query.id or _new_id()
        data = query.model_copy(update={"id": query_id})
        self._conn.execute(
            """
            INSERT INTO search_queries (
                id, run_id, query_text, source_api, revision_of,
                results_count, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.run_id,
                data.query_text,
                data.source_api.value,
                data.revision_of,
                data.results_count,
                data.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    def save_run_publication(self, link: RunPublication) -> RunPublication:
        link_id = link.id or _new_id()
        data = link.model_copy(update={"id": link_id})
        self._conn.execute(
            """
            INSERT INTO run_publications (
                id, run_id, publication_id, screening_status, screening_reason,
                theme_tags_json, reviewed_by_human, screened_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.run_id,
                data.publication_id,
                data.screening_status.value,
                data.screening_reason,
                _dumps(data.theme_tags),
                int(data.reviewed_by_human),
                data.screened_at.isoformat() if data.screened_at else None,
            ),
        )
        self._conn.commit()
        return data

    def save_run_event(self, event: RunEvent) -> RunEvent:
        event_id = event.id or _new_id()
        data = event.model_copy(update={"id": event_id})
        self._conn.execute(
            """
            INSERT INTO run_events (
                id, run_id, step, tool_name, message, payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.run_id,
                data.step,
                data.tool_name,
                data.message,
                _dumps(data.payload) if data.payload is not None else None,
                data.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    def list_run_events(self, run_id: str) -> list[RunEvent]:
        rows = self._conn.execute(
            "SELECT * FROM run_events WHERE run_id = ? ORDER BY created_at",
            (run_id,),
        ).fetchall()
        return [
            RunEvent(
                id=row["id"],
                run_id=row["run_id"],
                step=row["step"],
                tool_name=row["tool_name"],
                message=row["message"],
                payload=_loads(row["payload_json"], None),
                created_at=row["created_at"],
            )
            for row in rows
        ]

    # --- synthesis ---

    def save_claim(self, claim: Claim) -> Claim:
        claim_id = claim.id or _new_id()
        data = claim.model_copy(update={"id": claim_id})
        self._conn.execute(
            """
            INSERT INTO claims (
                id, run_id, publication_id, statement, theme_tags_json,
                limitations_json, is_inference
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.run_id,
                data.publication_id,
                data.statement,
                _dumps(data.theme_tags),
                _dumps(data.limitations),
                int(data.is_inference),
            ),
        )
        self._conn.commit()
        return data

    def save_theme_map(self, theme_map: ThemeMap) -> ThemeMap:
        theme_id = theme_map.id or _new_id()
        data = theme_map.model_copy(update={"id": theme_id})
        self._conn.execute(
            """
            INSERT INTO theme_maps (
                id, run_id, themes_json, tensions_json, gaps_json,
                insufficient_evidence_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
                themes_json=excluded.themes_json,
                tensions_json=excluded.tensions_json,
                gaps_json=excluded.gaps_json,
                insufficient_evidence_json=excluded.insufficient_evidence_json
            """,
            (
                data.id,
                data.run_id,
                _dumps(data.themes),
                _dumps(data.tensions),
                _dumps(data.gaps),
                _dumps(data.insufficient_evidence),
            ),
        )
        self._conn.commit()
        return data

    def save_draft(self, draft: Draft) -> Draft:
        draft_id = draft.id or _new_id()
        data = draft.model_copy(update={"id": draft_id})
        self._conn.execute(
            """
            INSERT INTO drafts (
                id, run_id, title, markdown_path, markdown, sections_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.run_id,
                data.title,
                data.markdown_path,
                data.markdown,
                _dumps(data.sections),
                data.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    def save_verification_event(self, event: VerificationEvent) -> VerificationEvent:
        event_id = event.id or _new_id()
        data = event.model_copy(update={"id": event_id})
        self._conn.execute(
            """
            INSERT INTO verification_events (
                id, publication_id, provider, status, detail, checked_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.publication_id,
                data.provider,
                data.status.value,
                data.detail,
                data.checked_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    # --- eval ---

    def save_eval_run(self, eval_run: EvalRun) -> EvalRun:
        eval_id = eval_run.id or _new_id()
        data = eval_run.model_copy(update={"id": eval_id})
        self._conn.execute(
            """
            INSERT INTO eval_runs (id, name, notes, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (data.id, data.name, data.notes, data.created_at.isoformat()),
        )
        self._conn.commit()
        return data

    def save_eval_gold_item(self, item: EvalGoldItem) -> EvalGoldItem:
        item_id = item.id or _new_id()
        data = item.model_copy(update={"id": item_id})
        self._conn.execute(
            """
            INSERT INTO eval_gold_items (
                id, doi, title, abstract, relevant, theme_tags_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.doi,
                data.title,
                data.abstract,
                int(data.relevant),
                _dumps(data.theme_tags),
            ),
        )
        self._conn.commit()
        return data

    def save_eval_run_result(self, result: EvalRunResult) -> EvalRunResult:
        result_id = result.id or _new_id()
        data = result.model_copy(update={"id": result_id})
        self._conn.execute(
            """
            INSERT INTO eval_run_results (
                id, eval_run_id, research_run_id, metric_name,
                metric_value, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.id,
                data.eval_run_id,
                data.research_run_id,
                data.metric_name,
                data.metric_value,
                _dumps(data.details) if data.details is not None else None,
                data.created_at.isoformat(),
            ),
        )
        self._conn.commit()
        return data

    def list_eval_metrics(self, eval_run_id: str) -> list[EvalRunResult]:
        rows = self._conn.execute(
            """
            SELECT * FROM eval_run_results
            WHERE eval_run_id = ?
            ORDER BY metric_name
            """,
            (eval_run_id,),
        ).fetchall()
        return [
            EvalRunResult(
                id=row["id"],
                eval_run_id=row["eval_run_id"],
                research_run_id=row["research_run_id"],
                metric_name=row["metric_name"],
                metric_value=row["metric_value"],
                details=_loads(row["details_json"], None),
                created_at=row["created_at"],
            )
            for row in rows
        ]
