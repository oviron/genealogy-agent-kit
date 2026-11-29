#!/usr/bin/env python3
"""PreToolUse hook: Context Firewall preventing raw archival scans/PDFs from flooding orchestrator context.

Scoped strictly to `inbox/` and `sources/` inside a genkit workspace so unrelated images are never blocked:
- Dedicated subagents (`agent_id` / `agent_type` present, or `GENKIT_ALLOW_IMAGE_READ=1`) may read staged scans.
- The orchestrator may read single zoomed verification crops (`*_crop.*`), capped per hour.
- Bulk reads of raw/staged scans (including PDFs) are blocked with a prompt to dispatch `scan-reader`.
"""

from __future__ import annotations

import json
import os
import sys
import time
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


def main() -> int:
    if os.environ.get("GENKIT_ALLOW_IMAGE_READ") == "1":
        return 0

    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    # Allow dedicated subagent readers
    if payload.get("agent_id") or payload.get("agent_type") in ("scan-reader", "evidence-adversary"):
        return 0

    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("path") or ""
    if not file_path:
        return 0

    target = Path(file_path).resolve()
    if target.suffix.lower() not in SCAN_EXTS:
        return 0

    root = find_genkit_root(target)
    if root is None:
        return 0  # Not a genkit workspace

    try:
        rel_parts = target.relative_to(root).parts
    except ValueError:
        return 0

    # Only gate archival scans under inbox/ or sources/
    if not rel_parts or rel_parts[0].lower() not in SCAN_SUBDIRS:
        return 0

    stem_lower = target.stem.lower()
    if not stem_lower.endswith("_crop"):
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
        print(
            f"BLOCKED (Context Firewall): orchestrator reached {max_crops} crop reads in the last hour. "
            "Delegate remaining visual checks to a blind reader subagent to avoid context compaction.",
            file=sys.stderr,
        )
        return 2

    stamps.append(now)
    state_file.write_text(json.dumps(stamps), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
