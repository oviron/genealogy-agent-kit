"""Deterministic, tool-agnostic CLI (`genkit`) for Genealogy Agent Kit."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from .adapters import install_claude_adapter, run_doctor
from .board import recommend_next, reset_rotation_cycle, upsert_line
from .coverage import BIO_FACETS, FACET_TO_GEDCOM, build_coverage_report
from .gedcom_export import export_gedcom, validate_gedcom_text
from .html_export import export_html
from .importers import import_gedcom, import_scans
from .intake import crop_entry, intake_frames
from .markdown_export import (
    export_board_md,
    export_people_md,
    export_scans_readme_md,
    export_sources_md,
)
from .store import DEFAULT_PROJECT_CONFIG, ProjectStore, utc_now_iso, write_json_atomic, write_text_atomic
from .telemetry import record_event, summarize_telemetry
from .validate import ValidationIssue, validate_project


def _emit(payload: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif isinstance(payload, str):
        print(payload)
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))


def _maybe_log(
    store: ProjectStore,
    event_type: str,
    *,
    t0: float,
    ok: bool = True,
    actor: str = "",
    line: str = "",
    meta: dict[str, Any] | None = None,
) -> None:
    if os.environ.get("GENKIT_NO_TELEMETRY") == "1":
        return
    if not store.config_path.exists():
        return
    dur = int((time.monotonic() - t0) * 1000)
    record_event(store.root, event_type, actor=actor, line=line, ok=ok, duration_ms=dur, meta=meta)


def _cmd_init(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    packs = [p.strip() for p in args.packs.split(",") if p.strip()] if args.packs else []
    store.init(title=args.title, submitter=args.submitter, language=args.language, packs=packs)
    _maybe_log(store, "cli_init", t0=t0, meta={"packs": packs})
    _emit({"status": "initialized", "project": str(store.root), "packs": packs}, args.json)
    return 0


def _cmd_configure(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    cfg = store.load_config()
    team = cfg.setdefault("team", json.loads(json.dumps(DEFAULT_PROJECT_CONFIG["team"])))

    if args.title is not None:
        cfg["title"] = args.title
    if args.submitter is not None:
        cfg["submitter"] = args.submitter
    if args.language is not None:
        cfg["language"] = args.language
    if args.regions is not None:
        cfg["regions"] = [r.strip() for r in args.regions.split(",") if r.strip()]
    if args.packs is not None:
        cfg["regional_packs"] = [p.strip() for p in args.packs.split(",") if p.strip()]
    if args.primary_client is not None:
        team["primary_client"] = args.primary_client
    if args.primary_model is not None:
        team["primary_model"] = args.primary_model
    if args.subagents is not None:
        team["subagents_enabled"] = args.subagents == "true"
    if args.reader_model is not None:
        team["reader_model"] = args.reader_model
    if args.scout_model is not None:
        team["scout_model"] = args.scout_model
    if args.partner_engine is not None:
        team["partner_engine"] = args.partner_engine
    if args.partner_mode is not None:
        team["partner_mode"] = args.partner_mode
    if args.partner_command is not None:
        team["partner_command"] = args.partner_command
    if args.browser is not None:
        team["browser_channel"] = args.browser
    if args.complete_onboarding:
        cfg["onboarding_completed"] = True

    write_json_atomic(store.config_path, cfg)
    _maybe_log(
        store,
        "cli_configure",
        t0=t0,
        meta={
            "primary_client": team.get("primary_client"),
            "partner_engine": team.get("partner_engine"),
            "onboarding_completed": cfg.get("onboarding_completed"),
        },
    )
    _emit(cfg, args.json)
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    cfg = store.load_config()
    people = store.load_people()
    families = store.load_families()
    sources = store.load_sources()
    entries = store.load_entries()
    hyps = store.load_hypotheses()
    searches = store.load_searches()
    board = store.load_board()
    summary = {
        "title": cfg.get("title"),
        "project": str(store.root),
        "onboarding_completed": bool(cfg.get("onboarding_completed", False)),
        "regions": cfg.get("regions", []),
        "regional_packs": cfg.get("regional_packs", []),
        "team": cfg.get("team", {}),
        "counts": {
            "people": len(people),
            "families": len(families),
            "sources": len(sources),
            "entries": len(entries),
            "hypotheses_open": sum(1 for h in hyps.values() if h.get("status") in ("open", "unresolved")),
            "hypotheses_total": len(hyps),
            "searches": len(searches),
            "board_lines": len(board.get("lines", [])),
        },
        "next": recommend_next(store).get("recommended"),
    }
    _emit(summary, args.json)
    return 0


def _cmd_next(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    cycle_reset = reset_rotation_cycle(store) if getattr(args, "reset_cycle", False) else None
    rec = recommend_next(store)
    if cycle_reset is not None:
        rec["cycle_reset"] = cycle_reset
    _maybe_log(
        store,
        "cli_next",
        t0=t0,
        line=(rec.get("recommended") or {}).get("line_id", ""),
        meta={
            "over_timebox": rec.get("lines_over_timebox", []),
            "cycle_complete": rec.get("cycle_complete", False),
            **({"cycle_reset": cycle_reset["rotation_cycle"]} if cycle_reset is not None else {}),
        },
    )
    _emit(rec, args.json)
    return 0


def _cmd_board_update(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    line = upsert_line(
        store,
        args.line,
        name=args.name,
        status=args.status,
        priority=args.priority,
        owner=args.owner,
        current_question=args.question,
        blocker=args.blocker,
        return_trigger=args.return_trigger,
        add_minutes=args.add_minutes,
        reset_block=args.reset_block,
        clear_queue=args.clear_queue,
        push_steps=args.push_step,
        remove_steps=args.remove_step,
        pop_step=args.pop_step,
        touch=args.touch,
    )
    _maybe_log(
        store,
        "cli_board_update",
        t0=t0,
        line=args.line,
        actor=args.owner or "",
        meta={"status": line.get("status"), "add_minutes": args.add_minutes},
    )
    _emit(line, args.json)
    return 0


def _build_date_obj(raw: str, calendar: str = "gregorian", explicit_kind: str | None = None) -> dict[str, Any]:
    """Parse date qualifiers (ABT/CA/~/ок., BEF/BEFORE/до, AFT/AFTER/после, BET..AND/..) into structured DateObj."""
    import re

    text = raw.strip()
    if explicit_kind and explicit_kind != "exact":
        return {"raw": text, "calendar": calendar, "kind": explicit_kind, "value": text}

    m_bet = re.match(r"(?i)^BET\.?\s+(.+?)\s+AND\s+(.+)$", text)
    if m_bet:
        return {
            "raw": text,
            "calendar": calendar,
            "kind": "range",
            "from": m_bet.group(1).strip(),
            "to": m_bet.group(2).strip(),
        }
    if ".." in text:
        left, right = text.split("..", 1)
        left, right = left.strip(), right.strip()
        if left or right:
            return {
                "raw": text,
                "calendar": calendar,
                "kind": "range",
                **({"from": left} if left else {}),
                **({"to": right} if right else {}),
            }

    for pattern, kind in (
        (r"(?i)^(?:ABT\.?|CA\.?|CIRCA|EST\.?|ОК\.?|ОКОЛО)\s+(.+)$", "estimated"),
        (r"^~\s*(.+)$", "estimated"),
        (r"(?i)^(?:BEF\.?|BEFORE|ДО)\s+(.+)$", "before"),
        (r"(?i)^(?:AFT\.?|AFTER|ПОСЛЕ)\s+(.+)$", "after"),
    ):
        m = re.match(pattern, text)
        if m:
            return {"raw": text, "calendar": calendar, "kind": kind, "value": m.group(1).strip()}

    return {"raw": text, "calendar": calendar, "kind": "exact", "value": text}


def _cmd_add_person(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    living_val: Any = "unknown"
    if args.living == "true":
        living_val = True
    elif args.living == "false":
        living_val = False
    entry_refs = list(getattr(args, "entry", None) or [])
    if entry_refs:
        known_entries = store.load_entries()
        for eid in entry_refs:
            if eid not in known_entries:
                raise ValueError(f"Unknown entry_id: {eid}")
    person: dict[str, Any] = {
        "names": {k: v for k, v in (("given", args.given), ("patronymic", args.patronymic), ("surname", args.surname), ("maiden", args.maiden)) if v},
        "sex": args.sex,
        "living": living_val,
        "confidence": args.confidence,
        "bio_notes": [args.note] if args.note else [],
        "source_entries": list(entry_refs),
    }
    if args.id:
        person["id"] = args.id
    if args.birth_date or args.birth_place:
        person["birth"] = {
            **({"date": _build_date_obj(args.birth_date, args.calendar)} if args.birth_date else {}),
            **({"place": args.birth_place} if args.birth_place else {}),
            **({"source_entries": list(entry_refs)} if entry_refs else {}),
        }
    if args.death_date or args.death_place:
        person["death"] = {
            **({"date": _build_date_obj(args.death_date, args.calendar)} if args.death_date else {}),
            **({"place": args.death_place} if args.death_place else {}),
            **({"source_entries": list(entry_refs)} if entry_refs else {}),
        }
        if args.living == "unknown":
            person["living"] = False
    if args.burial_date or args.burial_place:
        person["burial"] = {
            **({"date": _build_date_obj(args.burial_date, args.calendar)} if args.burial_date else {}),
            **({"place": args.burial_place} if args.burial_place else {}),
            **({"source_entries": list(entry_refs)} if entry_refs else {}),
        }
        if args.living == "unknown":
            person["living"] = False
    saved = store.add_person(person)
    _maybe_log(store, "cli_add_person", t0=t0, meta={"confidence": saved.get("confidence")})
    _emit(saved, args.json)
    return 0


def _cmd_add_event(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    if args.from_json:
        event = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        person_id = args.person or event.pop("person_id", None)
        if not person_id:
            raise ValueError("Specify --person or include person_id in --from-json")
    else:
        person_id = args.person
        if not person_id:
            raise ValueError("--person is required")
        if not args.category and not args.type:
            raise ValueError("Provide --category (biographical facet) or --type")
        conf = args.confidence or "fact"
        entry_refs = list(args.entry or [])
        if conf != "user_reported" and not entry_refs:
            raise ValueError("Biographical events require at least one --entry E-XXXX (unless --confidence user_reported)")
        date_obj: dict[str, Any] = {}
        if args.date_from or args.date_to:
            date_obj = {
                "raw": f"{args.date_from or '?'}..{args.date_to or '?'}",
                "calendar": args.calendar,
                "kind": "range",
                **({"from": args.date_from} if args.date_from else {}),
                **({"to": args.date_to} if args.date_to else {}),
            }
        elif args.date:
            date_obj = _build_date_obj(args.date, args.calendar, args.date_kind)
        category = (args.category or "").strip().lower()
        vital_tag_map = {"birth": "BIRT", "death": "DEAT", "burial": "BURI"}
        ged_tag = (
            args.gedcom_tag
            or vital_tag_map.get(category)
            or vital_tag_map.get((args.type or "").strip().lower())
            or FACET_TO_GEDCOM.get(category, "EVEN")
        ).upper()
        event = {
            **({"category": category} if category else {}),
            "type": args.type or category or ged_tag,
            "gedcom_tag": ged_tag,
            **({"value": args.value} if args.value else {}),
            **({"date": date_obj} if date_obj else {}),
            **({"place": args.place} if args.place else {}),
            **({"note": args.note} if args.note else {}),
            "confidence": conf,
            "source_entries": entry_refs,
        }
    saved = store.add_event(person_id, event)
    _maybe_log(
        store,
        "cli_add_event",
        t0=t0,
        meta={"category": saved.get("category") or saved.get("type", ""), "cited": len(saved.get("source_entries") or [])},
    )
    _emit(saved, args.json)
    return 0


def _cmd_add_source(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    existing_sources = store.load_sources()
    if not args.title and not (args.id and args.id in existing_sources):
        raise ValueError("--title is required when registering a new source")
    src: dict[str, Any] = {}
    if args.id:
        src["id"] = args.id
    if args.title:
        src["title"] = args.title
    if args.repository is not None:
        src["repository"] = args.repository
    elif not (args.id and args.id in existing_sources):
        src["repository"] = ""
    if args.call_number is not None:
        src["call_number"] = args.call_number
    elif not (args.id and args.id in existing_sources):
        src["call_number"] = ""
    if args.url is not None:
        src["url"] = args.url
    elif not (args.id and args.id in existing_sources):
        src["url"] = ""
    if args.access_mode is not None:
        src["access_mode"] = args.access_mode
    elif not (args.id and args.id in existing_sources):
        src["access_mode"] = "open"
    if args.notes is not None:
        src["notes"] = args.notes
    elif not (args.id and args.id in existing_sources):
        src["notes"] = ""
    if args.status:
        src["status"] = args.status
    if args.kind:
        src["kind"] = args.kind
    if args.text_layer:
        src["text_layer"] = args.text_layer
    if args.discovered_via:
        src["discovered_via"] = args.discovered_via
    if args.line:
        src["lines"] = list(args.line)
    if args.coverage_place or args.coverage_from or args.coverage_to:
        src["coverage"] = {
            **({"place": args.coverage_place} if args.coverage_place else {}),
            **({"from": args.coverage_from} if args.coverage_from else {}),
            **({"to": args.coverage_to} if args.coverage_to else {}),
        }
    saved = store.add_source(src)
    _maybe_log(
        store,
        "cli_add_source",
        t0=t0,
        meta={"access_mode": saved.get("access_mode"), "status": saved.get("status", "in_use"), "kind": saved.get("kind", "")},
    )
    _emit(saved, args.json)
    return 0


def _validate_age_reported(age: str, raw_spec: str) -> str:
    import re
    cleaned = age.strip()
    if not cleaned:
        return ""
    has_digit = bool(re.search(r"\d", cleaned))
    looks_like_address = bool(
        len(cleaned) > 25
        or "," in cleaned
        or re.search(r"(?i)\b(ул\.?|пер\.?|пр\.?|кв\.?|наб\.?|д\.|st\.?|ave\.?|apt\.?|rd\.?|str\.?)\b", cleaned)
    )
    if not has_digit or looks_like_address:
        raise ValueError(
            f"Suspicious age_reported '{cleaned}' in --mention '{raw_spec}' "
            "(looks non-numeric or shifted from omitted positional person_id). "
            "Use named syntax: --mention 'role=subject;name=...;place=...;link_basis=...'"
        )
    return cleaned


def _parse_mention_spec(spec: str, idx: int) -> dict[str, Any]:
    """Parse named ('role=subject;name=...;place=...') or positional ('role|name[|pid|age|place|link_basis]') mention."""
    raw = spec.strip()
    # Detect named key=value syntax (delimited by ';' or '|')
    delim = ";" if ";" in raw else ("|" if "|" in raw else "")
    if delim and "=" in raw.split(delim, 1)[0]:
        kv: dict[str, str] = {}
        for chunk in raw.split(delim):
            chunk = chunk.strip()
            if not chunk:
                continue
            if "=" not in chunk:
                raise ValueError(
                    f"Invalid named --mention token '{chunk}' in '{spec}'. "
                    "Expected key=value pairs (role, name, person_id, age, place, link_basis)."
                )
            k, v = chunk.split("=", 1)
            kv[k.strip().lower()] = v.strip()
        role = kv.get("role", "")
        name = kv.get("name") or kv.get("name_as_written") or ""
        if not role or not name:
            raise ValueError(f"Named --mention '{spec}' requires at least role=... and name=...")
        allowed_keys = {"role", "name", "name_as_written", "person_id", "pid", "age", "age_reported", "place", "place_as_written", "link_basis"}
        unknown = sorted(set(kv.keys()) - allowed_keys)
        if unknown:
            raise ValueError(f"Unknown key(s) {unknown} in --mention '{spec}'. Allowed: role, name, person_id, age, place, link_basis.")
        m: dict[str, Any] = {"id": f"M{idx}", "role": role, "name_as_written": name}
        pid = kv.get("person_id") or kv.get("pid") or ""
        if pid:
            m["person_id"] = pid
        age = kv.get("age") or kv.get("age_reported") or ""
        if age:
            m["age_reported"] = _validate_age_reported(age, spec)
        place = kv.get("place") or kv.get("place_as_written") or ""
        if place:
            m["place_as_written"] = place
        if kv.get("link_basis"):
            m["link_basis"] = kv["link_basis"]
        return m

    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 2 or not parts[0] or not parts[1]:
        raise ValueError(
            f"Invalid --mention '{spec}'. Use named 'role=...;name=...;place=...' "
            "or positional 'role|name_as_written[|person_id|age|place|link_basis]'."
        )
    m = {
        "id": f"M{idx}",
        "role": parts[0],
        "name_as_written": parts[1],
    }
    if len(parts) > 2 and parts[2]:
        m["person_id"] = parts[2]
    if len(parts) > 3 and parts[3]:
        m["age_reported"] = _validate_age_reported(parts[3], spec)
    if len(parts) > 4 and parts[4]:
        m["place_as_written"] = parts[4]
    if len(parts) > 5 and parts[5]:
        m["link_basis"] = parts[5]
    return m


def _cmd_add_entry(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    if args.from_json:
        payload = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
    else:
        citation = {}
        if args.leaf:
            citation["leaf"] = args.leaf
        if args.image is not None:
            citation["image"] = args.image
        film = args.film_id or args.dgs
        if film:
            citation["film_id"] = film
        if args.entry_no:
            citation["entry_no"] = args.entry_no
        if args.url:
            citation["url"] = args.url
        mentions = [_parse_mention_spec(spec, idx) for idx, spec in enumerate(args.mention or [], start=1)]
        payload = {
            "source_id": args.source_id,
            "kind": args.kind,
            "citation": citation,
            "date": {"raw": args.date, "calendar": args.calendar, "kind": "exact", "value": args.date} if args.date else {},
            "transcript": args.transcript or "",
            "mentions": mentions,
            "extracted_by": args.actor or "",
        }
        if args.id:
            payload["id"] = args.id
    saved = store.add_entry(payload)
    _maybe_log(
        store,
        "cli_add_entry",
        t0=t0,
        actor=saved.get("extracted_by", ""),
        meta={"kind": saved.get("kind"), "mentions": len(saved.get("mentions") or [])},
    )
    _emit(saved, args.json)
    return 0


def _cmd_update_entry(args: argparse.Namespace) -> int:
    """Update an existing canonical entry card (transcript, blind verification notes, mentions, files)."""
    import re

    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    entries = store.load_entries()
    if args.id not in entries:
        raise ValueError(f"Unknown entry: {args.id}")
    entry = dict(entries[args.id])
    if args.transcript is not None:
        entry["transcript"] = args.transcript
    for extra in args.append_transcript or []:
        cleaned = extra.strip()
        if not cleaned:
            continue
        cur = (entry.get("transcript") or "").rstrip()
        entry["transcript"] = f"{cur}\n{cleaned}" if cur else cleaned
    if args.verified_by is not None:
        entry["verified_by"] = args.verified_by
    if args.note is not None:
        entry["notes"] = args.note
    for extra_note in args.append_note or []:
        cleaned = extra_note.strip()
        if not cleaned:
            continue
        cur_note = (entry.get("notes") or "").rstrip()
        entry["notes"] = f"{cur_note}\n{cleaned}" if cur_note else cleaned
    if args.add_mention:
        mentions = list(entry.get("mentions") or [])
        max_idx = 0
        for m in mentions:
            match = re.match(r"^M(\d+)$", str(m.get("id") or ""))
            if match:
                max_idx = max(max_idx, int(match.group(1)))
        next_idx = max(max_idx, len(mentions)) + 1
        for spec in args.add_mention:
            parsed = _parse_mention_spec(spec, next_idx)
            next_idx += 1
            mentions.append(parsed)
        entry["mentions"] = mentions
    if args.add_file:
        files = list(entry.get("files") or [])
        existing_paths = {str(f.get("path") or "") for f in files if isinstance(f, dict)}
        for fspec in args.add_file:
            if "|" in fspec:
                fpath, frole = fspec.split("|", 1)
                fpath, frole = fpath.strip(), frole.strip() or "crop"
            else:
                fpath, frole = fspec.strip(), "crop"
            if fpath and fpath not in existing_paths:
                files.append({"path": fpath, "role": frole})
                existing_paths.add(fpath)
        entry["files"] = files
    entry["updated_at"] = utc_now_iso()
    store.save_entry(entry)
    _maybe_log(
        store,
        "cli_update_entry",
        t0=t0,
        actor=args.actor or args.verified_by or "",
        meta={"id": entry["id"], "verified_by": entry.get("verified_by", ""), "mentions": len(entry.get("mentions") or [])},
    )
    _emit(entry, args.json)
    return 0


def _cmd_add_hypothesis(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    hyp: dict[str, Any] = {
        "line": args.line,
        "claim_kind": args.claim_kind,
        "question": args.question,
        "statement": args.statement,
        "competing_explanations": args.competing or [],
        "evidence_for": args.evidence_for or [],
        "evidence_against": args.evidence_against or [],
        "search_refs": args.search_refs or [],
        "decisive_test": args.decisive_test or "",
        "found_by": args.found_by,
        "verified_by": "",
        "status": "open",
    }
    if args.id:
        hyp["id"] = args.id
    saved = store.add_hypothesis(hyp)
    _maybe_log(
        store,
        "cli_add_hypothesis",
        t0=t0,
        actor=args.found_by,
        line=args.line,
        meta={"claim_kind": args.claim_kind},
    )
    _emit(saved, args.json)
    return 0


def _cmd_update_hypothesis(args: argparse.Namespace) -> int:
    """Allow the author to enrich an open hypothesis with new evidence/search_refs without setting verified_by."""
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    hyps = store.load_hypotheses()
    if args.id not in hyps:
        raise ValueError(f"Unknown hypothesis: {args.id}")
    hyp = hyps[args.id]
    if args.statement is not None:
        hyp["statement"] = args.statement
    if args.question is not None:
        hyp["question"] = args.question
    if args.decisive_test is not None:
        hyp["decisive_test"] = args.decisive_test
    for val in args.add_competing or []:
        if val not in hyp.setdefault("competing_explanations", []):
            hyp["competing_explanations"].append(val)
    for val in args.add_evidence_for or []:
        if val not in hyp.setdefault("evidence_for", []):
            hyp["evidence_for"].append(val)
    for val in args.add_evidence_against or []:
        if val not in hyp.setdefault("evidence_against", []):
            hyp["evidence_against"].append(val)
    for val in args.add_search_ref or []:
        if val not in hyp.setdefault("search_refs", []):
            hyp["search_refs"].append(val)
    for field, removals in (
        ("competing_explanations", args.remove_competing),
        ("evidence_for", args.remove_evidence_for),
        ("evidence_against", args.remove_evidence_against),
        ("search_refs", args.remove_search_ref),
    ):
        if removals:
            cur = hyp.setdefault(field, [])
            hyp[field] = [item for item in cur if item not in removals]
    if args.rationale is not None:
        hyp["decision_rationale"] = args.rationale
    hyp["updated_at"] = utc_now_iso()
    store.save_hypothesis(hyp)
    _maybe_log(
        store,
        "cli_update_hypothesis",
        t0=t0,
        actor=args.actor or "",
        line=hyp.get("line", ""),
        meta={"id": hyp["id"]},
    )
    _emit(hyp, args.json)
    return 0


def _cmd_verify_hypothesis(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    hyps = store.load_hypotheses()
    if args.id not in hyps:
        raise ValueError(f"Unknown hypothesis: {args.id}")
    hyp = hyps[args.id]
    hyp["verified_by"] = args.verified_by
    hyp["verifier_notes"] = args.notes or ""
    if args.add_evidence_against:
        hyp.setdefault("evidence_against", []).extend(args.add_evidence_against)
    if args.add_evidence_for:
        hyp.setdefault("evidence_for", []).extend(args.add_evidence_for)
    if args.decision in ("open", "accepted", "rejected", "superseded", "unresolved"):
        hyp["status"] = args.decision
    if args.rationale:
        hyp["decision_rationale"] = args.rationale
    if args.superseded_by:
        hyp["superseded_by"] = args.superseded_by
    hyp["updated_at"] = utc_now_iso()
    store.save_hypothesis(hyp)
    _maybe_log(
        store,
        "cli_verify_hypothesis",
        t0=t0,
        actor=args.verified_by,
        line=hyp.get("line", ""),
        meta={"claim_kind": hyp.get("claim_kind"), "decision": hyp.get("status")},
    )
    _emit(hyp, args.json)
    return 0


def _cmd_log_search(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    gaps = []
    for g in args.gap or []:
        if ":" in g:
            rng, reason = g.split(":", 1)
        else:
            rng, reason = g, "unspecified"
        gaps.append({"range": rng.strip(), "reason": reason.strip()})
    found_sources = list(args.found_source or [])
    if args.outcome == "sources_found":
        if not found_sources:
            raise ValueError("outcome='sources_found' requires at least one --found-source S-ID")
        known_sources = store.load_sources()
        for fsid in found_sources:
            if fsid not in known_sources:
                raise ValueError(f"Unknown --found-source '{fsid}'; register it via `genkit add-source` first")
    search_payload: dict[str, Any] = {
        "actor": args.actor,
        "line": args.line,
        "question": args.question,
        "purpose": args.purpose or ("discovery" if args.outcome == "sources_found" else "targeted"),
        "source_id": args.source_id or "",
        "source_label": args.source_label or "",
        "query_variants": args.query or [],
        "intended_range": args.intended_range or "",
        "covered_range": args.covered_range or "",
        "gaps": gaps,
        "mode": args.mode,
        "outcome": args.outcome,
        "matched_entries": args.matched or [],
        "next_step": args.next_step or "",
    }
    if args.person:
        search_payload["person_id"] = args.person
    if args.facet:
        search_payload["facet"] = args.facet
    if args.target_url:
        search_payload["target_url"] = args.target_url
    if found_sources:
        search_payload["found_source_ids"] = found_sources
    updated_line: dict[str, Any] | None = None
    if args.minutes is not None and args.minutes > 0:
        search_payload["minutes"] = args.minutes
        updated_line = upsert_line(store, args.line, add_minutes=args.minutes, touch=True)
    row = store.append_search(search_payload)
    emit_payload = dict(row)
    if updated_line is not None:
        timebox = int(store.load_board().get("timebox_minutes", 60))
        block_min = int(updated_line.get("current_block_minutes", 0) or 0)
        emit_payload["line_block_minutes"] = block_min
        emit_payload["over_timebox"] = block_min >= timebox
        if block_min >= timebox:
            rec = recommend_next(store)
            if rec.get("cycle_complete"):
                cycle_info = reset_rotation_cycle(store)
                rec_after = recommend_next(store)
                top = rec_after.get("recommended")
                emit_payload["cycle_advanced"] = {
                    **cycle_info,
                    "recommended": top["line_id"] if top else "",
                    "next_step": (top or {}).get("next_step", ""),
                }
                if top and top.get("line_id") != args.line:
                    hard_cap = max(timebox, int(round(timebox * 1.5)))
                    emit_payload["rotation_required"] = {
                        "switch_to": top["line_id"],
                        "next_step": top.get("next_step", ""),
                        "hard_cap_minutes": hard_cap,
                        "hard_cap_exceeded": False,
                        "cycle_advanced": True,
                    }
            else:
                top = rec.get("recommended")
                if top and top.get("line_id") != args.line:
                    hard_cap = max(timebox, int(round(timebox * 1.5)))
                    emit_payload["rotation_required"] = {
                        "switch_to": top["line_id"],
                        "next_step": top.get("next_step", ""),
                        "hard_cap_minutes": hard_cap,
                        "hard_cap_exceeded": block_min >= hard_cap,
                    }
    _maybe_log(
        store,
        "cli_log_search",
        t0=t0,
        actor=args.actor,
        line=args.line,
        meta={
            "mode": args.mode,
            "outcome": args.outcome,
            "purpose": search_payload["purpose"],
            "gaps": len(gaps),
            **({"minutes": args.minutes} if args.minutes is not None and args.minutes > 0 else {}),
        },
    )
    _emit(emit_payload, args.json)
    return 0


def _cmd_coverage(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    rep = build_coverage_report(
        store,
        person_id=args.person,
        line_id=args.line,
        include_fan=args.fan,
        gap_years=args.gap_years,
    )
    _maybe_log(
        store,
        "cli_coverage",
        t0=t0,
        line=args.line or "",
        meta={
            "people": rep["people_covered"],
            "unexploited_candidates": len(rep["unexploited_candidate_sources"]),
            "fan_clusters": len(rep["fan_recurring_associates"]),
        },
    )
    _emit(rep, args.json)
    return 0


def _cmd_log_friction(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    store.load_config()
    row = record_event(
        store.root,
        "friction_note",
        actor=args.actor or "",
        line=args.line or "",
        ok=args.severity == "positive",
        meta={"category": args.category, "severity": args.severity, "summary": args.summary},
    )
    _emit(row, args.json)
    return 0


def _cmd_report_telemetry(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    summary = summarize_telemetry(store, since=args.since)
    _emit(summary, args.json)
    return 0


def _cmd_intake(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    manifest = intake_frames(
        store,
        Path(args.input_dir),
        source_id=args.source_id,
        line=args.line,
        question=args.question,
        actor=args.actor,
        expected_start=args.expected_start,
        expected_end=args.expected_end,
        make_strips=args.make_strips,
        strip_out_dir=Path(args.strip_out) if args.strip_out else None,
        crop_expr=args.crop_expr,
        per_strip=args.per_strip,
    )
    _maybe_log(
        store,
        "cli_intake",
        t0=t0,
        actor=args.actor,
        line=args.line,
        meta={
            "files": manifest.get("file_count", 0),
            "gaps": len(manifest.get("gaps", [])),
            "duplicates": len(manifest.get("duplicates", [])),
            "strips": len(manifest.get("strips", [])),
        },
    )
    _emit(manifest, args.json)
    return 0


def _cmd_crop(args: argparse.Namespace) -> int:
    in_path = Path(args.input)
    out_path = Path(args.output)
    if not out_path.suffix:
        out_path = out_path.with_suffix(in_path.suffix or ".jpg")
    if not out_path.stem.lower().endswith("_crop"):
        out_path = out_path.with_name(f"{out_path.stem}_crop{out_path.suffix}")
    out = crop_entry(
        in_path,
        out_path,
        x=args.x,
        y=args.y,
        w=args.w,
        h=args.h,
        width_px=args.width,
        contrast=args.contrast,
        brightness=args.brightness,
    )
    _emit({"output": str(out)}, args.json)
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    issues = validate_project(store, strict_files=args.strict_files)
    ged_errors = validate_gedcom_text(export_gedcom(store, public=args.public))
    for ge in ged_errors:
        issues.append(ValidationIssue("error", "GEDCOM_ERROR", "tree.ged", ge))

    payload_issues = [i.to_dict() for i in issues]
    errors = [i for i in payload_issues if i["severity"] == "error"]
    warnings = [i for i in payload_issues if i["severity"] == "warning"]
    result = {"ok": len(errors) == 0, "errors": len(errors), "warnings": len(warnings), "issues": payload_issues}
    _maybe_log(
        store,
        "cli_validate",
        t0=t0,
        ok=len(errors) == 0,
        meta={"errors": len(errors), "warnings": len(warnings), "error_codes": [e["code"] for e in errors]},
    )
    _emit(result, args.json)
    return 0 if not errors else 1


def _cmd_build(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    out_dir = Path(args.out_dir).resolve() if args.out_dir else store.root

    if args.strict:
        proj_errors = [i.to_dict() for i in validate_project(store) if i.severity == "error"]
        if proj_errors:
            if not args.check:
                _maybe_log(store, "cli_build", t0=t0, ok=False, meta={"public": args.public, "reason": "strict_validate_failed"})
            _emit({"ok": False, "validation_errors": proj_errors}, args.json)
            return 1

    ged_text = export_gedcom(store, public=args.public)
    ged_errors = validate_gedcom_text(ged_text)
    if ged_errors:
        if not args.check:
            _maybe_log(store, "cli_build", t0=t0, ok=False, meta={"public": args.public, "reason": "gedcom_error"})
        _emit({"ok": False, "gedcom_errors": ged_errors}, args.json)
        return 1

    artifacts: dict[Path, str] = {
        out_dir / "tree.ged": ged_text,
        out_dir / "tree.html": export_html(store, public=args.public),
        out_dir / "people.md": export_people_md(store, public=args.public),
        out_dir / "sources" / "README.md": export_scans_readme_md(store, public=args.public),
    }
    if not args.public:
        artifacts[out_dir / "sources.md"] = export_sources_md(store)
        artifacts[out_dir / "BOARD.md"] = export_board_md(store)

    if args.check:
        stale = []
        for path, content in artifacts.items():
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(str(path))
        _emit({"ok": len(stale) == 0, "stale": stale}, args.json)
        return 0 if not stale else 1

    for path, content in artifacts.items():
        write_text_atomic(path, content)

    _maybe_log(store, "cli_build", t0=t0, ok=True, meta={"public": args.public, "files": len(artifacts)})
    _emit({"ok": True, "public": args.public, "written": [str(p) for p in artifacts.keys()]}, args.json)
    return 0


def _cmd_install_adapter(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    store.load_config()
    if args.client != "claude-code":
        raise ValueError(f"Unsupported client '{args.client}'. Supported: claude-code")
    res = install_claude_adapter(
        store,
        claude_dir=Path(args.claude_dir) if args.claude_dir else None,
        kit_root=Path(args.kit_root) if args.kit_root else None,
    )
    _maybe_log(store, "cli_install_adapter", t0=t0, meta={"client": args.client, "added_hooks": res["added_hooks"]})
    _emit(res, args.json)
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    res = run_doctor(store, claude_dir=Path(args.claude_dir) if args.claude_dir else None)
    _emit(res, args.json)
    return 0 if res.get("ok") else 1


def _cmd_import_gedcom(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    stats = import_gedcom(store, Path(args.gedcom), overwrite=args.overwrite)
    _maybe_log(store, "cli_import_gedcom", t0=t0, meta=stats)
    _emit({"status": "imported", **stats}, args.json)
    return 0


def _cmd_import_scans(args: argparse.Namespace) -> int:
    t0 = time.monotonic()
    store = ProjectStore(Path(args.project))
    stats = import_scans(store, Path(args.scans_dir))
    _maybe_log(store, "cli_import_scans", t0=t0, meta=stats)
    _emit({"status": "imported", **stats}, args.json)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="genkit", description="Evidence-first genealogy CLI for AI agents.")
    p.add_argument("--json", action="store_true", default=False, help="Emit JSON output")
    sub = p.add_subparsers(dest="command", required=True)

    def _add_proj(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--project", default=".", help="Path to genealogy workspace (default: current directory)")
        sp.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Emit JSON output")

    s = sub.add_parser("init", help="Initialize a new genealogy workspace")
    _add_proj(s)
    s.add_argument("--title", default="Family Research Project")
    s.add_argument("--submitter", default="Genealogy Researcher")
    s.add_argument("--language", default="English")
    s.add_argument("--packs", default="", help="Comma-separated regional packs (e.g. ru-empire,ru-soviet)")
    s.set_defaults(func=_cmd_init)

    s = sub.add_parser("configure", help="Configure regions, packs, and model/team topology in project.json")
    _add_proj(s)
    s.add_argument("--title")
    s.add_argument("--submitter")
    s.add_argument("--language")
    s.add_argument("--regions", help="Comma-separated countries/regions (e.g. 'Russia,Estonia' or 'India,UK')")
    s.add_argument("--packs", help="Comma-separated regional packs under skills/genealogy-research/packs/")
    s.add_argument("--primary-client", help="Primary AI client (claude-code, codex, antigravity, kimi, opencode, generic)")
    s.add_argument("--primary-model", help="Primary orchestrator model name")
    s.add_argument("--subagents", choices=["true", "false"], help="Whether primary client can spawn subagents")
    s.add_argument("--reader-model", help="Cheap vision/text model for blind reading (e.g. haiku, flash, mini, local-htr)")
    s.add_argument("--scout-model", help="Model for open-web archive scouting")
    s.add_argument("--partner-engine", help="Partner model/CLI (none, codex, claude, kimi, qwen, custom)")
    s.add_argument("--partner-mode", choices=["single_agent_clean_context", "persistent_thread", "fresh_per_task"])
    s.add_argument("--partner-command", help="Custom partner command when partner-engine=custom")
    s.add_argument("--browser", help="Browser channel (isolated_profile, builtin_browser, edge, chrome, manual)")
    s.add_argument("--complete-onboarding", action="store_true", help="Mark first-run onboarding as completed")
    s.set_defaults(func=_cmd_configure)

    s = sub.add_parser("status", help="Show workspace counts, team profile, and recommended next line")
    _add_proj(s)
    s.set_defaults(func=_cmd_status)

    s = sub.add_parser("next", help="Recommend next research line (anti-tunneling selector)")
    _add_proj(s)
    s.add_argument("--reset-cycle", action="store_true", help="Advance rotation_cycle and zero current_block_minutes on active lines (preserving total_minutes)")
    s.set_defaults(func=_cmd_next)

    s = sub.add_parser("board-update", help="Create or update a research line on the portfolio board")
    _add_proj(s)
    s.add_argument("--line", required=True)
    s.add_argument("--name")
    s.add_argument("--status", choices=["active", "blocked", "paused", "done"])
    s.add_argument("--priority", choices=["high", "normal", "low"])
    s.add_argument("--owner")
    s.add_argument("--question")
    s.add_argument("--blocker")
    s.add_argument("--return-trigger")
    s.add_argument("--add-minutes", type=int)
    s.add_argument("--reset-block", action="store_true")
    s.add_argument("--clear-queue", action="store_true", help="Clear ready_queue before applying --push-step")
    s.add_argument("--push-step", action="append", help="Append step to ready_queue (repeatable)")
    s.add_argument("--remove-step", action="append", help="Remove step by 0-based index or case-insensitive substring (repeatable)")
    s.add_argument("--pop-step", action="store_true")
    s.add_argument("--touch", action="store_true")
    s.set_defaults(func=_cmd_board_update)

    s = sub.add_parser("add-person", help="Add or merge-update a person in canonical data/people.json")
    _add_proj(s)
    s.add_argument("--id")
    s.add_argument("--given")
    s.add_argument("--patronymic")
    s.add_argument("--surname")
    s.add_argument("--maiden")
    s.add_argument("--sex", choices=["M", "F", "X", "U"], default="U")
    s.add_argument("--living", choices=["true", "false", "unknown"], default="unknown")
    s.add_argument("--confidence", choices=["fact", "user_reported", "probable", "hypothesis", "lead"], default="user_reported")
    s.add_argument("--birth-date")
    s.add_argument("--birth-place")
    s.add_argument("--death-date")
    s.add_argument("--death-place")
    s.add_argument("--burial-date")
    s.add_argument("--burial-place")
    s.add_argument("--calendar", default="gregorian")
    s.add_argument("--note")
    s.add_argument("--entry", action="append", help="Supporting E-XXXX entry ID (repeatable; attaches to person and any birth/death/burial passed)")
    s.set_defaults(func=_cmd_add_person)

    s = sub.add_parser("add-event", help="Add a sourced biographical event (residence, occupation, education, press, service, etc.) to a person")
    _add_proj(s)
    s.add_argument("--from-json", help="Load event JSON from file")
    s.add_argument("--person", help="Target person ID (e.g. P0001)")
    s.add_argument("--category", choices=list(BIO_FACETS) + ["birth", "death", "other"], help="Biographical facet category (or birth/death/burial, auto-routed to top-level person fields)")
    s.add_argument("--type", help="Human-readable event label (defaults to category)")
    s.add_argument("--gedcom-tag", help="Optional explicit GEDCOM 5.5.1 tag (RESI, OCCU, EDUC, RELI, PROP, IMMI, EMIG, EVEN, ...)")
    s.add_argument("--value", help="Attribute value (e.g. occupation title, school name, award name, street address)")
    s.add_argument("--date", help="Event date (YYYY or YYYY-MM-DD)")
    s.add_argument("--date-kind", choices=["exact", "estimated", "before", "after"], default="exact")
    s.add_argument("--date-from", help="Range start date")
    s.add_argument("--date-to", help="Range end date")
    s.add_argument("--calendar", default="gregorian")
    s.add_argument("--place")
    s.add_argument("--note", help="Private local note (omitted on --public exports)")
    s.add_argument("--confidence", choices=["fact", "user_reported", "probable", "hypothesis", "lead"], default="fact")
    s.add_argument("--entry", action="append", help="Supporting E-XXXX entry ID (repeatable; required unless confidence=user_reported)")
    s.set_defaults(func=_cmd_add_event)

    s = sub.add_parser("add-source", help="Register or merge-update a source (including discovered candidate repositories) in data/sources.json")
    _add_proj(s)
    s.add_argument("--id")
    s.add_argument("--title", help="Source/collection title (required for new sources)")
    s.add_argument("--repository")
    s.add_argument("--call-number")
    s.add_argument("--url")
    s.add_argument("--access-mode")
    s.add_argument("--notes")
    s.add_argument("--status", choices=["candidate", "in_use", "exhausted", "unavailable"], help="Discovery/exploitation lifecycle state")
    s.add_argument("--kind", help="Record family (e.g. vital, census, directory, newspaper, institutional, museum, cemetery, photo, court)")
    s.add_argument("--coverage-place", help="Geographic scope of the source")
    s.add_argument("--coverage-from", help="Start year/date of coverage")
    s.add_argument("--coverage-to", help="End year/date of coverage")
    s.add_argument("--text-layer", choices=["fulltext", "htr", "indexed_catalog", "image_only", "offline"], help="Searchability layer")
    s.add_argument("--discovered-via", help="How this source was discovered (catalog, bibliography, local_history, pack, user)")
    s.add_argument("--line", action="append", help="Relevant research line ID (repeatable)")
    s.set_defaults(func=_cmd_add_source)

    s = sub.add_parser("add-entry", help="Add a source record entry card under data/entries/")
    _add_proj(s)
    s.add_argument("--from-json", help="Load full entry JSON from file")
    s.add_argument("--id")
    s.add_argument("--source-id")
    s.add_argument("--kind", default="other")
    s.add_argument("--leaf")
    s.add_argument("--image", type=int)
    s.add_argument("--film-id", help="Microfilm / reel / digital folder identifier")
    s.add_argument("--dgs", help="Alias for --film-id")
    s.add_argument("--entry-no")
    s.add_argument("--url")
    s.add_argument("--date")
    s.add_argument("--calendar", default="gregorian")
    s.add_argument("--transcript")
    s.add_argument(
        "--mention",
        action="append",
        help="Verbatim mention: named 'role=subject;name=...;person_id=...;age=...;place=...;link_basis=...' (preferred) or positional 'role|name[|pid|age|place|link_basis]'",
    )
    s.add_argument("--actor")
    s.set_defaults(func=_cmd_add_entry)

    s = sub.add_parser("update-entry", help="Update an existing entry card under data/entries/ (transcript, blind verification, mentions, files)")
    _add_proj(s)
    s.add_argument("--id", required=True, help="Entry ID to update (e.g. E-0001)")
    s.add_argument("--transcript", help="Replace full transcript text")
    s.add_argument("--append-transcript", action="append", help="Append line/paragraph to transcript (e.g. blind partner reading; repeatable)")
    s.add_argument("--verified-by", help="Independent reader/partner identifier who verified this transcription")
    s.add_argument("--note", help="Replace entry notes")
    s.add_argument("--append-note", action="append", help="Append line to entry notes (repeatable)")
    s.add_argument(
        "--add-mention",
        action="append",
        help="Append verbatim mention (named 'role=...;name=...;place=...' or positional 'role|name[...]'; repeatable)",
    )
    s.add_argument("--add-file", action="append", help="Attach local scan/crop file as 'path' or 'path|role' (repeatable)")
    s.add_argument("--actor", default="")
    s.set_defaults(func=_cmd_update_entry)

    s = sub.add_parser("add-hypothesis", help="Create a competing hypothesis card under data/hypotheses/")
    _add_proj(s)
    s.add_argument("--id")
    s.add_argument("--line", required=True)
    s.add_argument("--claim-kind", choices=["parentage", "identity", "death", "negative_search", "marriage", "origin", "other"], default="identity")
    s.add_argument("--question", required=True)
    s.add_argument("--statement", required=True)
    s.add_argument("--competing", action="append")
    s.add_argument("--evidence-for", action="append")
    s.add_argument("--evidence-against", action="append")
    s.add_argument("--search-refs", action="append")
    s.add_argument("--decisive-test")
    s.add_argument("--found-by", required=True)
    s.set_defaults(func=_cmd_add_hypothesis)

    s = sub.add_parser("update-hypothesis", help="Append evidence/search_refs/competing notes to an open hypothesis without setting verified_by")
    _add_proj(s)
    s.add_argument("--id", required=True)
    s.add_argument("--actor", default="")
    s.add_argument("--statement")
    s.add_argument("--question")
    s.add_argument("--decisive-test")
    s.add_argument("--rationale")
    s.add_argument("--add-competing", action="append")
    s.add_argument("--add-evidence-for", action="append")
    s.add_argument("--add-evidence-against", action="append")
    s.add_argument("--add-search-ref", action="append")
    s.add_argument("--remove-competing", action="append")
    s.add_argument("--remove-evidence-for", action="append")
    s.add_argument("--remove-evidence-against", action="append")
    s.add_argument("--remove-search-ref", action="append")
    s.set_defaults(func=_cmd_update_hypothesis)

    s = sub.add_parser("verify-hypothesis", help="Record independent review or status transition on a hypothesis")
    _add_proj(s)
    s.add_argument("--id", required=True)
    s.add_argument("--verified-by", required=True)
    s.add_argument("--decision", choices=["open", "accepted", "rejected", "superseded", "unresolved"])
    s.add_argument("--notes")
    s.add_argument("--rationale")
    s.add_argument("--superseded-by")
    s.add_argument("--add-evidence-for", action="append")
    s.add_argument("--add-evidence-against", action="append")
    s.set_defaults(func=_cmd_verify_hypothesis)

    s = sub.add_parser("log-search", help="Append a GPS coverage or source-discovery row to data/searches.jsonl")
    _add_proj(s)
    s.add_argument("--actor", required=True)
    s.add_argument("--line", required=True)
    s.add_argument("--question", required=True)
    s.add_argument("--purpose", choices=["targeted", "discovery", "enrichment"], help="Search purpose (default: targeted, or discovery on sources_found)")
    s.add_argument("--person", help="Optional person ID (e.g. P0001) for biographical enrichment tracking")
    s.add_argument("--facet", choices=list(BIO_FACETS) + ["other"], help="Optional biographical facet searched")
    s.add_argument("--source-id")
    s.add_argument("--source-label")
    s.add_argument("--target-url", help="Catalog/portal URL probed during discovery or search")
    s.add_argument("--query", action="append")
    s.add_argument("--intended-range")
    s.add_argument("--covered-range")
    s.add_argument("--gap", action="append", help="Gap in format 'range:reason', e.g. '203:missing_frame'")
    s.add_argument("--mode", choices=["manual_eyes", "vision_reader", "htr", "fulltext_index", "catalog_only", "api_curl", "intake_staged"], required=True)
    s.add_argument("--outcome", choices=["matches", "empty", "homonyms_only", "access_blocked", "partial", "staged", "sources_found"], required=True)
    s.add_argument("--matched", action="append")
    s.add_argument("--found-source", action="append", help="Discovered source ID(s) S0001.. when outcome=sources_found (repeatable)")
    s.add_argument("--next-step")
    s.add_argument("--minutes", type=int, help="Optional duration in minutes; also increments board line timers and flags over_timebox")
    s.set_defaults(func=_cmd_log_search)

    s = sub.add_parser("coverage", help="Local audit of biographical facets, timeline gaps, unexploited candidate sources, and recurring FAN associates")
    _add_proj(s)
    s.add_argument("--person", help="Focus on a single person ID (e.g. P0001)")
    s.add_argument("--line", help="Focus on a single research line ID")
    s.add_argument("--fan", action="store_true", help="Include recurring unlinked FAN co-mentions across entries")
    s.add_argument("--gap-years", type=int, default=10, help="Highlight timeline gaps >= N years (default: 10)")
    s.set_defaults(func=_cmd_coverage)

    s = sub.add_parser("log-friction", help="Record a 1-line privacy-safe process observation for later kit upgrades")
    _add_proj(s)
    s.add_argument("--category", choices=["browser", "archive", "teamwork", "tool", "hook", "method", "context", "other"], required=True)
    s.add_argument("--severity", choices=["positive", "low", "med", "high"], default="med")
    s.add_argument("--actor", default="")
    s.add_argument("--line", default="")
    s.add_argument("--summary", required=True, help="Zero-PII operational observation (what jammed or worked well)")
    s.set_defaults(func=_cmd_log_friction)

    s = sub.add_parser("report-telemetry", help="Aggregate zero-PII operational telemetry & retro metrics for this workspace")
    _add_proj(s)
    s.add_argument("--since", help="Filter telemetry events and searches to timestamps >= ISO UTC value (e.g. 2026-11-29T16:00:00Z)")
    s.set_defaults(func=_cmd_report_telemetry)

    s = sub.add_parser("intake", help="Validate local authorized frames, detect gaps/duplicates, build strips, log search")
    _add_proj(s)
    s.add_argument("--input-dir", required=True)
    s.add_argument("--source-id", required=True)
    s.add_argument("--line", required=True)
    s.add_argument("--question", required=True)
    s.add_argument("--actor", default="fetcher")
    s.add_argument("--expected-start", type=int)
    s.add_argument("--expected-end", type=int)
    s.add_argument("--make-strips", action="store_true")
    s.add_argument("--strip-out")
    s.add_argument("--crop-expr", default="iw*0.50:ih*0.86:iw*0.04:ih*0.10")
    s.add_argument("--per-strip", type=int, default=2)
    s.set_defaults(func=_cmd_intake)

    s = sub.add_parser("crop", help="Create a high-contrast zoom crop (*_crop suffix auto-added) using normalized 0..1 frame fractions")
    s.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    s.add_argument("--input", required=True)
    s.add_argument("--output", required=True, help="Output image path ('_crop' suffix is appended automatically if absent)")
    s.add_argument("--x", type=float, required=True, help="Left offset as a fraction of image width in [0.0..1.0), NOT pixels")
    s.add_argument("--y", type=float, required=True, help="Top offset as a fraction of image height in [0.0..1.0), NOT pixels")
    s.add_argument("--w", type=float, required=True, help="Crop width as a fraction of image width in (0.0..1.0], NOT pixels")
    s.add_argument("--h", type=float, required=True, help="Crop height as a fraction of image height in (0.0..1.0], NOT pixels")
    s.add_argument("--width", type=int, default=2200, help="Output scaled width in pixels (default: 2200)")
    s.add_argument("--contrast", type=float, default=1.4)
    s.add_argument("--brightness", type=float, default=-0.05)
    s.set_defaults(func=_cmd_crop)

    s = sub.add_parser("validate", help="Validate referential integrity, verification gates, privacy, and GEDCOM")
    _add_proj(s)
    s.add_argument("--strict-files", action="store_true")
    s.add_argument("--public", action="store_true")
    s.set_defaults(func=_cmd_validate)

    s = sub.add_parser("build", help="Generate derived tree outputs (public mode omits internal board/search logs)")
    _add_proj(s)
    s.add_argument("--out-dir", help="Write generated files to an alternate output directory")
    s.add_argument("--public", action="store_true", help="Redact living/unknown individuals and omit internal logs")
    s.add_argument("--strict", action="store_true", help="Abort build if `validate` reports any errors")
    s.add_argument("--check", action="store_true", help="Verify derived files are up-to-date without writing")
    s.set_defaults(func=_cmd_build)

    s = sub.add_parser("install-adapter", help="Install client-specific hooks & agents (e.g. Claude Desktop/Code without --plugin-dir)")
    _add_proj(s)
    s.add_argument("--client", choices=["claude-code"], default="claude-code")
    s.add_argument("--claude-dir", help="Target .claude directory (defaults to <project>/.claude)")
    s.add_argument("--kit-root", help="Explicit path to genealogy-agent-kit repository root")
    s.set_defaults(func=_cmd_install_adapter)

    s = sub.add_parser("doctor", help="Check workspace onboarding, hooks, agents, validation, ffmpeg, and partner CLI")
    _add_proj(s)
    s.add_argument("--claude-dir", help="Explicit .claude directory to inspect")
    s.set_defaults(func=_cmd_doctor)

    s = sub.add_parser("import-gedcom", help="Import a legacy GEDCOM 5.5.1 file into canonical data/")
    _add_proj(s)
    s.add_argument("gedcom", help="Path to existing .ged file")
    s.add_argument("--overwrite", action="store_true", help="Allow replacing existing IDs in workspace")
    s.set_defaults(func=_cmd_import_gedcom)

    s = sub.add_parser("import-scans", help="Parse structured scan filenames into draft sources and entry cards")
    _add_proj(s)
    s.add_argument("scans_dir", help="Directory containing structured scan files")
    s.set_defaults(func=_cmd_import_scans)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except Exception as exc:
        print(f"genkit error: {exc}", file=sys.stderr)
        return 2
