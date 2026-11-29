#!/usr/bin/env python3
"""SessionStart (compact) hook: re-inject BOARD.md after context compaction so research never tunnels."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def find_genkit_root(start: Path) -> Path | None:
    cur = start.resolve()
    for parent in (cur, *cur.parents):
        if (parent / "project.json").is_file() and (parent / "data" / "board.json").is_file():
            return parent
    return None


def main() -> int:
    cwd = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    root = find_genkit_root(cwd)
    if root is None:
        return 0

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
