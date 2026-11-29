import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genealogy_kit.adapters import install_claude_adapter, run_doctor
from genealogy_kit.importers import import_gedcom, import_scans
from genealogy_kit.markdown_export import export_people_md
from genealogy_kit.store import ProjectStore

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "adapters" / "claude-code" / "hooks"


def _cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "genealogy_kit", *args],
        capture_output=True,
        text=True,
        env=env,
    )


class V02FeaturesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = ProjectStore(self.root)
        self.store.init(title="V02 Test")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_update_hypothesis_keeps_verified_by_untouched(self) -> None:
        self.store.add_source({"id": "S0001", "title": "Demo Book"})
        self.store.add_entry({"id": "E-0001", "source_id": "S0001", "citation": {"leaf": "1"}})
        self.store.add_entry({"id": "E-0002", "source_id": "S0001", "citation": {"leaf": "2"}})
        self.store.add_hypothesis(
            {
                "id": "H-0001",
                "line": "line-a",
                "claim_kind": "identity",
                "question": "Q?",
                "statement": "S",
                "evidence_for": ["E-0001"],
                "found_by": "claude",
                "verified_by": "",
            }
        )
        res = _cli(
            "--json", "update-hypothesis", "--project", str(self.root),
            "--id", "H-0001", "--actor", "claude",
            "--add-evidence-for", "E-0002", "--add-search-ref", "SRCH-0001",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        h = json.loads(res.stdout)
        self.assertEqual(h["evidence_for"], ["E-0001", "E-0002"])
        self.assertEqual(h["search_refs"], ["SRCH-0001"])
        self.assertEqual(h["verified_by"], "")

    def test_board_update_repeatable_push_remove_and_clear(self) -> None:
        res = _cli(
            "--json", "board-update", "--project", str(self.root),
            "--line", "line-a", "--push-step", "Step A", "--push-step", "Step B", "--push-step", "Step C",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["ready_queue"], ["Step A", "Step B", "Step C"])

        res2 = _cli(
            "--json", "board-update", "--project", str(self.root),
            "--line", "line-a", "--remove-step", "step b",
        )
        self.assertEqual(json.loads(res2.stdout)["ready_queue"], ["Step A", "Step C"])

        res3 = _cli(
            "--json", "board-update", "--project", str(self.root),
            "--line", "line-a", "--clear-queue", "--push-step", "Fresh Step",
        )
        self.assertEqual(json.loads(res3.stdout)["ready_queue"], ["Fresh Step"])

    def test_people_md_renders_clean_dates_without_raw_gedcom_or_double_dash(self) -> None:
        self.store.add_person(
            {
                "id": "P0001",
                "names": {"given": "Ivan", "surname": "Petrov"},
                "living": False,
                "birth": {"date": {"raw": "@#DJULIAN@ 1 SEP 1883", "calendar": "julian", "kind": "exact", "value": "1883-09-01"}},
                "death": {"date": {"raw": "1941", "calendar": "gregorian", "kind": "exact", "value": "1941"}},
            }
        )
        md = export_people_md(self.store)
        self.assertNotIn("@#DJULIAN@", md)
        self.assertNotIn("— —", md)
        self.assertIn("1883-09-01 (julian)", md)

    def test_import_scans_handles_standalone_crops_and_links_people_media(self) -> None:
        scans = self.root / "sources" / "demo"
        scans.mkdir(parents=True)
        (scans / "1883-birth_demo_crop.jpg").write_bytes(b"crop-only")
        self.store.add_person(
            {
                "id": "P0001",
                "names": {"given": "Ivan"},
                "living": False,
                "media": [{"path": "sources/demo/1883-birth_demo_crop.jpg", "title": "Crop"}],
            }
        )
        stats = import_scans(self.store, self.root / "sources")
        self.assertEqual(stats["standalone_crops"], 1)
        self.assertEqual(stats["linked_people_media"], 1)
        self.assertEqual(len(self.store.load_people()["P0001"]["source_entries"]), 1)

    def test_install_adapter_merges_safely_idempotently_and_doctor_passes(self) -> None:
        claude_dir = self.root / ".claude"
        claude_dir.mkdir()
        existing = {"permissions": {"allow": ["Read"]}, "enabledPlugins": {"keep@me": True}}
        (claude_dir / "settings.local.json").write_text(json.dumps(existing), encoding="utf-8")

        res1 = install_claude_adapter(self.store, claude_dir=claude_dir, kit_root=REPO_ROOT)
        self.assertEqual(len(res1["added_hooks"]), 3)
        self.assertEqual(len(res1["installed_agents"]), 3)

        # Second call must be idempotent and preserve existing keys
        res2 = install_claude_adapter(self.store, claude_dir=claude_dir, kit_root=REPO_ROOT)
        self.assertEqual(res2["added_hooks"], [])
        merged = json.loads((claude_dir / "settings.local.json").read_text(encoding="utf-8"))
        self.assertEqual(merged["permissions"], {"allow": ["Read"]})
        self.assertEqual(merged["enabledPlugins"], {"keep@me": True})

        # Doctor should report hooks & agents installed
        doc = run_doctor(self.store, claude_dir=claude_dir)
        by_name = {c["check"]: c for c in doc["checks"]}
        self.assertTrue(by_name["claude_hooks_installed"]["ok"])
        self.assertTrue(by_name["claude_agents_installed"]["ok"])

    def test_hook_dryrun_env_skips_telemetry_pollution(self) -> None:
        raw_img = self.root / "inbox" / "i1.jpg"
        raw_img.parent.mkdir(parents=True)
        raw_img.write_bytes(b"img")
        env = dict(os.environ)
        env["GENKIT_HOOK_DRYRUN"] = "1"
        res = subprocess.run(
            [sys.executable, str(HOOKS_DIR / "guard-orchestrator-images.py")],
            input=json.dumps({"tool_input": {"file_path": str(raw_img)}}),
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res.returncode, 2)
        self.assertFalse((self.root / ".genkit" / "telemetry.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
