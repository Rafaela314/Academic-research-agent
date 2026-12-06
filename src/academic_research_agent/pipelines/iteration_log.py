"""Auto-append run metrics to docs/iteration-log.md and export reference lists."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from academic_research_agent.models import Publication, RunPublication, ScreeningStatus
from academic_research_agent.pipelines.draft import _ref_line

DEFAULT_LOG_PATH = Path("docs/iteration-log.md")
DEFAULT_REFS_DIR = Path("data/processed")


def theme_coverage_report(
    theme_queries: list[dict],
    *,
    min_pubs_per_theme: int = 2,
    relevant_by_theme: dict[str, int] | None = None,
) -> tuple[str, list[str]]:
    """Return summary text and themes below soft quota (hits and/or relevant)."""
    thin: list[str] = []
    parts: list[str] = []
    relevant_by_theme = relevant_by_theme or {}
    for t in theme_queries:
        name = str(t.get("name") or "?")
        hits = int(t.get("results_count") or 0)
        rel = int(relevant_by_theme.get(name, 0))
        parts.append(f"{name}:hits={hits},relevant={rel}")
        if hits < min_pubs_per_theme:
            thin.append(f"{name}:hits={hits}")
        if name in relevant_by_theme and rel < min_pubs_per_theme:
            thin.append(f"{name}:relevant={rel}")
    # De-dupe thin labels while preserving order
    seen: set[str] = set()
    thin_unique: list[str] = []
    for item in thin:
        if item not in seen:
            seen.add(item)
            thin_unique.append(item)
    return "; ".join(parts), thin_unique


def relevant_counts_by_theme(
    publications: list[Publication],
    screening: list[RunPublication],
) -> dict[str, int]:
    """Count relevant publications tagged with each retrieve theme."""
    by_id = {p.id: p for p in publications if p.id}
    relevant_ids = {
        s.publication_id
        for s in screening
        if s.screening_status == ScreeningStatus.RELEVANT
    }
    counts: dict[str, int] = {}
    for pid in relevant_ids:
        pub = by_id.get(pid)
        if pub is None:
            continue
        for theme in _themes_from_pub(pub):
            counts[theme] = counts.get(theme, 0) + 1
    return counts


def _themes_from_pub(pub: Publication) -> list[str]:
    raw = (pub.source_ids or {}).get("themes") or ""
    return [t.strip() for t in raw.split(",") if t.strip()]


def export_reference_lists(
    *,
    run_id: str,
    publications: list[Publication],
    screening: list[RunPublication],
    output_dir: Path = DEFAULT_REFS_DIR,
) -> Path:
    """Write all + relevant reference lists for offline comparison."""
    output_dir.mkdir(parents=True, exist_ok=True)
    by_id = {p.id: p for p in publications if p.id}
    relevant_ids = {
        s.publication_id
        for s in screening
        if s.screening_status == ScreeningStatus.RELEVANT
    }
    all_lines = [_ref_line(p) for p in publications]
    rel_lines = [
        _ref_line(by_id[pid]) for pid in relevant_ids if pid in by_id
    ]
    path = output_dir / f"refs_{run_id}.md"
    body = (
        f"# References for run `{run_id}`\n\n"
        f"## Relevant ({len(rel_lines)})\n\n"
        + ("\n".join(rel_lines) if rel_lines else "_None_\n")
        + "\n\n"
        f"## All retrieved ({len(all_lines)})\n\n"
        + ("\n".join(all_lines) if all_lines else "_None_\n")
        + "\n"
    )
    path.write_text(body, encoding="utf-8")
    return path


def _fill_next_cycle_row(text: str, cells: list[str]) -> tuple[str, int | None]:
    """Replace the first empty cycle row; return new text and cycle number."""
    lines = text.splitlines()
    out: list[str] = []
    filled_cycle: int | None = None
    for line in lines:
        if (
            filled_cycle is None
            and re.match(r"^\| \d+ \|", line)
            and "|  |" in line.replace("|---|", "")
        ):
            # Empty data row looks like: | 1 |  |  |  | ...
            parts = [p.strip() for p in line.strip().strip("|").split("|")]
            if len(parts) >= 3 and parts[1] == "" and parts[2] == "":
                cycle = int(parts[0])
                # Keep trailing columns (what changed / observation) if present
                tail = parts[16:] if len(parts) > 16 else ["", ""]
                while len(tail) < 2:
                    tail.append("")
                new_parts = [str(cycle), *cells[:15], tail[0], tail[1]]
                # cells expected length 15 for filled metrics; pad
                while len(new_parts) < 18:
                    new_parts.append("")
                line = "| " + " | ".join(new_parts[:18]) + " |"
                filled_cycle = cycle
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else ""), filled_cycle


def append_run_archive(text: str, block: str) -> str:
    marker = "## Auto-recorded runs"
    if marker not in text:
        text = text.rstrip() + f"\n\n{marker}\n\n{block}\n"
        return text
    return text.rstrip() + "\n\n" + block + "\n"


def record_run_in_iteration_log(
    *,
    run_id: str,
    question: str,
    stop_reason: str,
    pubs: int,
    relevant: int,
    needs_review: int,
    llm_calls: int,
    tokens_in: int,
    tokens_out: int,
    crossref_verified: int,
    crossref_attempted: int,
    theme_queries: list[dict],
    draft_path: str | None,
    refs_path: str | None,
    min_pubs_per_theme: int = 2,
    relevant_by_theme: dict[str, int] | None = None,
    log_path: Path = DEFAULT_LOG_PATH,
) -> tuple[Path, int | None, list[str]]:
    """Update cycle table + archive; return path, cycle #, thin themes."""
    coverage, thin = theme_coverage_report(
        theme_queries,
        min_pubs_per_theme=min_pubs_per_theme,
        relevant_by_theme=relevant_by_theme,
    )
    today = date.today().isoformat()
    cells = [
        today,
        run_id[:8],
        stop_reason,
        str(pubs),
        str(relevant),
        str(needs_review),
        str(llm_calls),
        f"{tokens_in}/{tokens_out}",
        "",  # Gold n — fill after eval
        "",  # Precision
        "",  # Recall
        "",  # F1
        "",  # Dup rate
        f"{crossref_verified}/{crossref_attempted}",
        "",  # Judge mean
    ]
    if not log_path.is_file():
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            "# Researcher-in-the-loop iteration log\n\n## Cycle summary table\n\n"
            "| Cycle | Date | Run ID | Stop reason | Pubs | Relevant | Needs review | "
            "LLM calls | Tokens in/out | Gold n | Precision | Recall | F1 | Dup rate | "
            "Crossref verified/attempted | Judge mean (llama3.2:3b) | "
            "What changed this cycle | Observation / next lever |\n"
            "|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|\n"
            "| 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |\n",
            encoding="utf-8",
        )

    text = log_path.read_text(encoding="utf-8")
    text, cycle = _fill_next_cycle_row(text, cells)
    if cycle is None:
        # Table full — append a new numbered row before How to fill / archive
        next_n = 1
        for m in re.finditer(r"^\| (\d+) \|", text, flags=re.M):
            next_n = max(next_n, int(m.group(1)) + 1)
        row = (
            f"| {next_n} | "
            + " | ".join(cells + ["", ""])
            + " |"
        )
        # Insert after last table row that starts with | digit
        lines = text.splitlines()
        insert_at = 0
        for i, line in enumerate(lines):
            if re.match(r"^\| \d+ \|", line):
                insert_at = i + 1
        lines.insert(insert_at, row)
        text = "\n".join(lines) + "\n"
        cycle = next_n

    thin_note = (
        f"thin themes (<{min_pubs_per_theme}): {', '.join(thin)}"
        if thin
        else f"theme coverage OK (≥{min_pubs_per_theme}/theme)"
    )
    block = (
        f"### Cycle {cycle} — `{run_id}` ({today})\n\n"
        f"- Question: {question}\n"
        f"- Stop: `{stop_reason}` · pubs={pubs} · relevant={relevant} · "
        f"needs_review={needs_review}\n"
        f"- LLM: calls={llm_calls} · tokens={tokens_in}/{tokens_out}\n"
        f"- Crossref: {crossref_verified}/{crossref_attempted}\n"
        f"- Theme hits: {coverage or 'n/a'}\n"
        f"- Coverage check: {thin_note}\n"
        f"- Draft: `{draft_path or 'none'}`\n"
        f"- Refs export: `{refs_path or 'none'}`\n"
        f"- Eval/judge columns: fill after `python -m evals.run_eval` / "
        f"`python -m evals.llm_judge --run-id {run_id}`\n"
    )
    text = append_run_archive(text, block)
    log_path.write_text(text, encoding="utf-8")
    return log_path, cycle, thin


