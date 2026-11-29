"""Importers for migrating legacy GEDCOM 5.5.1 files and structured scan folders into genkit."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .store import ProjectStore, next_prefixed_id, validate_safe_id

MONTH_NUM = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04",
    "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
    "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}


def _extract_calendar(part: str) -> tuple[str, str]:
    s = part.strip()
    for esc, cal_name in (
        ("@#DJULIAN@", "julian"),
        ("@#DHEBREW@", "hebrew"),
        ("@#DFRENCH R@", "french_republican"),
        ("@#DGREGORIAN@", "gregorian"),
    ):
        if esc in s:
            return cal_name, s.replace(esc, "").strip()
    return "gregorian", s


def _norm_date_token(tok: str, calendar: str) -> str:
    t = tok.strip()
    if calendar not in ("gregorian", "julian"):
        return t
    m_full = re.match(r"^(\d{1,2})\s+([A-Z]{3})\s+(\d{4})$", t, re.IGNORECASE)
    if m_full:
        mon = MONTH_NUM.get(m_full.group(2).upper())
        if mon:
            return f"{m_full.group(3)}-{mon}-{int(m_full.group(1)):02d}"
    m_my = re.match(r"^([A-Z]{3})\s+(\d{4})$", t, re.IGNORECASE)
    if m_my:
        mon = MONTH_NUM.get(m_my.group(1).upper())
        if mon:
            return f"{m_my.group(2)}-{mon}"
    m_y = re.match(r"^(\d{4})$", t)
    if m_y:
        return m_y.group(1)
    return t


def _parse_gedcom_date(raw: str) -> dict[str, Any]:
    s = raw.strip()
    m_bet = re.match(r"^BET\s+(.+?)\s+AND\s+(.+)$", s, re.IGNORECASE)
    if m_bet:
        cal1, part1 = _extract_calendar(m_bet.group(1))
        cal2, part2 = _extract_calendar(m_bet.group(2))
        if cal1 != cal2:
            # Mixed-calendar bounds: preserve verbatim raw string without corrupting either bound
            return {"raw": raw.strip(), "calendar": "mixed", "kind": "range"}
        return {
            "raw": raw.strip(),
            "calendar": cal1,
            "kind": "range",
            "from": _norm_date_token(part1, cal1),
            "to": _norm_date_token(part2, cal2),
        }

    calendar, rest = _extract_calendar(s)
    kind = "exact"
    for mod, kname in (("ABT ", "estimated"), ("EST ", "estimated"), ("CAL ", "estimated"), ("BEF ", "before"), ("AFT ", "after")):
        if rest.upper().startswith(mod):
            kind = kname
            rest = rest[len(mod) :].strip()
            break

    val = _norm_date_token(rest, calendar)
    precision = "year" if re.match(r"^\d{4}$", val) else ("month" if re.match(r"^\d{4}-\d{2}$", val) else "day")
    return {
        "raw": raw.strip(),
        "calendar": calendar,
        "kind": kind,
        "precision": precision,
        "value": val,
    }


def _parse_gedcom_name(raw: str) -> dict[str, str]:
    m = re.match(r"^(.*?)/([^/]*)/(.*)$", raw.strip())
    if not m:
        return {"given": raw.strip()}
    given_full = m.group(1).strip()
    surname = m.group(2).strip()
    parts = given_full.split()
    out: dict[str, str] = {}
    if parts:
        out["given"] = parts[0]
        if len(parts) > 1:
            out["patronymic"] = " ".join(parts[1:])
    if surname:
        out["surname"] = surname
    return out


def import_gedcom(store: ProjectStore, gedcom_path: Path, *, overwrite: bool = False) -> dict[str, int]:
    """Import INDI, FAM, and SOUR records from a GEDCOM 5.5.1 file into canonical JSON without silent clobber."""
    text = Path(gedcom_path).read_text(encoding="utf-8-sig", errors="replace")
    people = store.load_people()
    families = store.load_families()
    sources = store.load_sources()
    entries = store.load_entries()

    cur_kind: str | None = None
    cur_obj: dict[str, Any] | None = None
    cur_sub_tag: str | None = None
    cur_sub_obj: dict[str, Any] | None = None
    cur_l2_tag: str | None = None
    cur_sour_ref: dict[str, Any] | None = None

    imported_people = 0
    imported_families = 0
    imported_sources = 0
    imported_entries = 0

    def _clean_id(ptr: str) -> str:
        return validate_safe_id(ptr.strip().strip("@"), "gedcom_id")

    def _flush_sour_ref() -> None:
        nonlocal cur_sour_ref, imported_entries
        if not cur_sour_ref or not cur_obj:
            cur_sour_ref = None
            return
        sid = cur_sour_ref.get("source_id")
        if sid:
            eid = next_prefixed_id(entries.keys(), "E-")
            entry = {
                "id": eid,
                "source_id": sid,
                "kind": (cur_sub_tag or "gedcom_citation").lower(),
                "citation": {"note": cur_sour_ref.get("page") or "Imported GEDCOM citation"},
                "transcript": "",
                "mentions": [],
                "files": [],
            }
            entries[eid] = entry
            store.save_entry(entry)
            imported_entries += 1
            if cur_sub_obj is not None:
                cur_sub_obj.setdefault("source_entries", []).append(eid)
            cur_obj.setdefault("source_entries", []).append(eid)
            if cur_kind == "INDI":
                cur_obj["needs_source_citation"] = False
        cur_sour_ref = None

    def _flush_sub() -> None:
        nonlocal cur_sub_tag, cur_sub_obj, cur_l2_tag
        _flush_sour_ref()
        if cur_obj is None or cur_sub_tag is None or cur_sub_obj is None:
            cur_sub_tag = None
            cur_sub_obj = None
            cur_l2_tag = None
            return
        if cur_kind == "INDI":
            if cur_sub_tag == "BIRT":
                cur_obj["birth"] = cur_sub_obj
            elif cur_sub_tag == "DEAT":
                cur_obj["death"] = cur_sub_obj
                # Only mark deceased when DEAT carries Y, DATE, or PLAC (not a bare unconfirmed note)
                if cur_sub_obj.get("confirmed") or cur_sub_obj.get("date") or cur_sub_obj.get("place"):
                    cur_obj["living"] = False
            elif cur_sub_tag == "BURI":
                cur_obj["burial"] = cur_sub_obj
            elif cur_sub_tag == "OBJE":
                if cur_sub_obj.get("path"):
                    cur_obj.setdefault("media", []).append(cur_sub_obj)
            elif cur_sub_tag in ("OCCU", "RESI", "EDUC", "EVEN", "BAPM", "CHR"):
                cur_sub_obj["gedcom_tag"] = cur_sub_tag
                cur_obj.setdefault("events", []).append(cur_sub_obj)
        elif cur_kind == "FAM" and cur_sub_tag == "MARR":
            cur_obj["marriage"] = cur_sub_obj
        cur_sub_tag = None
        cur_sub_obj = None
        cur_l2_tag = None

    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            continue
        # Preserve leading spaces on CONC values by capturing everything after the single tag delimiter space
        m = re.match(r"^(\d+)\s+(?:(@[^@]+@)\s+)?([A-Z0-9_]+)(?: (.*))?$", line)
        if not m:
            continue
        level = int(m.group(1))
        xref = m.group(2)
        tag = m.group(3)
        raw_val = m.group(4) if m.group(4) is not None else ""
        val = raw_val.strip()

        if level == 0:
            _flush_sub()
            cur_kind = None
            cur_obj = None
            if xref and tag == "INDI":
                pid = _clean_id(xref)
                if pid in people and not overwrite:
                    raise ValueError(f"Person ID '{pid}' already exists in workspace; pass --overwrite to replace.")
                cur_kind = "INDI"
                cur_obj = {
                    "id": pid,
                    "names": {},
                    "living": "unknown",
                    "confidence": "probable",
                    "needs_source_citation": True,
                    "events": [],
                    "bio_notes": [],
                    "source_entries": [],
                    "media": [],
                    "families_as_child": [],
                    "families_as_spouse": [],
                }
                people[pid] = cur_obj
                imported_people += 1
            elif xref and tag == "FAM":
                fid = _clean_id(xref)
                if fid in families and not overwrite:
                    raise ValueError(f"Family ID '{fid}' already exists in workspace; pass --overwrite to replace.")
                cur_kind = "FAM"
                cur_obj = {
                    "id": fid,
                    "children": [],
                    "confidence": "probable",
                    "source_entries": [],
                }
                families[fid] = cur_obj
                imported_families += 1
            elif xref and tag == "SOUR":
                sid = _clean_id(xref)
                if sid in sources and not overwrite:
                    raise ValueError(f"Source ID '{sid}' already exists in workspace; pass --overwrite to replace.")
                cur_kind = "SOUR"
                cur_obj = {"id": sid, "title": sid}
                sources[sid] = cur_obj
                imported_sources += 1
            continue

        if cur_obj is None:
            continue

        if level == 1:
            _flush_sub()
            cur_l2_tag = None
            if cur_kind == "INDI":
                if tag == "NAME":
                    cur_obj["names"] = _parse_gedcom_name(val)
                elif tag == "SEX":
                    cur_obj["sex"] = val
                elif tag == "FAMC":
                    cur_obj["families_as_child"].append(_clean_id(val))
                elif tag == "FAMS":
                    cur_obj["families_as_spouse"].append(_clean_id(val))
                elif tag == "NOTE":
                    cur_obj["bio_notes"].append(val)
                    if "жив" in val.lower() or "living" in val.lower():
                        cur_obj["living"] = True
                elif tag == "SOUR" and val.startswith("@") and val.endswith("@"):
                    cur_sour_ref = {"source_id": _clean_id(val), "page": ""}
                elif tag in ("BIRT", "DEAT", "BURI", "OCCU", "RESI", "EDUC", "EVEN", "BAPM", "CHR", "OBJE"):
                    cur_sub_tag = tag
                    cur_sub_obj = {}
                    if tag == "DEAT" and val.upper() == "Y":
                        cur_sub_obj["confirmed"] = True
                    elif val and tag in ("OCCU", "EVEN"):
                        cur_sub_obj["note"] = val
            elif cur_kind == "FAM":
                if tag == "HUSB":
                    cur_obj["partner1"] = _clean_id(val)
                elif tag == "WIFE":
                    cur_obj["partner2"] = _clean_id(val)
                elif tag == "CHIL":
                    cur_obj["children"].append(_clean_id(val))
                elif tag == "SOUR" and val.startswith("@") and val.endswith("@"):
                    cur_sour_ref = {"source_id": _clean_id(val), "page": ""}
                elif tag == "MARR":
                    cur_sub_tag = "MARR"
                    cur_sub_obj = {}
            elif cur_kind == "SOUR":
                cur_sub_tag = tag
                if tag == "TITL":
                    cur_obj["title"] = val
                elif tag == "AUTH":
                    cur_obj["repository"] = val
                elif tag == "PUBL":
                    cur_obj["call_number"] = val
                elif tag == "NOTE":
                    cur_obj["notes"] = val
        elif level == 2:
            if cur_kind == "SOUR" and tag in ("CONT", "CONC"):
                sep = "\n" if tag == "CONT" else ""
                field_map = {"TITL": "title", "AUTH": "repository", "PUBL": "call_number", "NOTE": "notes"}
                key = field_map.get(cur_sub_tag or "")
                if key:
                    cur_obj[key] = cur_obj.get(key, "") + sep + raw_val
            elif cur_sour_ref is not None and tag == "PAGE":
                cur_sour_ref["page"] = val
            elif cur_kind == "INDI" and cur_sub_tag is None:
                if tag == "_MARNM":
                    cur_obj.setdefault("names", {})["surname"] = val
                elif tag == "NOTE" and cur_obj.get("names") is not None:
                    cur_obj["bio_notes"].append(val)
                    if "жив" in val.lower() or "living" in val.lower():
                        cur_obj["living"] = True
                elif tag in ("CONT", "CONC") and cur_obj.get("bio_notes"):
                    sep = "\n" if tag == "CONT" else ""
                    cur_obj["bio_notes"][-1] += sep + raw_val
            elif cur_sub_obj is not None:
                if tag != "SOUR":
                    _flush_sour_ref()
                cur_l2_tag = tag
                if tag == "DATE":
                    cur_sub_obj["date"] = _parse_gedcom_date(val)
                elif tag == "PLAC":
                    cur_sub_obj["place"] = val
                elif tag == "TYPE":
                    cur_sub_obj["type"] = val
                elif tag == "NOTE":
                    cur_sub_obj["note"] = (cur_sub_obj.get("note", "") + " " + val).strip()
                elif tag == "FILE":
                    cur_sub_obj["path"] = val
                elif tag == "TITL":
                    cur_sub_obj["title"] = val
                elif tag == "SOUR" and val.startswith("@") and val.endswith("@"):
                    cur_sour_ref = {"source_id": _clean_id(val), "page": ""}
        elif level == 3:
            if cur_sour_ref is not None and tag == "PAGE":
                cur_sour_ref["page"] = val
            elif cur_sub_obj is not None:
                if tag == "TITL":
                    cur_sub_obj["title"] = val
                elif tag in ("CONT", "CONC") and cur_l2_tag == "NOTE":
                    sep = "\n" if tag == "CONT" else ""
                    cur_sub_obj["note"] = cur_sub_obj.get("note", "") + sep + raw_val

    _flush_sub()
    store.save_people(people)
    store.save_families(families)
    store.save_sources(sources)
    return {
        "people": imported_people,
        "families": imported_families,
        "sources": imported_sources,
        "entries": imported_entries,
    }


def import_scans(store: ProjectStore, scans_dir: Path) -> dict[str, int]:
    """Parse structured scan filenames (<year>-<subject>_<archive-ref>_<frame>.jpg) into draft sources & entries."""
    scans_dir = Path(scans_dir).resolve()
    if not scans_dir.is_dir():
        raise FileNotFoundError(f"Scans directory not found: {scans_dir}")

    sources = store.load_sources()
    entries = store.load_entries()
    source_by_key: dict[str, str] = {
        f"{s.get('repository', '')}|{s.get('call_number', '')}": sid for sid, s in sources.items()
    }

    all_files = sorted(
        p for p in scans_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".pdf", ".tif", ".tiff"}
    )
    crops_by_stem: dict[str, Path] = {}
    originals: list[Path] = []
    for p in all_files:
        if p.stem.endswith("_crop"):
            crops_by_stem[p.stem[:-5]] = p
        else:
            originals.append(p)

    created_sources = 0
    created_entries = 0
    paired_crops = 0
    standalone_crops = 0
    linked_people = 0

    matched_crop_stems: set[str] = set()

    def _register_file(p: Path, crop_match: Path | None, is_standalone_crop: bool) -> None:
        nonlocal created_sources, created_entries, paired_crops
        stem_for_parse = p.stem[:-5] if is_standalone_crop and p.stem.endswith("_crop") else p.stem
        parts = stem_for_parse.split("_")
        head = parts[0]
        archive_part = parts[1] if len(parts) > 1 else "unspecified"
        frame_part = parts[2] if len(parts) > 2 else ""

        m_year = re.match(r"^(\d{4})-(.+)$", head)
        year = m_year.group(1) if m_year else ""
        desc = m_year.group(2) if m_year else head

        src_key = f"{archive_part}|{archive_part}"
        sid = source_by_key.get(src_key)
        if not sid:
            sid = next_prefixed_id(sources.keys(), "S")
            sources[sid] = {
                "id": sid,
                "title": f"Imported scan collection ({archive_part})",
                "repository": archive_part,
                "call_number": archive_part,
                "access_mode": "imported_local_scan",
            }
            source_by_key[src_key] = sid
            created_sources += 1

        try:
            rel_path = str(p.relative_to(store.root))
        except ValueError:
            rel_path = str(p)

        files_list = [{"path": rel_path, "kind": "crop" if is_standalone_crop else "original", "title": desc}]
        if crop_match:
            paired_crops += 1
            try:
                crop_rel = str(crop_match.relative_to(store.root))
            except ValueError:
                crop_rel = str(crop_match)
            files_list.append({"path": crop_rel, "kind": "crop", "title": f"{desc} (crop)"})

        citation: dict[str, Any] = {"note": f"Imported from filename {p.name}"}
        m_fs = re.search(r"fs(\d+)-i(\d+)", frame_part, re.IGNORECASE)
        m_img = re.search(r"-i(\d+)$", archive_part + "-" + frame_part, re.IGNORECASE)
        if m_fs:
            citation["film_id"] = m_fs.group(1).zfill(9)
            citation["image"] = int(m_fs.group(2))
        elif m_img:
            citation["image"] = int(m_img.group(1))
        elif frame_part:
            citation["entry_no"] = frame_part

        eid = next_prefixed_id(entries.keys(), "E-")
        entry = {
            "id": eid,
            "source_id": sid,
            "kind": "imported_scan",
            "citation": citation,
            "date": {"raw": year, "calendar": "gregorian", "kind": "exact", "precision": "year", "value": year} if year else {},
            "transcript": "",
            "mentions": [],
            "files": files_list,
            "needs_transcription": True,
        }
        entries[eid] = entry
        store.save_entry(entry)
        created_entries += 1

    for p in originals:
        crop_match = crops_by_stem.get(p.stem)
        if crop_match:
            matched_crop_stems.add(p.stem)
        _register_file(p, crop_match, False)

    # Also register standalone *_crop.* files so no scan is silently skipped
    for stem, crop_path in sorted(crops_by_stem.items()):
        if stem not in matched_crop_stems:
            standalone_crops += 1
            _register_file(crop_path, None, True)

    # Cross-link existing people[].media paths with imported entry files
    path_to_eid: dict[str, str] = {}
    for eid, e in entries.items():
        for fobj in e.get("files", []):
            fp = str(fobj.get("path") or "")
            if fp:
                path_to_eid[fp] = eid
                path_to_eid[Path(fp).name] = eid

    people = store.load_people()
    people_changed = False
    for pid, person in people.items():
        for media in person.get("media", []):
            mp = str(media.get("path") or "")
            eid = path_to_eid.get(mp) or path_to_eid.get(Path(mp).name)
            if eid and eid not in person.get("source_entries", []):
                person.setdefault("source_entries", []).append(eid)
                people_changed = True
                linked_people += 1
    if people_changed:
        store.save_people(people)

    store.save_sources(sources)
    return {
        "sources": created_sources,
        "entries": created_entries,
        "paired_crops": paired_crops,
        "standalone_crops": standalone_crops,
        "linked_people_media": linked_people,
    }
