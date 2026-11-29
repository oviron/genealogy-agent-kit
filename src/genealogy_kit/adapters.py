"""Client adapter installation (`genkit install-adapter`) and workspace diagnostics (`genkit doctor`)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .store import ProjectStore, read_json, write_json_atomic
from .telemetry import telemetry_path
from .validate import validate_project


def detect_kit_root(explicit: Path | None = None) -> Path | None:
    """Locate the genealogy-agent-kit repository root containing adapters/."""
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if (p / "adapters" / "claude-code" / "hooks").is_dir():
            return p
        return None
    # When installed editable from repo, __file__ sits at <repo>/src/genealogy_kit/adapters.py
    cand = Path(__file__).resolve().parent.parent.parent
    if (cand / "adapters" / "claude-code" / "hooks").is_dir():
        return cand
    return None


def _hook_already_registered(entries: list[dict[str, Any]], marker: str) -> bool:
    for entry in entries:
        for h in entry.get("hooks", []):
            if marker in str(h.get("command", "")):
                return True
    return False


def install_claude_adapter(
    store: ProjectStore,
    *,
    claude_dir: Path | None = None,
    kit_root: Path | None = None,
) -> dict[str, Any]:
    """Install Claude Code hooks (merged safely into settings.local.json) and pinned agents.

    Works seamlessly in Claude Desktop without requiring CLI `--plugin-dir`.
    """
    resolved_kit = detect_kit_root(kit_root)
    if resolved_kit is None:
        raise FileNotFoundError(
            "Could not locate adapters/claude-code/. Pass --kit-root /path/to/genealogy-agent-kit."
        )

    target_claude = (Path(claude_dir).expanduser().resolve() if claude_dir else (store.root / ".claude"))
    agents_dst = target_claude / "agents"
    agents_dst.mkdir(parents=True, exist_ok=True)

    agents_src = resolved_kit / "adapters" / "claude-code" / "agents"
    hooks_src = resolved_kit / "adapters" / "claude-code" / "hooks"

    installed_agents: list[str] = []
    for md in sorted(agents_src.glob("*.md")):
        dst = agents_dst / md.name
        shutil.copy2(md, dst)
        installed_agents.append(str(dst))

    settings_path = target_claude / "settings.local.json"
    settings = read_json(settings_path, {})
    if not isinstance(settings, dict):
        settings = {}
    hooks = settings.setdefault("hooks", {})
    pre_list = hooks.setdefault("PreToolUse", [])
    start_list = hooks.setdefault("SessionStart", [])

    guard_derived = str((hooks_src / "guard-derived-files.py").resolve())
    guard_images = str((hooks_src / "guard-orchestrator-images.py").resolve())
    inject_board = str((hooks_src / "inject-board-on-compact.py").resolve())

    added_hooks: list[str] = []
    if not _hook_already_registered(pre_list, "guard-derived-files.py"):
        pre_list.append(
            {
                "matcher": "Edit|Write|MultiEdit|NotebookEdit",
                "hooks": [{"type": "command", "command": f'python3 "{guard_derived}"'}],
            }
        )
        added_hooks.append("guard-derived-files.py")

    if not _hook_already_registered(pre_list, "guard-orchestrator-images.py"):
        pre_list.append(
            {
                "matcher": "Read",
                "hooks": [{"type": "command", "command": f'python3 "{guard_images}"'}],
            }
        )
        added_hooks.append("guard-orchestrator-images.py")

    if not _hook_already_registered(start_list, "inject-board-on-compact.py"):
        start_list.append(
            {
                "matcher": "compact",
                "hooks": [
                    {
                        "type": "command",
                        "command": f'GENKIT_PROJECT="{store.root}" python3 "{inject_board}"',
                    }
                ],
            }
        )
        added_hooks.append("inject-board-on-compact.py")

    write_json_atomic(settings_path, settings)
    return {
        "client": "claude-code",
        "claude_dir": str(target_claude),
        "settings_path": str(settings_path),
        "installed_agents": installed_agents,
        "added_hooks": added_hooks,
        "note": "Start a new Claude Code / Claude Desktop session for newly installed hooks and agents to take effect.",
    }


def _find_claude_settings(store: ProjectStore, explicit_claude_dir: Path | None) -> list[Path]:
    cands: list[Path] = []
    if explicit_claude_dir:
        cands.append(Path(explicit_claude_dir).expanduser().resolve())
    for parent in (store.root, *store.root.parents):
        cd = parent / ".claude"
        if cd.is_dir() and cd not in cands:
            cands.append(cd)
            break  # Stop at nearest repo-level .claude
    return cands


def run_doctor(store: ProjectStore, *, claude_dir: Path | None = None) -> dict[str, Any]:
    """Run startup diagnostics on a genkit workspace."""
    checks: list[dict[str, Any]] = []

    cfg_exists = store.config_path.is_file()
    checks.append({"check": "workspace_initialized", "ok": cfg_exists, "detail": str(store.config_path)})
    if not cfg_exists:
        return {"ok": False, "checks": checks}

    cfg = store.load_config()
    onboarded = bool(cfg.get("onboarding_completed", False))
    checks.append(
        {
            "check": "onboarding_completed",
            "ok": onboarded,
            "detail": "Run `genkit configure ... --complete-onboarding`" if not onboarded else "configured",
        }
    )

    issues = validate_project(store)
    errs = [i for i in issues if i.severity == "error"]
    warns = [i for i in issues if i.severity == "warning"]
    checks.append(
        {
            "check": "data_validation",
            "ok": len(errs) == 0,
            "detail": f"{len(errs)} errors, {len(warns)} warnings",
        }
    )

    ffmpeg = shutil.which("ffmpeg")
    checks.append({"check": "ffmpeg_available", "ok": bool(ffmpeg), "detail": ffmpeg or "not found (strips/crops disabled)"})

    team = cfg.get("team") or {}
    partner = str(team.get("partner_engine") or "none")
    if partner not in ("", "none", "custom"):
        p_bin = shutil.which(partner)
        checks.append(
            {
                "check": f"partner_cli_{partner}",
                "ok": bool(p_bin),
                "detail": p_bin or f"'{partner}' not found in PATH",
            }
        )

    # Check Claude Code hooks/agents if primary client is claude-code (or always as advisory)
    claude_dirs = _find_claude_settings(store, claude_dir)
    found_hooks: set[str] = set()
    found_agents: set[str] = set()
    for cd in claude_dirs:
        sp = cd / "settings.local.json"
        if sp.is_file():
            raw = sp.read_text(encoding="utf-8", errors="ignore")
            for hname in ("guard-derived-files.py", "guard-orchestrator-images.py", "inject-board-on-compact.py"):
                if hname in raw:
                    found_hooks.add(hname)
        ad = cd / "agents"
        if ad.is_dir():
            for aname in ("scan-reader.md", "archive-scout.md", "evidence-adversary.md"):
                if (ad / aname).is_file():
                    found_agents.add(aname)

    is_claude = str(team.get("primary_client", "")).lower() in ("claude", "claude-code", "claude-desktop")
    checks.append(
        {
            "check": "claude_hooks_installed",
            "ok": (len(found_hooks) == 3) if is_claude else True,
            "detail": (
                f"{len(found_hooks)}/3 hooks active in {[str(c) for c in claude_dirs]}"
                if found_hooks
                else "Not installed in .claude/settings.local.json (run `genkit install-adapter --client claude-code`)"
            ),
        }
    )
    checks.append(
        {
            "check": "claude_agents_installed",
            "ok": (len(found_agents) == 3) if is_claude else True,
            "detail": (
                f"{len(found_agents)}/3 pinned agents present"
                if found_agents
                else "Not installed in .claude/agents/ (run `genkit install-adapter --client claude-code`)"
            ),
        }
    )

    tpath = telemetry_path(store.root)
    checks.append(
        {
            "check": "telemetry_log",
            "ok": True,
            "detail": f"{tpath} ({'present' if tpath.is_file() else 'will be created on first event'})",
        }
    )

    return {
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
    }
