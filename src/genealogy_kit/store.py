"""Canonical file-based store with atomic writes for Genealogy Agent Kit.

Layout inside a genealogy project directory:
  project.json
  data/
    people.json             # accepted individuals (id -> record)
    families.json           # accepted family links (id -> record)
    places.json             # places with attested names & time-scoped jurisdictions
    sources.json            # archival/documentary sources (fond/collection/book)
    board.json              # portfolio of research lines (anti-tunneling state)
    searches.jsonl          # append-only GPS research log
    entries/E-0001.json     # one file per extracted source record + mentions
    hypotheses/H-0001.json  # one file per research question / competing claims
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
RESERVED_IDS = {"SUBM1"}

DEFAULT_PROJECT_CONFIG: dict[str, Any] = {
    "schema_version": SCHEMA_VERSION,
    "title": "Family Research Project",
    "submitter": "Genealogy Researcher",
    "language": "English",
    "default_privacy": "living_redacted",
    "onboarding_completed": False,
    "regions": [],
    "regional_packs": [],
    "team": {
        "primary_client": "generic",
        "primary_model": "",
        "subagents_enabled": False,
        "reader_model": "",
        "scout_model": "",
        "partner_engine": "none",
        "partner_mode": "single_agent_clean_context",
        "partner_command": "",
        "partner_thread_file": ".genkit/partner.thread",
        "browser_channel": "manual",
    },
}

REQUIRED_GITIGNORE_LINES = [
    ".cache/",
    ".genkit/",
    "inbox/",
    "private/",
    "*.tmp",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_safe_id(raw_id: str, kind: str = "id") -> str:
    """Reject path separators, traversal segments, and reserved GEDCOM IDs."""
    if not isinstance(raw_id, str) or not SAFE_ID_RE.match(raw_id):
        raise ValueError(
            f"Invalid {kind} '{raw_id}': must match {SAFE_ID_RE.pattern} (no slashes, spaces, or '..')."
        )
    if raw_id.upper() in RESERVED_IDS:
        raise ValueError(f"Reserved {kind} '{raw_id}' cannot be used.")
    return raw_id


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json_atomic(path: Path, payload: Any) -> None:
    """Atomically write pretty UTF-8 JSON so interrupted agents never corrupt state."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2, sort_keys=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for idx, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            try:
                rows.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{idx}: {exc}") from exc
    return rows


def next_prefixed_id(existing_ids: list[str] | set[str], prefix: str, width: int = 4) -> str:
    pat = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    max_num = 0
    for item in existing_ids:
        m = pat.match(item)
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"