def _parse_table_row(line: str) -> list[str] | None:
    if not re.match(r"^\| \d+ \|", line):
        return None
    return [p.strip() for p in line.strip().strip("|").split("|")]


def _format_table_row(parts: list[str]) -> str:
    while len(parts) < 18:
        parts.append("")
    return "| " + " | ".join(parts[:18]) + " |"


def _find_cycle_line(
    lines: list[str],
    *,
    run_id: str | None = None,
    cycle: int | None = None,
) -> int | None:
    """Return index of the target cycle row (by cycle #, run id prefix, or latest)."""
    candidates: list[tuple[int, int]] = []  # (line_idx, cycle_num)
    for i, line in enumerate(lines):
        parts = _parse_table_row(line)
        if not parts or len(parts) < 3:
            continue
        try:
            cycle_n = int(parts[0])
        except ValueError:
            continue
        rid = parts[2]
        if cycle is not None and cycle_n == cycle:
            return i
        if run_id and rid and (
            rid == run_id or run_id.startswith(rid) or rid.startswith(run_id[:8])
        ):
            return i
        if rid:
            candidates.append((i, cycle_n))
    if cycle is None and run_id is None and candidates:
        return max(candidates, key=lambda x: x[1])[0]
    return None


def update_cycle_eval_metrics(
    *,
    gold_n: int,
    precision: float,
    recall: float,
    f1: float,
    duplicate_rate: float,
    run_id: str | None = None,
    cycle: int | None = None,
    log_path: Path = DEFAULT_LOG_PATH,
) -> int | None:
    """Write gold screening metrics into the cycle table. Returns cycle number."""
    if not log_path.is_file():
        raise FileNotFoundError(f"iteration log not found: {log_path}")
    lines = log_path.read_text(encoding="utf-8").splitlines()
    idx = _find_cycle_line(lines, run_id=run_id, cycle=cycle)
    if idx is None:
        return None
    parts = _parse_table_row(lines[idx])
    assert parts is not None
    # Columns: 0 cycle, 1 date, 2 run, ... 9 gold n, 10 prec, 11 recall, 12 f1, 13 dup
    parts[9] = str(gold_n)
    parts[10] = f"{precision:.2f}"
    parts[11] = f"{recall:.2f}"
    parts[12] = f"{f1:.2f}"
    parts[13] = f"{duplicate_rate:.2f}"
    lines[idx] = _format_table_row(parts)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return int(parts[0])


