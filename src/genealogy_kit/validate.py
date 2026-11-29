"""Evidence, referential integrity, privacy, and anti-tunneling validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .store import RESERVED_IDS, SAFE_ID_RE, ProjectStore

HIGH_STAKES_CLAIM_KINDS = {"parentage", "identity", "death", "negative_search"}
VALID_CLAIM_KINDS = {"parentage", "identity", "death", "negative_search", "marriage", "origin", "other"}
VALID_CONFIDENCE = {"fact", "user_reported", "probable", "hypothesis", "lead"}
VALID_HYPOTHESIS_STATUS = {"open", "accepted", "rejected", "superseded", "unresolved"}
NON_EXHAUSTIVE_MODES = {"vision_reader", "htr", "fulltext_index", "catalog_only", "intake_staged"}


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


def has_confirmed_death(person: dict[str, Any]) -> bool:
    """Return True only when death has an attested date, place, or explicit confirmed=True flag."""
    death = person.get("death")
    if not isinstance(death, dict) or not death:
        return False
    if death.get("confirmed") is True:
        return True
    d = death.get("date")
    if isinstance(d, dict) and any(d.get(k) for k in ("value", "raw", "from", "to")):
        return True
    if isinstance(d, str) and d.strip():
        return True
    if isinstance(death.get("place"), str) and death["place"].strip():
        return True
    return False


def is_living_or_unknown(person: dict[str, Any]) -> bool:
    living = person.get("living", "unknown")
    if living is True:
        return True
    if living is False:
        return False
    return not has_confirmed_death(person)


def entry_touches_living(entry: dict[str, Any], people: dict[str, dict[str, Any]]) -> bool:
    """Conservatively report True if an entry mentions any living/unknown person."""
    for m in entry.get("mentions", []):
        pid = m.get("person_id")
        if pid and pid in people and is_living_or_unknown(people[pid]):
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
        for fobj in entry.get("files", []):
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

    # 6. Searches log hygiene
    for row in searches:
        sid = row.get("id", "SRCH-?")
        if row.get("source_id") and row["source_id"] not in sources:
            issues.append(ValidationIssue("error", "BROKEN_SOURCE_REF", sid, f"Search references missing source '{row['source_id']}'."))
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

    # 7. Anti-tunneling board check
    timebox = int(board.get("timebox_minutes", 60))
    lines = board.get("lines", [])
    ready_other = [ln for ln in lines if ln.get("status") == "active" and ln.get("ready_queue")]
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
