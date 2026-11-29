"""Local biographical coverage, source-discovery audit, and FAN co-mention analysis (`genkit coverage`).

Always private/local only — excludes living or unknown-status persons from enrichment targets
and never outputs misleading completion percentages.
"""

from __future__ import annotations

import collections
import re
from typing import Any

from .store import ProjectStore, utc_now_iso
from .validate import entry_touches_living, extract_year, is_living_or_unknown

BIO_FACETS: tuple[str, ...] = (
    "residence",
    "occupation",
    "education",
    "service",
    "religion_community",
    "property_legal",
    "press",
    "honors",
    "migration",
    "burial",
    "media",
    "associates",
)

FACET_TO_GEDCOM: dict[str, str] = {
    "residence": "RESI",
    "occupation": "OCCU",
    "education": "EDUC",
    "service": "EVEN",
    "religion_community": "RELI",
    "property_legal": "PROP",
    "press": "EVEN",
    "honors": "EVEN",
    "migration": "IMMI",
    "burial": "BURI",
}

_GEDCOM_TO_FACET: dict[str, str] = {
    "RESI": "residence",
    "OCCU": "occupation",
    "EDUC": "education",
    "GRAD": "education",
    "RELI": "religion_community",
    "BAPM": "religion_community",
    "CHR": "religion_community",
    "PROP": "property_legal",
    "PROB": "property_legal",
    "WILL": "property_legal",
    "IMMI": "migration",
    "EMIG": "migration",
    "NATU": "migration",
    "BURI": "burial",
    "TITL": "honors",
}

_SPACE_RE = re.compile(r"\s+")


def _infer_event_facet(ev: dict[str, Any]) -> str:
    cat = str(ev.get("category") or "").strip().lower()
    if cat in BIO_FACETS:
        return cat
    tag = str(ev.get("gedcom_tag") or "").strip().upper()
    if tag in _GEDCOM_TO_FACET:
        return _GEDCOM_TO_FACET[tag]
    typ = str(ev.get("type") or "").strip().lower()
    for facet in BIO_FACETS:
        if facet in typ:
            return facet
    if any(k in typ for k in ("address", "house", "dom", "live", "resid")):
        return "residence"
    if any(k in typ for k in ("work", "job", "prof", "occup", "employ")):
        return "occupation"
    if any(k in typ for k in ("school", "univ", "educ", "study")):
        return "education"
    if any(k in typ for k in ("mil", "army", "war", "service", "rank")):
        return "service"
    if any(k in typ for k in ("news", "press", "paper", "article")):
        return "press"
    if any(k in typ for k in ("award", "medal", "order", "honor")):
        return "honors"
    return "other"


def _normalize_name(raw: str) -> str:
    cleaned = _SPACE_RE.sub(" ", raw.strip().lower().replace("ё", "е"))
    return cleaned


def _display_name(p: dict[str, Any]) -> str:
    n = p.get("names") or {}
    txt = " ".join(x for x in (n.get("given"), n.get("patronymic"), n.get("surname")) if x).strip()
    return txt or p.get("label") or p["id"]