class ProjectStore:
    """Cohesive interface to a genealogy research workspace."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.data_dir = self.root / "data"
        self.entries_dir = self.data_dir / "entries"
        self.hypotheses_dir = self.data_dir / "hypotheses"
        self.scans_dir = self.root / "sources"
        self.requests_dir = self.root / "requests"
        self.tasks_dir = self.root / "team" / "tasks"
        self.out_dir = self.root / "team" / "out"

    @property
    def config_path(self) -> Path:
        return self.root / "project.json"

    @property
    def people_path(self) -> Path:
        return self.data_dir / "people.json"

    @property
    def families_path(self) -> Path:
        return self.data_dir / "families.json"

    @property
    def places_path(self) -> Path:
        return self.data_dir / "places.json"

    @property
    def sources_path(self) -> Path:
        return self.data_dir / "sources.json"

    @property
    def board_path(self) -> Path:
        return self.data_dir / "board.json"

    @property
    def searches_path(self) -> Path:
        return self.data_dir / "searches.jsonl"

    def init(
        self,
        title: str = "Family Research Project",
        submitter: str = "Genealogy Researcher",
        language: str = "English",
        packs: list[str] | None = None,
    ) -> None:
        for d in (
            self.data_dir,
            self.entries_dir,
            self.hypotheses_dir,
            self.scans_dir,
            self.requests_dir,
            self.tasks_dir,
            self.out_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        if not self.config_path.exists():
            cfg = json.loads(json.dumps(DEFAULT_PROJECT_CONFIG))
            cfg["title"] = title
            cfg["submitter"] = submitter
            cfg["language"] = language
            cfg["regional_packs"] = list(packs or [])
            write_json_atomic(self.config_path, cfg)

        for path, default in (
            (self.people_path, {"schema_version": SCHEMA_VERSION, "people": {}}),
            (self.families_path, {"schema_version": SCHEMA_VERSION, "families": {}}),
            (self.places_path, {"schema_version": SCHEMA_VERSION, "places": {}}),
            (self.sources_path, {"schema_version": SCHEMA_VERSION, "sources": {}}),
            (self.board_path, {"schema_version": SCHEMA_VERSION, "timebox_minutes": 60, "lines": []}),
        ):
            if not path.exists():
                write_json_atomic(path, default)

        if not self.searches_path.exists():
            self.searches_path.touch()

        gitignore = self.root / ".gitignore"
        existing_lines = (
            gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
        )
        missing = [ln for ln in REQUIRED_GITIGNORE_LINES if ln not in existing_lines]
        if missing:
            prefix = (
                "\n".join(existing_lines) + ("\n" if existing_lines else "")
                + "# Privacy-by-default: keep raw staging frames & private state out of git\n"
            )
            write_text_atomic(gitignore, prefix + "\n".join(missing) + "\n")

    def load_config(self) -> dict[str, Any]:
        cfg = read_json(self.config_path)
        if cfg is None:
            raise FileNotFoundError(f"Not a genkit workspace (missing {self.config_path}). Run `genkit init`.")
        return cfg

    def load_people(self) -> dict[str, dict[str, Any]]:
        doc = read_json(self.people_path, {"people": {}})
        return doc.get("people", {})

    def save_people(self, people: dict[str, dict[str, Any]]) -> None:
        write_json_atomic(self.people_path, {"schema_version": SCHEMA_VERSION, "people": people})

    def load_families(self) -> dict[str, dict[str, Any]]:
        doc = read_json(self.families_path, {"families": {}})
        return doc.get("families", {})

    def save_families(self, families: dict[str, dict[str, Any]]) -> None:
        write_json_atomic(self.families_path, {"schema_version": SCHEMA_VERSION, "families": families})

    def load_places(self) -> dict[str, dict[str, Any]]:
        doc = read_json(self.places_path, {"places": {}})
        return doc.get("places", {})

    def save_places(self, places: dict[str, dict[str, Any]]) -> None:
        write_json_atomic(self.places_path, {"schema_version": SCHEMA_VERSION, "places": places})

    def load_sources(self) -> dict[str, dict[str, Any]]:
        doc = read_json(self.sources_path, {"sources": {}})
        return doc.get("sources", {})

    def save_sources(self, sources: dict[str, dict[str, Any]]) -> None:
        write_json_atomic(self.sources_path, {"schema_version": SCHEMA_VERSION, "sources": sources})

    def load_board(self) -> dict[str, Any]:
        return read_json(self.board_path, {"schema_version": SCHEMA_VERSION, "timebox_minutes": 60, "lines": []})

    def save_board(self, board: dict[str, Any]) -> None:
        board.setdefault("schema_version", SCHEMA_VERSION)
        write_json_atomic(self.board_path, board)

    def load_entries(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        if not self.entries_dir.exists():
            return out
        for p in sorted(self.entries_dir.glob("*.json")):
            rec = read_json(p)
            if isinstance(rec, dict) and rec.get("id"):
                out[rec["id"]] = rec
        return out

    def save_entry(self, entry: dict[str, Any]) -> Path:
        eid = validate_safe_id(entry["id"], "entry_id")
        path = (self.entries_dir / f"{eid}.json").resolve()
        if path.parent != self.entries_dir.resolve():
            raise ValueError(f"Entry path escapes entries dir: {eid}")
        write_json_atomic(path, entry)
        return path

    def load_hypotheses(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        if not self.hypotheses_dir.exists():
            return out
        for p in sorted(self.hypotheses_dir.glob("*.json")):
            rec = read_json(p)
            if isinstance(rec, dict) and rec.get("id"):
                out[rec["id"]] = rec
        return out

    def save_hypothesis(self, hypothesis: dict[str, Any]) -> Path:
        hid = validate_safe_id(hypothesis["id"], "hypothesis_id")
        path = (self.hypotheses_dir / f"{hid}.json").resolve()
        if path.parent != self.hypotheses_dir.resolve():
            raise ValueError(f"Hypothesis path escapes hypotheses dir: {hid}")
        write_json_atomic(path, hypothesis)
        return path

    def load_searches(self) -> list[dict[str, Any]]:
        return read_jsonl(self.searches_path)

    def append_search(self, row: dict[str, Any]) -> dict[str, Any]:
        searches = self.load_searches()
        if not row.get("id"):
            row["id"] = next_prefixed_id([s.get("id", "") for s in searches], "SRCH-")
        validate_safe_id(row["id"], "search_id")
        row.setdefault("timestamp", utc_now_iso())
        append_jsonl(self.searches_path, row)
        return row

    def add_person(self, person: dict[str, Any], *, overwrite: bool = False) -> dict[str, Any]:
        people = self.load_people()
        pid = validate_safe_id(person.get("id") or next_prefixed_id(people.keys(), "P"), "person_id")
        if pid in people and not overwrite:
            existing = dict(people[pid])
            names = dict(existing.get("names") or {})
            for k, v in (person.get("names") or {}).items():
                if v:
                    names[k] = v
            existing["names"] = names
            for field in ("sex", "confidence", "label"):
                if person.get(field) and not (field == "sex" and person[field] == "U" and existing.get("sex") not in (None, "", "U")):
                    existing[field] = person[field]
            if person.get("living") in (True, False):
                existing["living"] = person["living"]
            for ev_key in ("birth", "death", "burial"):
                if isinstance(person.get(ev_key), dict) and person[ev_key]:
                    merged_ev = dict(existing.get(ev_key) or {})
                    ev_refs = list(merged_ev.get("source_entries") or [])
                    for eid in person[ev_key].get("source_entries") or []:
                        if eid and eid not in ev_refs:
                            ev_refs.append(eid)
                    merged_ev.update(
                        {
                            k: v
                            for k, v in person[ev_key].items()
                            if k != "source_entries" and v is not None and v != ""
                        }
                    )
                    if ev_refs:
                        merged_ev["source_entries"] = ev_refs
                    existing[ev_key] = merged_ev
            for list_field in ("bio_notes", "source_entries"):
                cur = list(existing.get(list_field) or [])
                for item in person.get(list_field) or []:
                    if item and item not in cur:
                        cur.append(item)
                existing[list_field] = cur
            if person.get("events"):
                existing.setdefault("events", []).extend(person["events"])
            if person.get("media"):
                existing.setdefault("media", []).extend(person["media"])
            existing.setdefault("living", "unknown")
            existing.setdefault("confidence", "user_reported")
            existing.setdefault("events", [])
            existing.setdefault("source_entries", [])
            existing.setdefault("media", [])
            people[pid] = existing
            self.save_people(people)
            return existing

        person["id"] = pid
        person.setdefault("living", "unknown")
        person.setdefault("confidence", "user_reported")
        person.setdefault("names", {})
        person.setdefault("events", [])
        person.setdefault("source_entries", [])
        person.setdefault("media", [])
        people[pid] = person
        self.save_people(people)
        return person

    def add_source(self, source: dict[str, Any], *, overwrite: bool = False) -> dict[str, Any]:
        sources = self.load_sources()
        sid = validate_safe_id(source.get("id") or next_prefixed_id(sources.keys(), "S"), "source_id")
        if sid in sources and not overwrite:
            existing = dict(sources[sid])
            for k, v in source.items():
                if k == "id":
                    continue
                if k == "lines" and isinstance(v, list):
                    cur = list(existing.get("lines") or [])
                    for ln in v:
                        if ln and ln not in cur:
                            cur.append(ln)
                    existing["lines"] = cur
                elif k == "coverage" and isinstance(v, dict) and v:
                    cov = dict(existing.get("coverage") or {})
                    cov.update({ck: cv for ck, cv in v.items() if cv not in (None, "")})
                    existing["coverage"] = cov
                elif v not in (None, "", []):
                    existing[k] = v
            sources[sid] = existing
            self.save_sources(sources)
            return existing

        source["id"] = sid
        sources[sid] = source
        self.save_sources(sources)
        return source

    @staticmethod
    def _detect_vital_field(event: dict[str, Any]) -> str | None:
        """Map primary vital events (BIRT/DEAT/BURI) to top-level person fields (birth/death/burial)."""
        tag = str(event.get("gedcom_tag") or "").strip().upper()
        typ = str(event.get("type") or "").strip().lower()
        if tag == "BIRT" or (typ == "birth" and tag in ("", "BIRT", "EVEN")):
            return "birth"
        if tag == "DEAT" or (typ == "death" and tag in ("", "DEAT", "EVEN")):
            return "death"
        if tag == "BURI" or (typ == "burial" and tag in ("", "BURI", "EVEN")):
            return "burial"
        return None

    def add_event(self, person_id: str, event: dict[str, Any]) -> dict[str, Any]:
        people = self.load_people()
        if person_id not in people:
            raise ValueError(f"Unknown person_id: {person_id}")
        entries = self.load_entries()
        ev_entries = list(event.get("source_entries") or [])
        for eid in ev_entries:
            if eid not in entries:
                raise ValueError(f"Unknown entry_id in event: {eid}")

        p = people[person_id]
        vital_field = self._detect_vital_field(event)
        if vital_field is not None:
            merged = dict(p.get(vital_field) or {})
            for key in ("date", "place", "value", "note", "confidence"):
                val = event.get(key)
                if val not in (None, "", {}):
                    merged[key] = val
            cur_refs = list(merged.get("source_entries") or [])
            for eid in ev_entries:
                if eid not in cur_refs:
                    cur_refs.append(eid)
            if cur_refs:
                merged["source_entries"] = cur_refs
            if vital_field == "death" and not (merged.get("date") or merged.get("place")) and merged.get("value"):
                merged["confirmed"] = True
            p[vital_field] = merged
            if vital_field in ("death", "burial") and p.get("living") in (None, "", "unknown"):
                p["living"] = False
            p_refs = p.setdefault("source_entries", [])
            for eid in ev_entries:
                if eid not in p_refs:
                    p_refs.append(eid)
            self.save_people(people)
            return merged

        events = p.setdefault("events", [])

        def _norm_key(ev: dict[str, Any]) -> tuple[str, str, str, str, str]:
            d = ev.get("date")
            dkey = ""
            if isinstance(d, dict):
                dkey = str(d.get("value") or d.get("raw") or f"{d.get('from', '')}..{d.get('to', '')}").strip().lower()
            elif d:
                dkey = str(d).strip().lower()
            return (
                str(ev.get("category") or "").strip().lower(),
                str(ev.get("type") or ev.get("gedcom_tag") or "").strip().lower(),
                str(ev.get("value") or "").strip().lower(),
                dkey,
                str(ev.get("place") or "").strip().lower(),
            )

        target_key = _norm_key(event)
        saved = event
        for existing in events:
            if isinstance(existing, dict) and _norm_key(existing) == target_key:
                cur_refs = list(existing.get("source_entries") or [])
                for eid in ev_entries:
                    if eid not in cur_refs:
                        cur_refs.append(eid)
                existing["source_entries"] = cur_refs
                if event.get("note") and not existing.get("note"):
                    existing["note"] = event["note"]
                if event.get("confidence"):
                    existing["confidence"] = event["confidence"]
                saved = existing
                break
        else:
            events.append(event)

        p_refs = p.setdefault("source_entries", [])
        for eid in ev_entries:
            if eid not in p_refs:
                p_refs.append(eid)

        self.save_people(people)
        return saved

    def add_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        sources = self.load_sources()
        if entry.get("source_id") and entry["source_id"] not in sources:
            raise ValueError(f"Unknown source_id: {entry['source_id']}")
        entries = self.load_entries()
        eid = validate_safe_id(entry.get("id") or next_prefixed_id(entries.keys(), "E-"), "entry_id")
        entry["id"] = eid
        entry.setdefault("mentions", [])
        files = entry.setdefault("files", [])
        if not isinstance(files, list):
            raise ValueError(f"Entry '{eid}' field 'files' must be a list of objects ({{path, role/kind, title}}).")
        for idx, fobj in enumerate(files):
            if not isinstance(fobj, dict) or not isinstance(fobj.get("path"), str) or not fobj["path"].strip():
                raise ValueError(
                    f"Entry '{eid}' files[{idx}] must be an object with a non-empty 'path' string "
                    f"(e.g. {{\"path\": \"sources/crop.jpg\", \"role\": \"crop\"}}), got {type(fobj).__name__}: {fobj!r}."
                )
        entry.setdefault("created_at", utc_now_iso())
        self.save_entry(entry)
        return entry

    def add_hypothesis(self, hyp: dict[str, Any]) -> dict[str, Any]:
        hyps = self.load_hypotheses()
        hid = validate_safe_id(hyp.get("id") or next_prefixed_id(hyps.keys(), "H-"), "hypothesis_id")
        hyp["id"] = hid
        hyp.setdefault("status", "open")
        hyp.setdefault("competing_explanations", [])
        hyp.setdefault("evidence_for", [])
        hyp.setdefault("evidence_against", [])
        hyp.setdefault("updated_at", utc_now_iso())
        self.save_hypothesis(hyp)
        return hyp
