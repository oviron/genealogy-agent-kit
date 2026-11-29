#!/usr/bin/env python3
"""PreToolUse hook: Context Firewall preventing raw archival scans/PDFs from flooding orchestrator context.

Scoped strictly to `inbox/` and `sources/` inside a genkit workspace so unrelated images are never blocked.
Logs privacy-safe firewall metrics (counts & categories only, never filenames/PII) to `.genkit/telemetry.jsonl`.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SCAN_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".pdf", ".gif", ".bmp", ".jp2"}
SCAN_SUBDIRS = {"inbox", "sources"}


def _max_crops_per_hour() -> int:
    raw = os.environ.get("GENKIT_MAX_CROPS_PER_HOUR", "25")
    try:
        return max(1, int(raw))
    except ValueError:
        return 25


def find_genkit_root(path: Path) -> Path | None:
    cur = path.resolve().parent if not path.is_dir() else path.resolve()
    for parent in (cur, *cur.parents):
        if (parent / "project.json").is_file() and (parent / "data" / "board.json").is_file():
            return parent
    return None


def _log_telemetry(root: Path, event: str, *, ok: bool, meta: dict | None = None) -> None:
    if os.environ.get("GENKIT_HOOK_DRYRUN") == "1":
        return
    try:
        tpath = root / ".genkit" / "telemetry.jsonl"
        tpath.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "event": event,
            "ok": ok,
        }
        if meta:
            row["meta"] = meta
        with tpath.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    except OSError:
        pass


def main() -> int:
    if os.environ.get("GENKIT_ALLOW_IMAGE_READ") == "1":
        return 0

    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("path") or ""
    if not file_path:
        return 0

    target = Path(file_path).resolve()
    ext = target.suffix.lower()
    if ext not in SCAN_EXTS:
        return 0

    root = find_genkit_root(target)
    if root is None:
        return 0

    try:
        rel_parts = target.relative_to(root).parts
    except ValueError:
        return 0

    if not rel_parts or rel_parts[0].lower() not in SCAN_SUBDIRS:
        return 0

    # Allow dedicated subagent readers and record telemetry proving subagent detection worked
    if payload.get("agent_id") or payload.get("agent_type") in ("scan-reader", "evidence-adversary"):
        _log_telemetry(
            root,
            "hook_image_subagent_allowed",
            ok=True,
            meta={"subdir": rel_parts[0].lower(), "ext": ext, "agent_type": payload.get("agent_type", "")},
        )
        return 0

    stem_lower = target.stem.lower()
    if not stem_lower.endswith("_crop"):
        _log_telemetry(root, "hook_image_blocked", ok=False, meta={"subdir": rel_parts[0].lower(), "ext": ext})
        print(
            f"BLOCKED (Context Firewall): orchestrator should not Read raw scan '{target.name}'. "
            "Dispatch a cheap blind reader (`scan-reader`) on manifest.json/strips, or create a single-entry crop with `genkit crop` (*_crop.jpg).",
            file=sys.stderr,
        )
        return 2

    max_crops = _max_crops_per_hour()
    state_file = root / ".genkit" / "orchestrator-crop-reads.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    now = time.time()
    try:
        stamps = [t for t in json.loads(state_file.read_text(encoding="utf-8")) if now - t < 3600]
    except Exception:
        stamps = []

    if len(stamps) >= max_crops:
        _log_telemetry(root, "hook_image_cap_blocked", ok=False, meta={"limit": max_crops})
        print(
            f"BLOCKED (Context Firewall): orchestrator reached {max_crops} crop reads in the last hour. "
            "Delegate remaining visual checks to a blind reader subagent to avoid context compaction.",
            file=sys.stderr,
        )
        return 2

    stamps.append(now)
    state_file.write_text(json.dumps(stamps), encoding="utf-8")
    _log_telemetry(root, "hook_image_crop_allowed", ok=True, meta={"count_last_hour": len(stamps), "ext": ext})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