def build_coverage_report(
    store: ProjectStore,
    *,
    person_id: str | None = None,
    line_id: str | None = None,
    include_fan: bool = False,
    gap_years: int = 10,
) -> dict[str, Any]:
    """Generate a factual local coverage report for biographical enrichment, source discovery, and FAN clues."""
    people = store.load_people()
    sources = store.load_sources()
    entries = store.load_entries()
    searches = store.load_searches()
    board = store.load_board()

    # Index searches by (person, facet) and by line / source
    searched_person_facets: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    searched_sources: set[str] = set()
    searches_by_line: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in searches:
        if row.get("source_id"):
            searched_sources.add(row["source_id"])
        if row.get("line"):
            searches_by_line[row["line"]].append(row)
        if row.get("person_id") and row.get("facet"):
            searched_person_facets[(row["person_id"], str(row["facet"]).lower())].append(row.get("outcome", ""))

    # Index mentions by person_id to see which entries have co-mentioned associates
    entries_by_person: dict[str, set[str]] = collections.defaultdict(set)
    for eid, e in entries.items():
        for m in e.get("mentions", []):
            if m.get("person_id"):
                entries_by_person[m["person_id"]].add(eid)

    # 1. Person biographical coverage (exclude living/unknown unless explicitly inspected? No — always guard living!)
    person_reports: list[dict[str, Any]] = []
    target_pids = [person_id] if person_id else sorted(people.keys())
    for pid in target_pids:
        if pid not in people:
            if person_id:
                raise ValueError(f"Unknown person_id: {person_id}")
            continue
        p = people[pid]
        if is_living_or_unknown(p):
            if person_id:
                person_reports.append(
                    {
                        "person_id": pid,
                        "name": _display_name(p),
                        "skipped": True,
                        "reason": "living_or_unknown_privacy_guard",
                    }
                )
            continue

        facet_matrix: dict[str, str] = {f: "unsearched" for f in BIO_FACETS}
        dated_points: list[tuple[int, str]] = []
        uncited_events = 0

        by = extract_year((p.get("birth") or {}).get("date"))
        if by is not None:
            dated_points.append((by, "birth"))
        dy = extract_year((p.get("death") or {}).get("date"))
        if dy is not None:
            dated_points.append((dy, "death"))
        if p.get("burial"):
            bur = p["burial"]
            facet_matrix["burial"] = "attested" if bur.get("source_entries") else "unverified"
            bury = extract_year(bur.get("date"))
            if bury is not None:
                dated_points.append((bury, "burial"))
        if p.get("media"):
            facet_matrix["media"] = "attested"

        # Check associates via co-mentions in any entry linked to this person
        linked_eids = set(p.get("source_entries", [])) | entries_by_person.get(pid, set())
        has_associates = False
        for eid in linked_eids:
            e = entries.get(eid)
            if not e:
                continue
            for m in e.get("mentions", []):
                if m.get("person_id") != pid and m.get("name_as_written"):
                    has_associates = True
                    break
            if has_associates:
                break
        if has_associates:
            facet_matrix["associates"] = "attested"

        events_summary: list[dict[str, Any]] = []
        for ev in p.get("events", []):
            if not isinstance(ev, dict):
                continue
            facet = _infer_event_facet(ev)
            has_cit = bool(ev.get("source_entries"))
            if not has_cit:
                uncited_events += 1
            if facet in facet_matrix:
                if has_cit:
                    facet_matrix[facet] = "attested"
                elif facet_matrix[facet] == "unsearched":
                    facet_matrix[facet] = "unverified"
            ev_year = extract_year(ev.get("date"))
            if ev_year is not None:
                dated_points.append((ev_year, facet if facet != "other" else str(ev.get("type") or "event")))
            events_summary.append(
                {
                    "facet": facet,
                    "type": ev.get("type") or ev.get("gedcom_tag") or facet,
                    "value": ev.get("value") or "",
                    "year": ev_year,
                    "place": ev.get("place") or "",
                    "source_entries": ev.get("source_entries") or [],
                }
            )

        for f in BIO_FACETS:
            if facet_matrix[f] == "unsearched" and (pid, f) in searched_person_facets:
                outcomes = searched_person_facets[(pid, f)]
                if any(o in ("empty", "homonyms_only") for o in outcomes):
                    facet_matrix[f] = "searched_empty"

        dated_points.sort(key=lambda x: x[0])
        gaps: list[dict[str, Any]] = []
        for i in range(len(dated_points) - 1):
            y1, l1 = dated_points[i]
            y2, l2 = dated_points[i + 1]
            if y2 - y1 >= gap_years:
                gaps.append({"from_year": y1, "from_event": l1, "to_year": y2, "to_event": l2, "span_years": y2 - y1})

        person_reports.append(
            {
                "person_id": pid,
                "name": _display_name(p),
                "confidence": p.get("confidence", "hypothesis"),
                "birth_year": by,
                "death_year": dy,
                "events_count": len(events_summary),
                "uncited_events": uncited_events,
                "facet_matrix": facet_matrix,
                "unsearched_facets": [f for f in BIO_FACETS if facet_matrix[f] == "unsearched"],
                "timeline_gaps": gaps,
                "events": events_summary if person_id else [],
            }
        )

    # 2. Source discovery & line coverage
    line_reports: list[dict[str, Any]] = []
    board_lines = board.get("lines", [])
    target_lines = [ln for ln in board_lines if not line_id or ln.get("id") == line_id]
    for ln in target_lines:
        lid = ln.get("id", "")
        l_searches = searches_by_line.get(lid, [])
        disc_rows = [r for r in l_searches if r.get("purpose") == "discovery" or r.get("outcome") == "sources_found"]
        found_sids: list[str] = []
        for r in disc_rows:
            for s in r.get("found_source_ids") or []:
                if s not in found_sids:
                    found_sids.append(s)
        cand_unsearched = [
            {"id": sid, "title": s.get("title", sid), "kind": s.get("kind", ""), "repository": s.get("repository", "")}
            for sid, s in sorted(sources.items())
            if s.get("status") == "candidate"
            and sid not in searched_sources
            and (not s.get("lines") or lid in s.get("lines", []))
        ]
        line_reports.append(
            {
                "line_id": lid,
                "name": ln.get("name", lid),
                "status": ln.get("status", "active"),
                "searches_total": len(l_searches),
                "discovery_passes": len(disc_rows),
                "discovered_sources": found_sids,
                "blocked_passes": sum(1 for r in l_searches if r.get("outcome") == "access_blocked"),
                "empty_passes": sum(1 for r in l_searches if r.get("outcome") == "empty"),
                "unexploited_candidates": cand_unsearched,
                "next_step": (ln.get("ready_queue") or [""])[0],
            }
        )

    global_unexploited = [
        {"id": sid, "title": s.get("title", sid), "kind": s.get("kind", ""), "lines": s.get("lines", [])}
        for sid, s in sorted(sources.items())
        if s.get("status") == "candidate" and sid not in searched_sources
    ]

    # 3. FAN co-mentions (unlinked names recurring across >=2 independent entries; skip living-touching entries)
    fan_clusters: list[dict[str, Any]] = []
    if include_fan or (not person_id and not line_id):
        by_norm: dict[str, dict[str, Any]] = {}
        for eid, e in sorted(entries.items()):
            if entry_touches_living(e, people, check_recent_unlinked=False):
                continue
            for m in e.get("mentions", []):
                if m.get("person_id"):
                    continue
                raw_name = str(m.get("name_as_written") or "").strip()
                norm = _normalize_name(raw_name)
                if len(norm) < 3:
                    continue
                rec = by_norm.setdefault(
                    norm,
                    {"name_variants": set(), "entries": set(), "roles": set(), "places": set()},
                )
                rec["name_variants"].add(raw_name)
                rec["entries"].add(eid)
                if m.get("role"):
                    rec["roles"].add(str(m["role"]))
                if m.get("place_as_written"):
                    rec["places"].add(str(m["place_as_written"]))
        for norm, rec in sorted(by_norm.items(), key=lambda kv: (-len(kv[1]["entries"]), kv[0])):
            if len(rec["entries"]) >= 2:
                fan_clusters.append(
                    {
                        "normalized_name": norm,
                        "name_variants": sorted(rec["name_variants"]),
                        "entry_count": len(rec["entries"]),
                        "entries": sorted(rec["entries"]),
                        "roles": sorted(rec["roles"]),
                        "places": sorted(rec["places"]),
                    }
                )

    return {
        "generated_at": utc_now_iso(),
        "local_only": True,
        "gap_years_threshold": gap_years,
        "people_covered": len(person_reports),
        "people": person_reports,
        "lines": line_reports,
        "unexploited_candidate_sources": global_unexploited,
        "fan_recurring_associates": fan_clusters,
    }
