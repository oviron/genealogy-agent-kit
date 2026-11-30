"""Lightweight, privacy-safe operational telemetry for auditing and upgrading agent workflows.

All events are stored locally inside `<workspace>/.genkit/telemetry.jsonl` (gitignored).
Never store personal names, transcripts, or living-person PII in telemetry rows — only
structural metrics (command, duration_ms, line_id, actor, counts, rule codes, friction tags).
"""

from __future__ import annotations

import collections
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .store import ProjectStore, append_jsonl, read_jsonl, utc_now_iso


def _parse_iso_ts(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def telemetry_path(project_root: Path) -> Path:
    return Path(project_root).resolve() / ".genkit" / "telemetry.jsonl"


def record_event(
    project_root: Path,
    event_type: str,
    *,
    actor: str = "",
    line: str = "",
    ok: bool = True,
    duration_ms: int | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append a single privacy-safe telemetry event (best-effort, never breaks primary workflow)."""
    row: dict[str, Any] = {
        "ts": utc_now_iso(),
        "event": event_type,
        "ok": ok,
    }
    if actor:
        row["actor"] = actor
    if line:
        row["line"] = line
    if duration_ms is not None:
        row["duration_ms"] = int(duration_ms)
    if meta:
        row["meta"] = meta
    try:
        append_jsonl(telemetry_path(project_root), row)
    except OSError:
        pass
    return row


def summarize_telemetry(store: ProjectStore, *, since: str | None = None) -> dict[str, Any]:
    """Aggregate operational telemetry + workspace state into a zero-PII engineering retro report."""
    events = read_jsonl(telemetry_path(store.root))
    searches = store.load_searches()
    if since:
        events = [e for e in events if str(e.get("ts", "")) >= since]
        searches = [s for s in searches if str(s.get("timestamp", "")) >= since]
    hyps = store.load_hypotheses()
    board = store.load_board()
    cfg = store.load_config()

    event_counts = collections.Counter(e.get("event", "unknown") for e in events)
    hook_stats = {
        "compactions": event_counts.get("hook_compact_fired", 0),
        "derived_edit_blocked": event_counts.get("hook_derived_blocked", 0),
        "raw_scan_blocked": event_counts.get("hook_image_blocked", 0),
        "crop_reads_allowed": event_counts.get("hook_image_crop_allowed", 0),
        "crop_cap_blocked": event_counts.get("hook_image_cap_blocked", 0),
        "subagent_scan_reads": event_counts.get("hook_image_subagent_allowed", 0),
    }

    validate_error_codes = collections.Counter()
    friction_notes: list[dict[str, Any]] = []
    for e in events:
        if e.get("event") == "cli_validate":
            for code in (e.get("meta") or {}).get("error_codes", []):
                validate_error_codes[code] += 1
        elif e.get("event") == "friction_note":
            m = e.get("meta") or {}
            friction_notes.append(
                {
                    "ts": e.get("ts"),
                    "category": m.get("category", "other"),
                    "severity": m.get("severity", "med"),
                    "actor": e.get("actor", ""),
                    "line": e.get("line", ""),
                    "summary": m.get("summary", ""),
                }
            )

    search_by_mode = collections.Counter(s.get("mode", "unknown") for s in searches)
    search_by_outcome = collections.Counter(s.get("outcome", "unknown") for s in searches)
    search_by_purpose = collections.Counter(s.get("purpose", "targeted") for s in searches)
    search_by_line = collections.Counter(s.get("line", "unassigned") for s in searches)
    searches_with_gaps = sum(1 for s in searches if s.get("gaps"))
    total_search_minutes = sum(int(s.get("minutes", 0) or 0) for s in searches)
    discovery_minutes = sum(
        int(s.get("minutes", 0) or 0)
        for s in searches
        if s.get("purpose") == "discovery" or s.get("outcome") == "sources_found"
    )
    empty_search_minutes = sum(
        int(s.get("minutes", 0) or 0)
        for s in searches
        if s.get("outcome") in ("empty", "homonyms_only")
    )
    effort_by_actor: dict[str, int] = collections.defaultdict(int)
    for s in searches:
        mins = int(s.get("minutes", 0) or 0)
        if mins > 0:
            effort_by_actor[str(s.get("actor") or "unknown")] += mins

    now_iso = utc_now_iso()
    start_ts = _parse_iso_ts(since) if since else None
    event_ts_vals = [t for t in (_parse_iso_ts(e.get("ts")) for e in events) if t is not None]
    search_ts_vals = [t for t in (_parse_iso_ts(s.get("timestamp")) for s in searches) if t is not None]
    all_ts = sorted(event_ts_vals + search_ts_vals)
    if start_ts is None and all_ts:
        start_ts = all_ts[0]
    end_ts = all_ts[-1] if all_ts else _parse_iso_ts(now_iso)
    wall_clock_minutes = (
        round(max(0.0, (end_ts - start_ts) / 60.0), 1)
        if start_ts is not None and end_ts is not None
        else 0.0
    )

    sprint_hyps_opened = event_counts.get("cli_add_hypothesis", 0)
    sprint_hyps_closed = sum(
        1
        for e in events
        if e.get("event") == "cli_verify_hypothesis"
        and (e.get("meta") or {}).get("decision") in ("accepted", "rejected", "superseded")
    )

    hyp_by_status = collections.Counter(h.get("status", "open") for h in hyps.values())
    independent_verified = sum(
        1
        for h in hyps.values()
        if h.get("verified_by") and h.get("found_by") and h["verified_by"].lower() != h["found_by"].lower()
    )
    actors_found = collections.Counter(h.get("found_by", "unknown") for h in hyps.values() if h.get("found_by"))
    actors_verified = collections.Counter(h.get("verified_by", "unknown") for h in hyps.values() if h.get("verified_by"))

    line_balance = [
        {
            "id": ln.get("id"),
            "status": ln.get("status"),
            "priority": ln.get("priority"),
            "owner": ln.get("owner"),
            "total_minutes": ln.get("total_minutes", 0),
            "current_block_minutes": ln.get("current_block_minutes", 0),
            "ready_queue_len": len(ln.get("ready_queue", [])),
            "searches": search_by_line.get(ln.get("id", ""), 0),
        }
        for ln in board.get("lines", [])
    ]

    return {
        "generated_at": now_iso,
        "since": since or "",
        "team_profile": cfg.get("team", {}),
        "regions": cfg.get("regions", []),
        "regional_packs": cfg.get("regional_packs", []),
        "onboarding_completed": bool(cfg.get("onboarding_completed", False)),
        "telemetry_events_total": len(events),
        "timing": {
            "wall_clock_minutes": wall_clock_minutes,
            "logged_effort_minutes_total": total_search_minutes,
            "logged_effort_by_actor": dict(effort_by_actor),
            "empty_search_minutes_share": round(empty_search_minutes / total_search_minutes, 3) if total_search_minutes > 0 else 0.0,
        },
        "cli_event_counts": dict(event_counts),
        "hooks": hook_stats,
        "validation_error_hotspots": dict(validate_error_codes),
        "searches": {
            "total": len(searches),
            "with_gaps": searches_with_gaps,
            "by_mode": dict(search_by_mode),
            "by_outcome": dict(search_by_outcome),
            "by_purpose": dict(search_by_purpose),
            "discovery_minutes_share": round(discovery_minutes / total_search_minutes, 3) if total_search_minutes > 0 else 0.0,
        },
        "hypotheses": {
            "total": len(hyps),
            "by_status": dict(hyp_by_status),
            "independently_verified": independent_verified,
            "sprint_opened": sprint_hyps_opened,
            "sprint_closed": sprint_hyps_closed,
            "found_by": dict(actors_found),
            "verified_by": dict(actors_verified),
        },
        "line_balance": line_balance,
        "friction_notes": friction_notes,
    }
