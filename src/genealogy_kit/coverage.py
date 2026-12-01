"""Local biographical coverage, source-discovery audit, and FAN co-mention analysis (`genkit coverage`).

Always private/local only — excludes living or unknown-status persons from enrichment targets
and never outputs misleading completion percentages.
"""

from __future__ import annotations

import collections
import re
from datetime import datetime, timezone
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


def _score_blind_spot(
    pid: str,
    p: dict[str, Any],
    *,
    entries_count: int,
    direct_searches_count: int,
    cited_events_count: int,
    birth_year: int | None,
    death_year: int | None,
    ref_year: int,
) -> dict[str, Any] | None:
    """Compute a deterministic neglect score for a deceased person (returns None for infant deaths or well-researched people)."""
    if birth_year is not None and death_year is not None and 0 <= (death_year - birth_year) <= 2:
        return None

    missing_vital: list[str] = []
    if birth_year is None and not (p.get("birth") or {}).get("place"):
        missing_vital.append("birth")
    if death_year is None and not (p.get("death") or {}).get("place"):
        missing_vital.append("death")
    if not p.get("burial"):
        missing_vital.append("burial")
    if not p.get("families_as_child"):
        missing_vital.append("parents")

    score = 0
    reasons: list[str] = []
    if entries_count == 0:
        score += 4
        reasons.append("0 entries")
    elif entries_count == 1:
        score += 2
        reasons.append("1 entry")

    if direct_searches_count == 0:
        score += 3
        reasons.append("0 direct searches")
    elif direct_searches_count == 1:
        score += 1
        reasons.append("1 direct search")

    if cited_events_count == 0:
        score += 2
        reasons.append("0 cited events")

    core_missing = [m for m in ("birth", "death", "parents") if m in missing_vital]
    score += len(core_missing)
    if core_missing:
        reasons.append(f"missing {'/'.join(core_missing)}")

    has_spouse = bool(p.get("families_as_spouse"))
    if has_spouse:
        score += 3

    # De-prioritize single-word patronymic-only stubs with zero dates/places and recent (<75y) fully-dated relatives
    names = p.get("names") or {}
    name_parts = [names.get(k) for k in ("given", "patronymic", "surname") if names.get(k)]
    if len(name_parts) <= 1 and birth_year is None and death_year is None and not p.get("events"):
        score -= 3
    if not core_missing and birth_year is not None and birth_year > ref_year - 75:
        score -= 4

    if entries_count >= 4 or direct_searches_count >= 5:
        score -= 3

    if score < 5:
        return None

    return {
        "person_id": pid,
        "name": _display_name(p),
        "confidence": p.get("confidence", "hypothesis"),
        "birth_year": birth_year,
        "death_year": death_year,
        "entries_count": entries_count,
        "direct_searches_count": direct_searches_count,
        "cited_events_count": cited_events_count,
        "missing_vital": missing_vital,
        "has_spouse_or_children": has_spouse,
        "neglect_score": score,
        "why": "; ".join(reasons),
    }


def find_blind_spots(
    store: ProjectStore,
    *,
    limit: int = 15,
    current_year: int | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Identify neglected deceased people (blind spots) and >=95-year-old unknown-status seniors for local review."""
    people = store.load_people()
    entries = store.load_entries()
    searches = store.load_searches()
    ref_year = current_year if current_year is not None else datetime.now(timezone.utc).year

    direct_searches: dict[str, int] = collections.Counter()
    for row in searches:
        if row.get("person_id"):
            direct_searches[row["person_id"]] += 1

    entries_by_person: dict[str, set[str]] = collections.defaultdict(set)
    for eid, e in entries.items():
        for m in e.get("mentions", []):
            if m.get("person_id"):
                entries_by_person[m["person_id"]].add(eid)

    under: list[dict[str, Any]] = []
    unk_seniors: list[dict[str, Any]] = []
    for pid, p in sorted(people.items()):
        by = extract_year((p.get("birth") or {}).get("date"))
        dy = extract_year((p.get("death") or {}).get("date"))
        if is_living_or_unknown(p):
            if p.get("living", "unknown") == "unknown" and by is not None and by <= ref_year - 95:
                unk_seniors.append(
                    {
                        "person_id": pid,
                        "name": _display_name(p),
                        "birth_year": by,
                        "hint": "Born >=95 years ago with living='unknown'; verify status and set --living false if deceased.",
                    }
                )
            continue

        linked_eids = set(p.get("source_entries") or []) | entries_by_person.get(pid, set())
        cited_evs = sum(1 for ev in p.get("events", []) if isinstance(ev, dict) and ev.get("source_entries"))
        item = _score_blind_spot(
            pid,
            p,
            entries_count=len(linked_eids),
            direct_searches_count=direct_searches.get(pid, 0),
            cited_events_count=cited_evs,
            birth_year=by,
            death_year=dy,
            ref_year=ref_year,
        )
        if item is not None:
            under.append(item)

    under.sort(key=lambda x: (-x["neglect_score"], x["entries_count"], x["direct_searches_count"], x["person_id"]))
    unk_seniors.sort(key=lambda x: (x["birth_year"], x["person_id"]))
    return {
        "under_researched_people": under[:limit] if limit > 0 else under,
        "unknown_living_review": unk_seniors,
    }


def build_coverage_report(
    store: ProjectStore,
    *,
    person_id: str | None = None,
    line_id: str | None = None,
    include_fan: bool = False,
    gap_years: int = 10,
    current_year: int | None = None,
) -> dict[str, Any]:
    """Generate a factual local coverage report for biographical enrichment, source discovery, blind spots, and FAN clues."""
    people = store.load_people()
    sources = store.load_sources()
    entries = store.load_entries()
    searches = store.load_searches()
    board = store.load_board()
    ref_year = current_year if current_year is not None else datetime.now(timezone.utc).year

    # Index searches by (person, facet), direct person_id, and by line / source
    searched_person_facets: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    direct_searches_by_person: dict[str, int] = collections.Counter()
    searched_sources: set[str] = set()
    searches_by_line: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in searches:
        if row.get("source_id"):
            searched_sources.add(row["source_id"])
        if row.get("line"):
            searches_by_line[row["line"]].append(row)
        if row.get("person_id"):
            direct_searches_by_person[row["person_id"]] += 1
            if row.get("facet"):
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

        cited_evs = len(events_summary) - uncited_events
        missing_vital: list[str] = []
        if by is None and not (p.get("birth") or {}).get("place"):
            missing_vital.append("birth")
        if dy is None and not (p.get("death") or {}).get("place"):
            missing_vital.append("death")
        if not p.get("burial"):
            missing_vital.append("burial")
        if not p.get("families_as_child"):
            missing_vital.append("parents")

        person_reports.append(
            {
                "person_id": pid,
                "name": _display_name(p),
                "confidence": p.get("confidence", "hypothesis"),
                "birth_year": by,
                "death_year": dy,
                "entries_count": len(linked_eids),
                "direct_searches_count": direct_searches_by_person.get(pid, 0),
                "cited_events_count": cited_evs,
                "missing_vital": missing_vital,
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

    blind_spots = find_blind_spots(store, limit=15, current_year=ref_year)

    return {
        "generated_at": utc_now_iso(),
        "local_only": True,
        "gap_years_threshold": gap_years,
        "people_covered": len(person_reports),
        "people": person_reports,
        "under_researched_people": blind_spots["under_researched_people"],
        "unknown_living_review": blind_spots["unknown_living_review"],
        "lines": line_reports,
        "unexploited_candidate_sources": global_unexploited,
        "fan_recurring_associates": fan_clusters,
    }
