"""Standards-compliant GEDCOM 5.5.1 exporter with strict living-person redaction and self-validation."""

from __future__ import annotations

import re
from typing import Any

from . import __version__
from .store import ProjectStore
from .validate import entry_touches_living, event_touches_living, is_living_or_unknown

STANDARD_EVENT_TAGS = {
    "OCCU",
    "RESI",
    "EDUC",
    "BAPM",
    "CHR",
    "IMMI",
    "EMIG",
    "RELI",
    "PROP",
    "GRAD",
    "NATU",
    "CENS",
    "RETI",
    "TITL",
    "PROB",
    "WILL",
}
ATTRIBUTE_VALUE_TAGS = {"OCCU", "EDUC", "TITL", "RELI", "PROP"}

MAX_LINE_BYTES = 250  # Headroom under the 255-byte GEDCOM 5.5.1 limit (excluding CRLF)

MONTH_MAP = {
    1: "JAN", 2: "FEB", 3: "MAR", 4: "APR",
    5: "MAY", 6: "JUN", 7: "JUL", 8: "AUG",
    9: "SEP", 10: "OCT", 11: "NOV", 12: "DEC",
}

GEDCOM_LANGUAGE_MAP = {
    "en": "English",
    "english": "English",
    "ru": "Russian",
    "russian": "Russian",
    "de": "German",
    "german": "German",
    "fr": "French",
    "french": "French",
    "es": "Spanish",
    "spanish": "Spanish",
    "pl": "Polish",
    "polish": "Polish",
    "et": "Estonian",
    "estonian": "Estonian",
    "fi": "Finnish",
    "finnish": "Finnish",
}


def _normalize_gedcom_lang(lang: str | None) -> str:
    if not lang:
        return "English"
    return GEDCOM_LANGUAGE_MAP.get(lang.strip().lower(), lang.strip())


def _truncate_utf8_bytes(value: str, max_bytes: int) -> str:
    """Fit a single-line GEDCOM field (e.g., PAGE, SUBM.NAME) cleanly within max_bytes."""
    clean = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    encoded = clean.encode("utf-8")
    if len(encoded) <= max_bytes:
        return clean
    cut = max(1, max_bytes - 3)
    while cut > 0 and (encoded[cut] & 0xC0) == 0x80:
        cut -= 1
    return encoded[:cut].decode("utf-8").rstrip() + "..."


def _wrap_gedcom_value(level: int, tag: str, value: str, *, allow_conc: bool = True) -> list[str]:
    """Emit GEDCOM lines wrapped safely at <=255 UTF-8 bytes without trailing/leading space corruption."""
    if not allow_conc:
        prefix = f"{level} {tag} "
        budget = MAX_LINE_BYTES - len(prefix.encode("utf-8"))
        return [prefix + _truncate_utf8_bytes(value, max(24, budget))]

    lines: list[str] = []
    paragraphs = value.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for p_idx, raw_para in enumerate(paragraphs):
        para = raw_para.rstrip(" \t")
        cur_level = level if p_idx == 0 else level + 1
        cur_tag = tag if p_idx == 0 else "CONT"
        prefix = f"{cur_level} {cur_tag}"
        if not para:
            lines.append(prefix)
            continue

        remaining = para
        first_chunk = True
        while remaining:
            chunk_prefix = f"{prefix} " if first_chunk else f"{level + 1} CONC "
            budget = max(20, MAX_LINE_BYTES - len(chunk_prefix.encode("utf-8")))
            encoded = remaining.encode("utf-8")
            if len(encoded) <= budget:
                lines.append(chunk_prefix + remaining)
                break
            # Find safe UTF-8 boundary
            cut = budget
            while cut > 0 and (encoded[cut] & 0xC0) == 0x80:
                cut -= 1
            piece = encoded[:cut].decode("utf-8")
            rest = remaining[len(piece) :]
            # Per GEDCOM 5.5.1, avoid splitting right next to whitespace so neither line ends/starts with a space
            while len(piece) > 1 and (piece[-1].isspace() or (rest and rest[0].isspace())):
                rest = piece[-1] + rest
                piece = piece[:-1]
            lines.append(chunk_prefix + piece)
            remaining = rest
            first_chunk = False
    return lines


