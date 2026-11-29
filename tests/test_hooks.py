import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genealogy_kit.store import ProjectStore

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "adapters" / "claude-code" / "hooks"


def _run_hook(script: str, payload: dict, env_extra: dict | None = None) -> subprocess.CompletedProcess[str]:
    import os

    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(HOOKS_DIR / script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
    )


class ClaudeCodeHooksTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = ProjectStore(self.root)
        self.store.init(title="Hook Test")
        (self.root / "BOARD.md").write_text("# Research Board\nLine A waiting\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_derived_file_guard_case_insensitive_and_scoped(self) -> None:
        blocked = _run_hook("guard-derived-files.py", {"tool_input": {"file_path": str(self.root / "TREE.GED")}})
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("BLOCKED", blocked.stderr)

        allowed = _run_hook("guard-derived-files.py", {"tool_input": {"file_path": str(self.root / "data" / "people.json")}})
        self.assertEqual(allowed.returncode, 0)

        with tempfile.TemporaryDirectory() as other:
            other_res = _run_hook("guard-derived-files.py", {"tool_input": {"file_path": str(Path(other) / "tree.ged")}})
            self.assertEqual(other_res.returncode, 0)

    def test_image_context_firewall_blocks_raw_and_pdf_allows_crop_docs_and_subagent(self) -> None:
        raw_img = self.root / "inbox" / "i124.jpg"
        raw_pdf = self.root / "inbox" / "book.pdf"
        crop_img = self.root / "sources" / "1883-birth_crop.jpg"
        docs_img = self.root / "docs" / "diagram.png"
        for p in (raw_img, raw_pdf, crop_img, docs_img):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"bytes")

        # Orchestrator blocked on raw scan & PDF in inbox/
        self.assertEqual(_run_hook("guard-orchestrator-images.py", {"tool_input": {"file_path": str(raw_img)}}).returncode, 2)
        self.assertEqual(_run_hook("guard-orchestrator-images.py", {"tool_input": {"file_path": str(raw_pdf)}}).returncode, 2)

        # Unrelated docs image outside inbox/sources is NOT blocked
        self.assertEqual(_run_hook("guard-orchestrator-images.py", {"tool_input": {"file_path": str(docs_img)}}).returncode, 0)

        # Orchestrator allowed on single _crop.jpg even if GENKIT_MAX_CROPS_PER_HOUR is invalid string
        res_crop = _run_hook(
            "guard-orchestrator-images.py",
            {"tool_input": {"file_path": str(crop_img)}},
            env_extra={"GENKIT_MAX_CROPS_PER_HOUR": "not-a-number"},
        )
        self.assertEqual(res_crop.returncode, 0)

        # Dedicated subagent allowed on raw scan
        res_sub = _run_hook(
            "guard-orchestrator-images.py",
            {"agent_type": "scan-reader", "tool_input": {"file_path": str(raw_img)}},
        )
        self.assertEqual(res_sub.returncode, 0)

    def test_compact_hook_injects_board_md(self) -> None:
        res = _run_hook("inject-board-on-compact.py", {}, env_extra={"CLAUDE_PROJECT_DIR": str(self.root)})
        self.assertEqual(res.returncode, 0)
        data = json.loads(res.stdout)
        ctx = data["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Line A waiting", ctx)
        self.assertIn("genkit next", ctx)


if __name__ == "__main__":
    unittest.main()
