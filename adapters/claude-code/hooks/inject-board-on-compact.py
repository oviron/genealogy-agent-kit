#!/usr/bin/env python3
"""SessionStart (compact) hook: re-inject BOARD.md + team profile after context compaction.

Resolves the genkit workspace from `GENKIT_PROJECT` env var first, then walks upward from
`CLAUDE_PROJECT_DIR` or CWD. Logs `hook_compact_fired` to `.genkit/telemetry.jsonl`.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def _is_genkit_root(p: Path) -> bool:
    return (p / "project.json").is_file() and (p / "data" / "board.json").is_file()


def find_genkit_root() -> Path | None:
    explicit = os.environ.get("GENKIT_PROJECT", "").strip()
    if explicit:
        ep = Path(explicit).expanduser().resolve()
        if _is_genkit_root(ep):
            return ep
    start = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
    for parent in (start, *start.parents):
        if _is_genkit_root(parent):
            return parent
    return None


def _log_compact(root: Path) -> None:
    if os.environ.get("GENKIT_HOOK_DRYRUN") == "1":
        return
    try:
        tpath = root / ".genkit" / "telemetry.jsonl"
        tpath.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "event": "hook_compact_fired",
            "ok": True,
        }
        with tpath.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    except OSError:
        pass


def main() -> int:
    root = find_genkit_root()
    if root is None:
        return 0

    _log_compact(root)
    board_md = root / "BOARD.md"
    if not board_md.exists():
        return 0

    snippet = board_md.read_text(encoding="utf-8")[:4000]
    output = {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": (
                "Context was compacted. Before resuming any single volume, review the Line Portfolio Board below "
                "and run `genkit next` to prevent single-line tunnel vision:\n\n"
                + snippet
            ),
        }
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
