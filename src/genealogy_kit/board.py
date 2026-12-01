"""Anti-tunneling portfolio board logic (`genkit next`, `genkit board-update`)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .store import ProjectStore, utc_now_iso

PRIORITY_WEIGHT = {"high": 3, "normal": 2, "low": 1}


def _parse_ts(ts: str | None) -> float:
    if not ts:
        return 0.0
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def recommend_next(store: ProjectStore, *, now_ts: float | None = None) -> dict[str, Any]:
    """Select the next line to work on, strictly rotating away from over-timebox lines when alternatives exist."""
    board = store.load_board()
    timebox = int(board.get("timebox_minutes", 60))
    lines = board.get("lines", [])
    cur_ts = now_ts if now_ts is not None else datetime.now(timezone.utc).timestamp()

    active_ready: list[dict[str, Any]] = []
    needs_scout: list[dict[str, Any]] = []
    over_timebox: list[dict[str, Any]] = []

    for ln in lines:
        status = ln.get("status", "active")
        if status in ("paused", "done"):
            continue
        spent = int(ln.get("current_block_minutes", 0) or 0)
        is_over = spent >= timebox and status == "active"
        if is_over:
            over_timebox.append(ln)
        if status == "active" and ln.get("ready_queue"):
            idle_hours = max(0.0, (cur_ts - _parse_ts(ln.get("last_meaningful_at"))) / 3600.0)
            pweight = PRIORITY_WEIGHT.get(ln.get("priority", "normal"), 2)
            score = (idle_hours + 0.5) * pweight
            active_ready.append(
                {
                    "line_id": ln["id"],
                    "name": ln.get("name", ln["id"]),
                    "owner": ln.get("owner", "unassigned"),
                    "priority": ln.get("priority", "normal"),
                    "idle_hours": round(idle_hours, 2),
                    "current_block_minutes": spent,
                    "over_timebox": is_over,
                    "next_step": ln["ready_queue"][0],
                    "score": round(score, 2),
                }
            )
        elif status in ("active", "blocked") and not ln.get("ready_queue"):
            needs_scout.append(
                {
                    "line_id": ln["id"],
                    "name": ln.get("name", ln["id"]),
                    "status": status,
                    "blocker": ln.get("blocker", ""),
                    "return_trigger": ln.get("return_trigger", ""),
                }
            )

    active_ready.sort(key=lambda item: (1 if item["over_timebox"] else 0, -item["score"], item["line_id"]))
    rotation_cycle = int(board.get("rotation_cycle", 1) or 1)
    cycle_complete = len(active_ready) >= 2 and all(item["over_timebox"] for item in active_ready)

    from .coverage import find_blind_spots

    blind_spots = find_blind_spots(store, limit=5)

    return {
        "generated_at": utc_now_iso(),
        "timebox_minutes": timebox,
        "rotation_cycle": rotation_cycle,
        "cycle_complete": cycle_complete,
        "recommended": active_ready[0] if active_ready else None,
        "ranked_ready_lines": active_ready,
        "lines_needing_queue_prep": needs_scout,
        "lines_over_timebox": [ln["id"] for ln in over_timebox],
        "blind_spot_people": blind_spots["under_researched_people"],
        "unknown_living_review": blind_spots["unknown_living_review"],
    }


def reset_rotation_cycle(store: ProjectStore) -> dict[str, Any]:
    """Advance to the next rotation cycle and zero current_block_minutes on active lines (preserving total_minutes)."""
    board = store.load_board()
    new_cycle = int(board.get("rotation_cycle", 1) or 1) + 1
    board["rotation_cycle"] = new_cycle
    reset_lines: list[str] = []
    for ln in board.get("lines", []):
        if ln.get("status", "active") == "active":
            ln["current_block_minutes"] = 0
            if ln.get("id"):
                reset_lines.append(ln["id"])
    store.save_board(board)
    return {"rotation_cycle": new_cycle, "reset_lines": reset_lines}


def upsert_line(
    store: ProjectStore,
    line_id: str,
    *,
    name: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    owner: str | None = None,
    current_question: str | None = None,
    blocker: str | None = None,
    return_trigger: str | None = None,
    add_minutes: int | None = None,
    reset_block: bool = False,
    clear_queue: bool = False,
    push_step: str | None = None,
    push_steps: list[str] | None = None,
    remove_step: str | None = None,
    remove_steps: list[str] | None = None,
    pop_step: bool = False,
    touch: bool = False,
) -> dict[str, Any]:
    board = store.load_board()
    lines = board.setdefault("lines", [])
    target = next((ln for ln in lines if ln.get("id") == line_id), None)
    if target is None:
        target = {
            "id": line_id,
            "name": name or line_id,
            "status": status or "active",
            "priority": priority or "normal",
            "owner": owner or "unassigned",
            "current_question": current_question or "",
            "ready_queue": [],
            "blocker": blocker or "",
            "return_trigger": return_trigger or "",
            "last_meaningful_at": utc_now_iso(),
            "current_block_minutes": 0,
            "total_minutes": 0,
        }
        lines.append(target)

    if name is not None:
        target["name"] = name
    if status is not None:
        target["status"] = status
    if priority is not None:
        target["priority"] = priority
    if owner is not None:
        target["owner"] = owner
    if current_question is not None:
        target["current_question"] = current_question
    if blocker is not None:
        target["blocker"] = blocker
    if return_trigger is not None:
        target["return_trigger"] = return_trigger
    if reset_block:
        target["current_block_minutes"] = 0
    if add_minutes is not None:
        target["current_block_minutes"] = int(target.get("current_block_minutes", 0)) + add_minutes
        target["total_minutes"] = int(target.get("total_minutes", 0)) + add_minutes

    queue = target.setdefault("ready_queue", [])
    if clear_queue:
        queue.clear()
    to_remove: list[str] = []
    if remove_step is not None:
        to_remove.append(remove_step)
    if remove_steps:
        to_remove.extend(remove_steps)
    if to_remove:
        digit_indices = sorted({int(r) for r in to_remove if r.isdigit()}, reverse=True)
        for idx in digit_indices:
            if 0 <= idx < len(queue):
                queue.pop(idx)
        for r in to_remove:
            if r.isdigit():
                continue
            needle = r.lower()
            for idx, item in enumerate(queue):
                if needle in str(item).lower():
                    queue.pop(idx)
                    break
    if pop_step and queue:
        queue.pop(0)

    to_add: list[str] = []
    if push_step:
        to_add.append(push_step)
    if push_steps:
        to_add.extend(push_steps)
    for step in to_add:
        if step and step not in queue:
            queue.append(step)

    if touch:
        target["last_meaningful_at"] = utc_now_iso()

    store.save_board(board)
    return target
