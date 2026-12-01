"""Evidence, referential integrity, privacy, and anti-tunneling validation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .store import RESERVED_IDS, SAFE_ID_RE, ProjectStore

HIGH_STAKES_CLAIM_KINDS = {"parentage", "identity", "death", "negative_search"}
VALID_CLAIM_KINDS = {"parentage", "identity", "death", "negative_search", "marriage", "origin", "other"}
VALID_CONFIDENCE = {"fact", "user_reported", "probable", "hypothesis", "lead"}
VALID_HYPOTHESIS_STATUS = {"open", "accepted", "rejected", "superseded", "unresolved"}
NON_EXHAUSTIVE_MODES = {"vision_reader", "htr", "fulltext_index", "catalog_only", "intake_staged"}
_YEAR_RE = re.compile(r"\b(1\d{3}|20\d{2})\b")


@dataclass
class ValidationIssue:
    severity: str  # "error" | "warning"
    code: str
    target: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "target": self.target,
            "message": self.message,
        }


def _has_attested_vital(ev: Any) -> bool:
    if not isinstance(ev, dict) or not ev:
        return False
    if ev.get("confirmed") is True:
        return True
    d = ev.get("date")
    if isinstance(d, dict) and any(d.get(k) for k in ("value", "raw", "from", "to")):
        return True
    if isinstance(d, str) and d.strip():
        return True
    if isinstance(ev.get("place"), str) and ev["place"].strip():
        return True
    return False


def has_confirmed_death(person: dict[str, Any]) -> bool:
    """Return True when death or burial has an attested date, place, or explicit confirmed=True flag."""
    return _has_attested_vital(person.get("death")) or _has_attested_vital(person.get("burial"))


def is_living_or_unknown(person: dict[str, Any]) -> bool:
    living = person.get("living", "unknown")
    if living is True:
        return True
    if living is False:
        return False
    return not has_confirmed_death(person)


def extract_year(date_obj: Any) -> int | None:
    """Extract a 4-digit year from a DateObj or raw date string, if present."""
    if not date_obj:
        return None
    if isinstance(date_obj, dict):
        for key in ("value", "from", "to", "raw"):
            val = date_obj.get(key)
            if val:
                m = _YEAR_RE.search(str(val))
                if m:
                    return int(m.group(1))
        return None
    m = _YEAR_RE.search(str(date_obj))
    return int(m.group(1)) if m else None


def entry_touches_living(
    entry: dict[str, Any],
    people: dict[str, dict[str, Any]],
    *,
    privacy_cutoff_years: int = 100,
    current_year: int | None = None,
    check_recent_unlinked: bool = True,
) -> bool:
    """Conservatively report True if an entry mentions any living/unknown person or recent unlinked third party."""
    has_unlinked_mention = False
    for m in entry.get("mentions", []):
        pid = m.get("person_id")
        if pid and pid in people:
            if is_living_or_unknown(people[pid]):
                return True
        elif m.get("name_as_written"):
            has_unlinked_mention = True

    if check_recent_unlinked and has_unlinked_mention and not entry.get("public_safe"):
        yr = extract_year(entry.get("date"))
        ref_year = current_year if current_year is not None else datetime.now(timezone.utc).year
        if yr is not None and yr > ref_year - privacy_cutoff_years:
            return True
    return False


def event_touches_living(
    event: dict[str, Any],
    entries: dict[str, dict[str, Any]],
    people: dict[str, dict[str, Any]],
    *,
    privacy_cutoff_years: int = 100,
    current_year: int | None = None,
) -> bool:
    """Return True if any entry cited by this event touches a living/unknown person."""
    for eid in event.get("source_entries", []):
        e = entries.get(eid)
        if e and entry_touches_living(
            e,
            people,
            privacy_cutoff_years=privacy_cutoff_years,
            current_year=current_year,
        ):
            return True
    return False


def _check_entry_refs(
    refs: list[str],
    entries: dict[str, dict[str, Any]],
    target: str,
    issues: list[ValidationIssue],
) -> None:
    for eid in refs:
        if eid not in entries:
            issues.append(ValidationIssue("error", "BROKEN_ENTRY_REF", target, f"References missing entry '{eid}'."))


def validate_project(store: ProjectStore, strict_files: bool = False) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    store.load_config()
    people = store.load_people()
    families = store.load_families()
    places = store.load_places()
    sources = store.load_sources()
    entries = store.load_entries()
    hypotheses = store.load_hypotheses()
    searches = store.load_searches()
    board = store.load_board()

    # Check ID hygiene & collisions across GEDCOM xref namespace (people/families/sources)
    seen_xrefs: dict[str, str] = {}
    for kind, mapping in (("person", people), ("family", families), ("source", sources)):
        for rid in mapping.keys():
            if not SAFE_ID_RE.match(rid) or rid.upper() in RESERVED_IDS:
                issues.append(ValidationIssue("error", "INVALID_OR_RESERVED_ID", rid, f"Invalid/reserved {kind} ID '{rid}'."))
            if rid in seen_xrefs:
                issues.append(
                    ValidationIssue(
                        "error",
                        "DUPLICATE_XREF_ID",
                        rid,
                        f"ID '{rid}' collides between {seen_xrefs[rid]} and {kind}.",
                    )
                )
            seen_xrefs[rid] = kind

    # 1. People checks
    for pid, p in people.items():
        conf = p.get("confidence", "hypothesis")
        if conf not in VALID_CONFIDENCE:
            issues.append(ValidationIssue("error", "INVALID_CONFIDENCE", pid, f"Unknown confidence '{conf}'."))
        _check_entry_refs(p.get("source_entries", []), entries, pid, issues)
        for ev_key in ("birth", "death", "burial"):
            ev = p.get(ev_key)
            if isinstance(ev, dict):
                _check_entry_refs(ev.get("source_entries", []), entries, f"{pid}.{ev_key}", issues)
        for idx, ev in enumerate(p.get("events", [])):
            if isinstance(ev, dict):
                _check_entry_refs(ev.get("source_entries", []), entries, f"{pid}.events[{idx}]", issues)
                if not ev.get("source_entries"):
                    ev_conf = str(ev.get("confidence") or "").strip().lower()
                    if ev_conf == "fact":
                        issues.append(
                            ValidationIssue(
                                "error",
                                "EVENT_WITHOUT_SOURCE",
                                f"{pid}.events[{idx}]",
                                "Event marked confidence='fact' must cite at least one source_entry.",
                            )
                        )
                    elif ev_conf != "user_reported":
                        issues.append(
                            ValidationIssue(
                                "warning",
                                "EVENT_WITHOUT_SOURCE",
                                f"{pid}.events[{idx}]",
                                "Biographical event has no cited source_entry.",
                            )
                        )
                vital_field = ProjectStore._detect_vital_field(ev)
                if vital_field is not None:
                    issues.append(
                        ValidationIssue(
                            "warning",
                            "VITAL_EVENT_IN_EVENTS",
                            f"{pid}.events[{idx}]",
                            f"Vital event '{vital_field}' is stored in events[] instead of top-level person.{vital_field} (omitted from tree.html years/header); move it to person.{vital_field}.",
                        )
                    )

        if p.get("living") == "unknown" and not has_confirmed_death(p):
            issues.append(
                ValidationIssue(
                    "warning",
                    "LIVING_STATUS_UNKNOWN",
                    pid,
                    "Living status is 'unknown' without confirmed death; treated as living on --public export.",
                )
            )
        if p.get("needs_source_citation"):
            issues.append(
                ValidationIssue(
                    "warning",
                    "NEEDS_CITATION",
                    pid,
                    "Imported record lacks structured source entry citation (needs verification).",
                )
            )
        for fid in p.get("families_as_child", []):
            if fid not in families:
                issues.append(ValidationIssue("error", "BROKEN_FAMILY_REF", pid, f"FAMC references missing family '{fid}'."))
            elif pid not in families[fid].get("children", []):
                issues.append(ValidationIssue("error", "ASYMMETRIC_FAMILY_LINK", pid, f"Person lists FAMC '{fid}', but family lacks CHIL '{pid}'."))
        for fid in p.get("families_as_spouse", []):
            if fid not in families:
                issues.append(ValidationIssue("error", "BROKEN_FAMILY_REF", pid, f"FAMS references missing family '{fid}'."))
            elif pid not in (families[fid].get("partner1"), families[fid].get("partner2")):
                issues.append(ValidationIssue("error", "ASYMMETRIC_FAMILY_LINK", pid, f"Person lists FAMS '{fid}', but family lacks spouse '{pid}'."))

    # 2. Families checks (including bidirectional symmetry)
    for fid, fam in families.items():
        for role_key in ("partner1", "partner2"):
            pid = fam.get(role_key)
            if pid:
                if pid not in people:
                    issues.append(ValidationIssue("error", "BROKEN_PERSON_REF", fid, f"{role_key} '{pid}' not in people."))
                elif fid not in people[pid].get("families_as_spouse", []):
                    issues.append(ValidationIssue("error", "ASYMMETRIC_FAMILY_LINK", fid, f"Family lists {role_key} '{pid}', but person lacks FAMS '{fid}'."))
        for cid in fam.get("children", []):
            if cid not in people:
                issues.append(ValidationIssue("error", "BROKEN_PERSON_REF", fid, f"child '{cid}' not in people."))
            elif fid not in people[cid].get("families_as_child", []):
                issues.append(ValidationIssue("error", "ASYMMETRIC_FAMILY_LINK", fid, f"Family lists child '{cid}', but person lacks FAMC '{fid}'."))
        _check_entry_refs(fam.get("source_entries", []), entries, fid, issues)
        if isinstance(fam.get("marriage"), dict):
            _check_entry_refs(fam["marriage"].get("source_entries", []), entries, f"{fid}.marriage", issues)

    # 3. Places checks
    for lid, place in places.items():
        for name_item in place.get("names", []):
            ref = name_item.get("entry_ref")
            if ref and ref not in entries:
                issues.append(ValidationIssue("error", "BROKEN_ENTRY_REF", lid, f"Place name references missing '{ref}'."))
        for jur in place.get("jurisdictions", []):
            ref = jur.get("entry_ref")
            if ref and ref not in entries:
                issues.append(ValidationIssue("error", "BROKEN_ENTRY_REF", lid, f"Jurisdiction references missing '{ref}'."))

    # 4. Entries checks
    for eid, entry in entries.items():
        sid = entry.get("source_id")
        if not sid or sid not in sources:
            issues.append(ValidationIssue("error", "BROKEN_SOURCE_REF", eid, f"Entry references missing source '{sid}'."))
        citation = entry.get("citation") or {}
        if not any(citation.get(k) for k in ("leaf", "image", "entry_no", "url", "film_id", "dgs", "note")):
            issues.append(ValidationIssue("error", "MISSING_CITATION_LOCATOR", eid, "Entry has no locator (leaf/image/entry_no/url/film_id)."))
        for m in entry.get("mentions", []):
            mpid = m.get("person_id")
            if mpid and mpid not in people:
                issues.append(ValidationIssue("error", "BROKEN_MENTION_PERSON", eid, f"Mention links missing person '{mpid}'."))
        files_field = entry.get("files", [])
        if not isinstance(files_field, list):
            issues.append(ValidationIssue("error", "INVALID_MEDIA_ENTRY", eid, "Entry 'files' must be a list of objects."))
        else:
            for idx, fobj in enumerate(files_field):
                if not isinstance(fobj, dict):
                    issues.append(
                        ValidationIssue(
                            "error",
                            "INVALID_MEDIA_ENTRY",
                            f"{eid}.files[{idx}]",
                            f"Media file entry must be an object with 'path' (e.g. {{\"path\": \"...\", \"role\": \"crop\"}}), got {type(fobj).__name__}.",
                        )
                    )
                    continue
                rel = fobj.get("path", "")
                if rel and not (store.root / rel).exists():
                    sev = "error" if strict_files else "warning"
                    issues.append(ValidationIssue(sev, "MISSING_MEDIA_FILE", eid, f"Referenced file does not exist: {rel}"))

    # 5. Hypotheses & independent verification gates
    for hid, hyp in hypotheses.items():
        status = hyp.get("status", "open")
        if status not in VALID_HYPOTHESIS_STATUS:
            issues.append(ValidationIssue("error", "INVALID_HYPOTHESIS_STATUS", hid, f"Unknown status '{status}'."))
        claim_kind = hyp.get("claim_kind", "other")
        if claim_kind not in VALID_CLAIM_KINDS:
            issues.append(ValidationIssue("error", "INVALID_CLAIM_KIND", hid, f"Unknown claim_kind '{claim_kind}'."))

        _check_entry_refs(hyp.get("evidence_for", []) + hyp.get("evidence_against", []), entries, hid, issues)

        if status == "accepted":
            found_by = (hyp.get("found_by") or "").strip()
            verified_by = (hyp.get("verified_by") or "").strip()

            if not hyp.get("evidence_for") and claim_kind != "negative_search":
                issues.append(
                    ValidationIssue(
                        "error",
                        "ACCEPTED_WITHOUT_EVIDENCE",
                        hid,
                        "Accepted hypothesis must reference at least one supporting entry.",
                    )
                )
            if hyp.get("evidence_against") and not (hyp.get("decision_rationale") or "").strip():
                issues.append(
                    ValidationIssue(
                        "error",
                        "UNRESOLVED_CONTRADICTION",
                        hid,
                        "Accepted hypothesis has evidence_against but empty decision_rationale.",
                    )
                )
            if claim_kind in HIGH_STAKES_CLAIM_KINDS:
                if not found_by:
                    issues.append(
                        ValidationIssue(
                            "error",
                            "MISSING_FOUND_BY",
                            hid,
                            f"Accepted '{claim_kind}' claim must record found_by.",
                        )
                    )
                if not verified_by:
                    issues.append(
                        ValidationIssue(
                            "error",
                            "MISSING_VERIFICATION",
                            hid,
                            f"Accepted '{claim_kind}' claim requires independent verified_by.",
                        )
                    )
                elif found_by and verified_by.lower() == found_by.lower():
                    issues.append(
                        ValidationIssue(
                            "error",
                            "SELF_VERIFICATION",
                            hid,
                            f"verified_by ('{verified_by}') must differ from found_by ('{found_by}') for '{claim_kind}'.",
                        )
                    )

            if claim_kind == "negative_search":
                linked_search_ids = set(hyp.get("search_refs", []))
                linked_searches = [s for s in searches if s.get("id") in linked_search_ids]
                if not linked_searches:
                    issues.append(
                        ValidationIssue(
                            "error",
                            "NEGATIVE_WITHOUT_SEARCH_LOG",
                            hid,
                            "Accepted negative_search claim must cite search_refs in searches.jsonl.",
                        )
                    )
                else:
                    modes = {s.get("mode", "") for s in linked_searches}
                    has_manual_negative = any(
                        s.get("mode") == "manual_eyes" and s.get("outcome") in ("empty", "homonyms_only")
                        for s in linked_searches
                    )
                    if modes and modes.issubset(NON_EXHAUSTIVE_MODES):
                        issues.append(
                            ValidationIssue(
                                "error",
                                "NEGATIVE_ONLY_NON_EXHAUSTIVE",
                                hid,
                                f"Negative search supported only by non-exhaustive mode(s) {sorted(modes)}; requires manual coverage verification.",
                            )
                        )
                    elif not has_manual_negative:
                        issues.append(
                            ValidationIssue(
                                "error",
                                "NEGATIVE_NOT_CONFIRMED_EMPTY",
                                hid,
                                "Accepted negative_search requires at least one manual_eyes search with outcome 'empty' or 'homonyms_only'.",
                            )
                        )
                    for s in linked_searches:
                        if s.get("gaps") and not (hyp.get("decision_rationale") or "").strip():
                            issues.append(
                                ValidationIssue(
                                    "error",
                                    "UNADDRESSED_COVERAGE_GAP",
                                    hid,
                                    f"Search {s.get('id')} has coverage gaps; rationale must state exact bounds.",
                                )
                            )

    # 6. Searches log hygiene & source discovery tracking
    searched_source_ids: set[str] = set()
    for row in searches:
        sid = row.get("id", "SRCH-?")
        if row.get("source_id"):
            searched_source_ids.add(row["source_id"])
            if row["source_id"] not in sources:
                issues.append(ValidationIssue("error", "BROKEN_SOURCE_REF", sid, f"Search references missing source '{row['source_id']}'."))
        for fsid in row.get("found_source_ids") or []:
            if fsid not in sources:
                issues.append(ValidationIssue("error", "BROKEN_SOURCE_REF", sid, f"Discovery search references missing found_source '{fsid}'."))
        if row.get("outcome") == "sources_found" and not (row.get("found_source_ids") or []):
            issues.append(
                ValidationIssue(
                    "error",
                    "DISCOVERY_WITHOUT_SOURCE",
                    sid,
                    "Search with outcome='sources_found' must reference at least one registered source via found_source_ids.",
                )
            )
        if row.get("outcome") == "empty":
            if not row.get("mode"):
                issues.append(ValidationIssue("error", "EMPTY_SEARCH_NO_MODE", sid, "Empty search log row must specify 'mode'."))
            if not row.get("covered_range") and not row.get("query_variants"):
                issues.append(
                    ValidationIssue(
                        "error",
                        "EMPTY_SEARCH_NO_BOUNDS",
                        sid,
                        "Empty search log row must record covered_range or query_variants.",
                    )
                )

    for src_id, src in sources.items():
        if src.get("status") == "candidate" and src_id not in searched_source_ids:
            issues.append(
                ValidationIssue(
                    "warning",
                    "CANDIDATE_SOURCE_UNSEARCHED",
                    src_id,
                    f"Discovered candidate source '{src.get('title', src_id)}' has no search pass logged yet.",
                )
            )

    # 7. Anti-tunneling board check
    timebox = int(board.get("timebox_minutes", 60))
    lines = board.get("lines", [])
    ready_other = [ln for ln in lines if ln.get("status") == "active" and ln.get("ready_queue")]
    if len(ready_other) > 1 and all(int(ln.get("current_block_minutes", 0) or 0) >= timebox for ln in ready_other):
        issues.append(
            ValidationIssue(
                "warning",
                "ROTATION_CYCLE_COMPLETE",
                "board",
                f"All {len(ready_other)} active ready lines have reached the {timebox} min timebox; run `genkit next --reset-cycle` to start the next rotation cycle.",
            )
        )
    else:
        for ln in lines:
            spent = int(ln.get("current_block_minutes", 0) or 0)
            if ln.get("status") == "active" and spent > timebox and len(ready_other) > 1:
                issues.append(
                    ValidationIssue(
                        "warning",
                        "TUNNEL_TIMEBOX_EXCEEDED",
                        ln.get("id", "line"),
                        f"Line spent {spent} min (> {timebox} min timebox) while other active lines have ready queues. Run `genkit next`.",
                    )
                )

    return issues
