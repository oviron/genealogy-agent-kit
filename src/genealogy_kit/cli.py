"""Deterministic, tool-agnostic CLI (`genkit`) for Genealogy Agent Kit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .board import recommend_next, upsert_line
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
from .store import ProjectStore, utc_now_iso, write_text_atomic
from .validate import ValidationIssue, validate_project


def _emit(payload: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif isinstance(payload, str):
        print(payload)
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))


def _cmd_init(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    packs = [p.strip() for p in args.packs.split(",") if p.strip()] if args.packs else []
    store.init(title=args.title, submitter=args.submitter, language=args.language, packs=packs)
    _emit({"status": "initialized", "project": str(store.root), "packs": packs}, args.json)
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
    store = ProjectStore(Path(args.project))
    rec = recommend_next(store)
    _emit(rec, args.json)
    return 0


def _cmd_board_update(args: argparse.Namespace) -> int:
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
        push_step=args.push_step,
        pop_step=args.pop_step,
        touch=args.touch,
    )
    _emit(line, args.json)
    return 0


def _cmd_add_person(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    living_val: Any = "unknown"
    if args.living == "true":
        living_val = True
    elif args.living == "false":
        living_val = False
    person: dict[str, Any] = {
        "names": {k: v for k, v in (("given", args.given), ("patronymic", args.patronymic), ("surname", args.surname), ("maiden", args.maiden)) if v},
        "sex": args.sex,
        "living": living_val,
        "confidence": args.confidence,
        "bio_notes": [args.note] if args.note else [],
    }
    if args.id:
        person["id"] = args.id
    if args.birth_date or args.birth_place:
        person["birth"] = {
            **({"date": {"raw": args.birth_date, "calendar": args.calendar, "kind": "exact", "value": args.birth_date}} if args.birth_date else {}),
            **({"place": args.birth_place} if args.birth_place else {}),
        }
    if args.death_date or args.death_place:
        person["death"] = {
            **({"date": {"raw": args.death_date, "calendar": args.calendar, "kind": "exact", "value": args.death_date}} if args.death_date else {}),
            **({"place": args.death_place} if args.death_place else {}),
        }
        if args.living == "unknown":
            person["living"] = False
    saved = store.add_person(person)
    _emit(saved, args.json)
    return 0


def _cmd_add_source(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    src: dict[str, Any] = {
        "title": args.title,
        "repository": args.repository or "",
        "call_number": args.call_number or "",
        "url": args.url or "",
        "access_mode": args.access_mode or "open",
        "notes": args.notes or "",
    }
    if args.id:
        src["id"] = args.id
    saved = store.add_source(src)
    _emit(saved, args.json)
    return 0


def _cmd_add_entry(args: argparse.Namespace) -> int:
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
        payload = {
            "source_id": args.source_id,
            "kind": args.kind,
            "citation": citation,
            "date": {"raw": args.date, "calendar": args.calendar, "kind": "exact", "value": args.date} if args.date else {},
            "transcript": args.transcript or "",
            "extracted_by": args.actor or "",
        }
        if args.id:
            payload["id"] = args.id
    saved = store.add_entry(payload)
    _emit(saved, args.json)
    return 0


def _cmd_add_hypothesis(args: argparse.Namespace) -> int:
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
    _emit(saved, args.json)
    return 0


def _cmd_verify_hypothesis(args: argparse.Namespace) -> int:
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
    _emit(hyp, args.json)
    return 0


def _cmd_log_search(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    gaps = []
    for g in args.gap or []:
        if ":" in g:
            rng, reason = g.split(":", 1)
        else:
            rng, reason = g, "unspecified"
        gaps.append({"range": rng.strip(), "reason": reason.strip()})
    row = store.append_search(
        {
            "actor": args.actor,
            "line": args.line,
            "question": args.question,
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
    )
    _emit(row, args.json)
    return 0


def _cmd_intake(args: argparse.Namespace) -> int:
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
    _emit(manifest, args.json)
    return 0


def _cmd_crop(args: argparse.Namespace) -> int:
    out_path = Path(args.output)
    if not out_path.stem.lower().endswith("_crop"):
        # Ensure context-firewall hooks recognize generated single-entry crops cleanly
        out_path = out_path.with_name(f"{out_path.stem}_crop{out_path.suffix}")
    out = crop_entry(
        Path(args.input),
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
    store = ProjectStore(Path(args.project))
    issues = validate_project(store, strict_files=args.strict_files)
    ged_errors = validate_gedcom_text(export_gedcom(store, public=args.public))
    for ge in ged_errors:
        issues.append(ValidationIssue("error", "GEDCOM_ERROR", "tree.ged", ge))

    payload_issues = [i.to_dict() for i in issues]
    errors = [i for i in payload_issues if i["severity"] == "error"]
    warnings = [i for i in payload_issues if i["severity"] == "warning"]
    result = {"ok": len(errors) == 0, "errors": len(errors), "warnings": len(warnings), "issues": payload_issues}
    _emit(result, args.json)
    return 0 if not errors else 1


def _cmd_build(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    out_dir = Path(args.out_dir).resolve() if args.out_dir else store.root

    if args.strict:
        proj_errors = [i.to_dict() for i in validate_project(store) if i.severity == "error"]
        if proj_errors:
            _emit({"ok": False, "validation_errors": proj_errors}, args.json)
            return 1

    ged_text = export_gedcom(store, public=args.public)
    ged_errors = validate_gedcom_text(ged_text)
    if ged_errors:
        _emit({"ok": False, "gedcom_errors": ged_errors}, args.json)
        return 1

    # Public builds intentionally omit internal research workspace logs (BOARD.md, sources.md)
    # so open hypotheses, raw search queries, and living-relative leads never leak externally.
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

    _emit({"ok": True, "public": args.public, "written": [str(p) for p in artifacts.keys()]}, args.json)
    return 0


def _cmd_import_gedcom(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    stats = import_gedcom(store, Path(args.gedcom), overwrite=args.overwrite)
    _emit({"status": "imported", **stats}, args.json)
    return 0


def _cmd_import_scans(args: argparse.Namespace) -> int:
    store = ProjectStore(Path(args.project))
    stats = import_scans(store, Path(args.scans_dir))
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

    s = sub.add_parser("status", help="Show workspace counts and recommended next line")
    _add_proj(s)
    s.set_defaults(func=_cmd_status)

    s = sub.add_parser("next", help="Recommend next research line (anti-tunneling selector)")
    _add_proj(s)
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
    s.add_argument("--push-step")
    s.add_argument("--pop-step", action="store_true")
    s.add_argument("--touch", action="store_true")
    s.set_defaults(func=_cmd_board_update)

    s = sub.add_parser("add-person", help="Add or update a person in canonical data/people.json")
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
    s.add_argument("--calendar", default="gregorian")
    s.add_argument("--note")
    s.set_defaults(func=_cmd_add_person)

    s = sub.add_parser("add-source", help="Register a source in canonical data/sources.json")
    _add_proj(s)
    s.add_argument("--id")
    s.add_argument("--title", required=True)
    s.add_argument("--repository")
    s.add_argument("--call-number")
    s.add_argument("--url")
    s.add_argument("--access-mode", default="open")
    s.add_argument("--notes")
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
    s.add_argument("--actor")
    s.set_defaults(func=_cmd_add_entry)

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

    s = sub.add_parser("log-search", help="Append a GPS coverage row to data/searches.jsonl")
    _add_proj(s)
    s.add_argument("--actor", required=True)
    s.add_argument("--line", required=True)
    s.add_argument("--question", required=True)
    s.add_argument("--source-id")
    s.add_argument("--source-label")
    s.add_argument("--query", action="append")
    s.add_argument("--intended-range")
    s.add_argument("--covered-range")
    s.add_argument("--gap", action="append", help="Gap in format 'range:reason', e.g. '203:missing_frame'")
    s.add_argument("--mode", choices=["manual_eyes", "vision_reader", "htr", "fulltext_index", "catalog_only", "api_curl", "intake_staged"], required=True)
    s.add_argument("--outcome", choices=["matches", "empty", "homonyms_only", "access_blocked", "partial", "staged"], required=True)
    s.add_argument("--matched", action="append")
    s.add_argument("--next-step")
    s.set_defaults(func=_cmd_log_search)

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

    s = sub.add_parser("crop", help="Create a high-contrast zoom crop (*_crop) of a single archival entry")
    s.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    s.add_argument("--input", required=True)
    s.add_argument("--output", required=True)
    s.add_argument("--x", type=float, required=True)
    s.add_argument("--y", type=float, required=True)
    s.add_argument("--w", type=float, required=True)
    s.add_argument("--h", type=float, required=True)
    s.add_argument("--width", type=int, default=2200)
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