def _format_iso_date_part(val: str) -> str:
    m = re.match(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$", val.strip())
    if not m:
        return val.strip()
    year, month, day = m.group(1), m.group(2), m.group(3)
    if month and day:
        return f"{int(day)} {MONTH_MAP.get(int(month), month)} {year}"
    if month:
        return f"{MONTH_MAP.get(int(month), month)} {year}"
    return year


def format_gedcom_date(date_obj: dict[str, Any] | str | None) -> str | None:
    if not date_obj:
        return None
    if isinstance(date_obj, str):
        return _format_iso_date_part(date_obj)

    cal = str(date_obj.get("calendar") or "gregorian").lower()
    kind = str(date_obj.get("kind") or "exact").lower()

    # Only Gregorian and Julian share the standard JAN..DEC month abbreviations safely
    if cal not in ("gregorian", "julian"):
        raw = date_obj.get("raw") or date_obj.get("value")
        return f"({cal}: {raw})" if raw else None

    cal_prefix = "@#DJULIAN@ " if cal == "julian" else ""

    if kind == "range" and date_obj.get("from") and date_obj.get("to"):
        return f"BET {cal_prefix}{_format_iso_date_part(date_obj['from'])} AND {cal_prefix}{_format_iso_date_part(date_obj['to'])}"
    if kind == "estimated" and date_obj.get("value"):
        return f"ABT {cal_prefix}{_format_iso_date_part(date_obj['value'])}"
    if kind == "before" and date_obj.get("value"):
        return f"BEF {cal_prefix}{_format_iso_date_part(date_obj['value'])}"
    if kind == "after" and date_obj.get("value"):
        return f"AFT {cal_prefix}{_format_iso_date_part(date_obj['value'])}"
    if date_obj.get("value"):
        return f"{cal_prefix}{_format_iso_date_part(date_obj['value'])}"
    if date_obj.get("raw"):
        return f"({date_obj['raw']})"
    return None


def _format_gedcom_name(person: dict[str, Any]) -> str:
    names = person.get("names") or {}
    given = " ".join(x for x in (names.get("given"), names.get("patronymic")) if x).strip()
    surname = (names.get("surname") or names.get("maiden") or "").strip()
    if given or surname:
        return f"{given} /{surname}/".strip()
    return person.get("label") or person["id"]


def _format_entry_page(entry: dict[str, Any]) -> str:
    cit = entry.get("citation") or {}
    parts: list[str] = []
    film = cit.get("film_id") or cit.get("dgs")
    if film:
        parts.append(f"film {film}")
    if cit.get("item"):
        parts.append(f"item {cit['item']}")
    if cit.get("leaf"):
        parts.append(f"leaf {cit['leaf']}")
    if cit.get("image"):
        parts.append(f"image {cit['image']}")
    if cit.get("entry_no"):
        parts.append(f"entry {cit['entry_no']}")
    if cit.get("url"):
        parts.append(str(cit["url"]))
    if cit.get("note"):
        parts.append(str(cit["note"]))
    return ", ".join(parts) if parts else entry["id"]


def _emit_source_citations(
    level: int,
    entry_ids: list[str],
    entries: dict[str, dict[str, Any]],
    people: dict[str, dict[str, Any]],
    out: list[str],
    used_sources: set[str],
    *,
    public: bool = False,
) -> None:
    seen: set[tuple[str, str]] = set()
    for eid in entry_ids:
        entry = entries.get(eid)
        if not entry:
            continue
        if public and entry_touches_living(entry, people):
            continue
        sid = entry.get("source_id")
        if not sid:
            continue
        page = _format_entry_page(entry)
        key = (sid, page)
        if key in seen:
            continue
        seen.add(key)
        used_sources.add(sid)
        out.append(f"{level} SOUR @{sid}@")
        out.extend(_wrap_gedcom_value(level + 1, "PAGE", f"[{eid}] {page}", allow_conc=False))


def _emit_event(
    tag: str,
    event: dict[str, Any],
    entries: dict[str, dict[str, Any]],
    people: dict[str, dict[str, Any]],
    out: list[str],
    used_sources: set[str],
    *,
    is_custom: bool = False,
    public: bool = False,
) -> None:
    if is_custom:
        out.append("1 EVEN")
        ev_type = str(event.get("type") or event.get("category") or "").strip()
        if event.get("value") and ev_type:
            out.extend(_wrap_gedcom_value(2, "TYPE", f"{ev_type}: {event['value']}", allow_conc=False))
        elif ev_type:
            out.extend(_wrap_gedcom_value(2, "TYPE", ev_type, allow_conc=False))
        elif event.get("value"):
            out.extend(_wrap_gedcom_value(2, "TYPE", str(event["value"]), allow_conc=False))
    elif tag in ATTRIBUTE_VALUE_TAGS and event.get("value"):
        out.extend(_wrap_gedcom_value(1, tag, str(event["value"]), allow_conc=False))
    else:
        out.append(f"1 {tag}")
    dstr = format_gedcom_date(event.get("date"))
    if dstr:
        out.extend(_wrap_gedcom_value(2, "DATE", dstr, allow_conc=False))
    if event.get("place"):
        out.extend(_wrap_gedcom_value(2, "PLAC", str(event["place"]), allow_conc=False))
    if not is_custom and tag not in ATTRIBUTE_VALUE_TAGS and event.get("value") and not public:
        out.extend(_wrap_gedcom_value(2, "NOTE", str(event["value"])))
    if event.get("note") and not public:
        out.extend(_wrap_gedcom_value(2, "NOTE", str(event["note"])))
    _emit_source_citations(2, event.get("source_entries", []), entries, people, out, used_sources, public=public)


def export_gedcom(store: ProjectStore, *, public: bool = False) -> str:
    cfg = store.load_config()
    people = store.load_people()
    families = store.load_families()
    sources = store.load_sources()
    entries = store.load_entries()

    # Collect media paths linked to living-touching entries so --public never leaks shared scans
    living_media_paths: set[str] = set()
    if public:
        for e in entries.values():
            if entry_touches_living(e, people):
                for fobj in e.get("files", []):
                    if fobj.get("path"):
                        living_media_paths.add(fobj["path"])

    # Pick a collision-free submitter ID
    all_ids = set(people.keys()) | set(families.keys()) | set(sources.keys())
    subm_id = "SUBM1" if "SUBM1" not in all_ids else "SUBM_GENKIT"
    used_sources: set[str] = set()

    out: list[str] = [
        "0 HEAD",
        "1 SOUR GENKIT",
        f"2 VERS {__version__}",
        "2 NAME Genealogy Agent Kit",
        f"1 SUBM @{subm_id}@",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
        f"1 LANG {_normalize_gedcom_lang(cfg.get('language'))}",
    ]
    if cfg.get("title"):
        out.extend(_wrap_gedcom_value(1, "NOTE", str(cfg["title"])))

    out.append(f"0 @{subm_id}@ SUBM")
    out.extend(_wrap_gedcom_value(1, "NAME", str(cfg.get("submitter") or "Genealogy Researcher"), allow_conc=False))

    # Individuals
    for pid in sorted(people.keys()):
        p = people[pid]
        redact = public and is_living_or_unknown(p)
        out.append(f"0 @{pid}@ INDI")
        if redact:
            out.append("1 NAME Living /Private/")
            out.append("1 NOTE Redacted for living-person privacy.")
        else:
            out.extend(_wrap_gedcom_value(1, "NAME", _format_gedcom_name(p), allow_conc=False))
            maiden = (p.get("names") or {}).get("maiden")
            surname = (p.get("names") or {}).get("surname")
            if maiden and surname and maiden != surname:
                out.extend(_wrap_gedcom_value(2, "_MARNM", surname, allow_conc=False))
            sex = p.get("sex")
            if sex in ("M", "F", "U"):
                out.append(f"1 SEX {sex}")
            elif sex == "X":
                out.append("1 SEX U")
                out.append("1 NOTE Gender recorded as X (mapped to U for GEDCOM 5.5.1 compatibility).")
            if p.get("birth") and not (public and event_touches_living(p["birth"], entries, people)):
                _emit_event("BIRT", p["birth"], entries, people, out, used_sources, public=public)
            if p.get("death") and not (public and event_touches_living(p["death"], entries, people)):
                _emit_event("DEAT", p["death"], entries, people, out, used_sources, public=public)
            if p.get("burial") and not (public and event_touches_living(p["burial"], entries, people)):
                _emit_event("BURI", p["burial"], entries, people, out, used_sources, public=public)
            for ev in p.get("events", []):
                if public and event_touches_living(ev, entries, people):
                    continue
                ev_tag = str(ev.get("gedcom_tag") or "EVEN").upper()
                if ev_tag in STANDARD_EVENT_TAGS:
                    _emit_event(ev_tag, ev, entries, people, out, used_sources, public=public)
                else:
                    _emit_event("EVEN", ev, entries, people, out, used_sources, is_custom=True, public=public)
            if p.get("confidence"):
                out.extend(_wrap_gedcom_value(1, "NOTE", f"Confidence: [{p['confidence']}]"))
            if not public:
                for note in p.get("bio_notes", []):
                    out.extend(_wrap_gedcom_value(1, "NOTE", str(note)))
            _emit_source_citations(1, p.get("source_entries", []), entries, people, out, used_sources, public=public)
            for media in p.get("media", []):
                path = media.get("path")
                if not path:
                    continue
                if public and (path in living_media_paths or path.startswith("/")):
                    continue
                ext = path.rsplit(".", 1)[-1].lower() if "." in path else "jpg"
                out.append("1 OBJE")
                out.extend(_wrap_gedcom_value(2, "FILE", path, allow_conc=False))
                out.append(f"3 FORM {ext}")
                if media.get("title"):
                    out.extend(_wrap_gedcom_value(2, "TITL", str(media["title"]), allow_conc=False))

        for fid in p.get("families_as_child", []):
            if fid in families:
                out.append(f"1 FAMC @{fid}@")
        for fid in p.get("families_as_spouse", []):
            if fid in families:
                out.append(f"1 FAMS @{fid}@")

    # Families
    for fid in sorted(families.keys()):
        fam = families[fid]
        out.append(f"0 @{fid}@ FAM")
        if fam.get("partner1") in people:
            out.append(f"1 HUSB @{fam['partner1']}@")
        if fam.get("partner2") in people:
            out.append(f"1 WIFE @{fam['partner2']}@")
        for cid in fam.get("children", []):
            if cid in people:
                out.append(f"1 CHIL @{cid}@")

        # In --public mode, redact family events/citations if ANY spouse OR ANY child is living/unknown
        fam_members = [x for x in (fam.get("partner1"), fam.get("partner2"), *fam.get("children", [])) if x in people]
        redact_fam = public and any(is_living_or_unknown(people[m]) for m in fam_members)
        if not redact_fam and fam.get("marriage"):
            _emit_event("MARR", fam["marriage"], entries, people, out, used_sources, public=public)
        if not redact_fam:
            _emit_source_citations(1, fam.get("source_entries", []), entries, people, out, used_sources, public=public)

    # Top-level Sources (in --public mode, emit only sources actually cited by public records)
    for sid in sorted(sources.keys()):
        if public and sid not in used_sources:
            continue
        src = sources[sid]
        out.append(f"0 @{sid}@ SOUR")
        out.extend(_wrap_gedcom_value(1, "TITL", str(src.get("title") or sid)))
        if src.get("repository"):
            out.extend(_wrap_gedcom_value(1, "AUTH", str(src["repository"])))
        if src.get("call_number"):
            out.extend(_wrap_gedcom_value(1, "PUBL", str(src["call_number"])))
        if not public:
            note_parts = []
            if src.get("url"):
                note_parts.append(f"URL: {src['url']}")
            if src.get("access_mode"):
                note_parts.append(f"Access: {src['access_mode']}")
            if src.get("notes"):
                note_parts.append(str(src["notes"]))
            if note_parts:
                out.extend(_wrap_gedcom_value(1, "NOTE", " | ".join(note_parts)))

    out.append("0 TRLR")
    return "\n".join(out) + "\n"


def validate_gedcom_text(text: str) -> list[str]:
    """Structural GEDCOM 5.5.1 validator (zero external deps)."""
    errors: list[str] = []
    lines = text.splitlines()
    if not lines or lines[0] != "0 HEAD":
        errors.append("GEDCOM must start with '0 HEAD'.")
    if not lines or lines[-1] != "0 TRLR":
        errors.append("GEDCOM must end with '0 TRLR'.")

    defined: dict[str, str] = {}
    referenced: list[tuple[str, str]] = []
    head_subm_ptr: str | None = None
    in_head = False

    for idx, line in enumerate(lines, start=1):
        b_len = len(line.encode("utf-8"))
        if b_len > 255:
            errors.append(f"Line {idx} exceeds 255 UTF-8 bytes ({b_len} bytes).")
        if line.startswith("0 "):
            in_head = line == "0 HEAD"
        if in_head and line.startswith("1 SUBM "):
            head_subm_ptr = line.split(" ", 2)[2].strip()

        m_def = re.match(r"^0 (@[^@]+@) (INDI|FAM|SOUR|SUBM|REPO|NOTE|OBJE)$", line)
        if m_def:
            xref, rec_type = m_def.group(1), m_def.group(2)
            if xref in defined:
                errors.append(f"Duplicate GEDCOM xref '{xref}' at line {idx}.")
            defined[xref] = rec_type

        m_ref = re.match(r"^\d+ (HUSB|WIFE|CHIL|FAMC|FAMS|SOUR|SUBM|REPO) (@[^@]+@)$", line)
        if m_ref:
            referenced.append((m_ref.group(1), m_ref.group(2)))

    if not head_subm_ptr:
        errors.append("Missing required HEAD.SUBM pointer for GEDCOM 5.5.1.")
    elif defined.get(head_subm_ptr) != "SUBM":
        errors.append(f"HEAD.SUBM pointer '{head_subm_ptr}' does not resolve to a SUBM record.")

    expected_type = {
        "HUSB": "INDI", "WIFE": "INDI", "CHIL": "INDI",
        "FAMC": "FAM", "FAMS": "FAM",
        "SOUR": "SOUR", "SUBM": "SUBM", "REPO": "REPO",
    }
    for tag, ptr in referenced:
        if ptr not in defined:
            errors.append(f"Dangling GEDCOM pointer {tag} {ptr}.")
        elif defined[ptr] != expected_type[tag]:
            errors.append(f"GEDCOM pointer type mismatch: {tag} {ptr} points to {defined[ptr]}.")

    return errors