def update_cycle_judge_mean(
    *,
    judge_mean: float,
    run_id: str | None = None,
    cycle: int | None = None,
    log_path: Path = DEFAULT_LOG_PATH,
) -> int | None:
    """Write judge_mean into the cycle table. Returns cycle number."""
    if not log_path.is_file():
        raise FileNotFoundError(f"iteration log not found: {log_path}")
    lines = log_path.read_text(encoding="utf-8").splitlines()
    idx = _find_cycle_line(lines, run_id=run_id, cycle=cycle)
    if idx is None:
        return None
    parts = _parse_table_row(lines[idx])
    assert parts is not None
    # Column 15 = Judge mean
    while len(parts) < 16:
        parts.append("")
    parts[15] = f"{judge_mean:.2f}"
    lines[idx] = _format_table_row(parts)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return int(parts[0])


def update_cycle_retrieval_hit_rate(
    *,
    hit_rate: float,
    retrieved: int,
    gold_relevant: int,
    overlap_n: int,
    mode: str,
    run_id: str | None = None,
    cycle: int | None = None,
    log_path: Path = DEFAULT_LOG_PATH,
) -> int | None:
    """Append retrieval/screening-mode note to the matching Auto-recorded cycle block."""
    if not log_path.is_file():
        raise FileNotFoundError(f"iteration log not found: {log_path}")
    text = log_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    idx = _find_cycle_line(lines, run_id=run_id, cycle=cycle)
    cycle_n = cycle
    if idx is not None:
        parts = _parse_table_row(lines[idx])
        if parts:
            cycle_n = int(parts[0])
    if cycle_n is None:
        return None

    note = (
        f"- Eval mode: `{mode}` · gold↔run overlap={overlap_n} · "
        f"retrieval hit-rate={hit_rate:.2f} "
        f"({retrieved}/{gold_relevant} gold-relevant retrieved)"
    )
    marker = f"### Cycle {cycle_n} —"
    block_start = None
    for i, line in enumerate(lines):
        if line.startswith(marker):
            block_start = i
            break
    if block_start is None:
        log_path.write_text(text.rstrip() + "\n\n" + note + "\n", encoding="utf-8")
        return cycle_n

    # Insert/replace after Coverage / before Draft if possible
    insert_at = block_start + 1
    replace_at = None
    for j in range(block_start + 1, len(lines)):
        if lines[j].startswith("### Cycle "):
            break
        if lines[j].startswith("- Eval mode:"):
            replace_at = j
            break
        if lines[j].startswith("- Draft:"):
            insert_at = j
            break
        insert_at = j + 1

    if replace_at is not None:
        lines[replace_at] = note
    else:
        lines.insert(insert_at, note)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cycle_n

