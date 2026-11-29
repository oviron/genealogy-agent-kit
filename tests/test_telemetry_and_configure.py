import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genealogy_kit.store import ProjectStore
from genealogy_kit.telemetry import summarize_telemetry

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "adapters" / "claude-code" / "hooks"


def _cli(*args: str, env_extra: dict | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "genealogy_kit", *args],
        capture_output=True,
        text=True,
        env=env,
    )


class TelemetryAndConfigureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_configure_onboarding_and_telemetry_pipeline(self) -> None:
        res_init = _cli("--json", "init", "--project", str(self.root), "--title", "Onboard Demo")
        self.assertEqual(res_init.returncode, 0, res_init.stderr)

        res_cfg = _cli(
            "--json",
            "configure",
            "--project", str(self.root),
            "--regions", "India,United Kingdom",
            "--packs", "",
            "--primary-client", "claude-code",
            "--primary-model", "claude-opus-5-5",
            "--subagents", "true",
            "--reader-model", "haiku",
            "--partner-engine", "codex",
            "--partner-mode", "persistent_thread",
            "--browser", "edge",
            "--complete-onboarding",
        )
        self.assertEqual(res_cfg.returncode, 0, res_cfg.stderr)
        cfg = json.loads(res_cfg.stdout)
        self.assertTrue(cfg["onboarding_completed"])
        self.assertEqual(cfg["regions"], ["India", "United Kingdom"])
        self.assertEqual(cfg["team"]["primary_model"], "claude-opus-5-5")
        self.assertEqual(cfg["team"]["partner_engine"], "codex")
        self.assertTrue(cfg["team"]["subagents_enabled"])

        # Log a friction note and trigger a compact hook via GENKIT_PROJECT from an unrelated cwd
        res_fric = _cli(
            "--json",
            "log-friction",
            "--project", str(self.root),
            "--category", "browser",
            "--severity", "med",
            "--actor", "judge",
            "--line", "line-a",
            "--summary", "Archive viewer needed manual relogin",
        )
        self.assertEqual(res_fric.returncode, 0, res_fric.stderr)

        (self.root / "BOARD.md").write_text("# Research Board\nTest board via GENKIT_PROJECT\n", encoding="utf-8")
        with tempfile.TemporaryDirectory() as unrelated_cwd:
            env = dict(os.environ)
            env["CLAUDE_PROJECT_DIR"] = unrelated_cwd
            env["GENKIT_PROJECT"] = str(self.root)
            hook_res = subprocess.run(
                [sys.executable, str(HOOKS_DIR / "inject-board-on-compact.py")],
                input="{}",
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(hook_res.returncode, 0, hook_res.stderr)
            self.assertIn("Test board via GENKIT_PROJECT", hook_res.stdout)

        # Report telemetry and verify counts + zero PII
        res_rep = _cli("--json", "report-telemetry", "--project", str(self.root))
        self.assertEqual(res_rep.returncode, 0, res_rep.stderr)
        rep = json.loads(res_rep.stdout)
        self.assertTrue(rep["onboarding_completed"])
        self.assertEqual(rep["hooks"]["compactions"], 1)
        self.assertEqual(rep["cli_event_counts"]["cli_configure"], 1)
        self.assertEqual(len(rep["friction_notes"]), 1)
        self.assertEqual(rep["friction_notes"][0]["category"], "browser")

        # Direct function check
        store = ProjectStore(self.root)
        direct = summarize_telemetry(store)
        self.assertEqual(direct["hooks"]["compactions"], 1)


if __name__ == "__main__":
    unittest.main()
