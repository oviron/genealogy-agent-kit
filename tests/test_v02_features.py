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

    def test_log_search_minutes_updates_board_timers(self) -> None:
        self.store.save_board(
            {
                "version": 1,
                "timebox_minutes": 90,
                "lines": [
                    {
                        "id": "line-a",
                        "name": "Line A",
                        "status": "active",
                        "priority": "high",
                        "owner": "claude",
                        "current_question": "Q",
                        "total_minutes": 10,
                        "current_block_minutes": 5,
                        "ready_queue": ["Step 1"],
                    }
                ],
            }
        )
        res = _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "claude", "--line", "line-a", "--question", "Check 1905",
            "--mode", "manual_eyes", "--outcome", "partial", "--covered-range", "1-10",
            "--minutes", "15",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        row = json.loads(res.stdout)
        self.assertEqual(row["minutes"], 15)
        board = self.store.load_board()
        line = board["lines"][0]
        self.assertEqual(line["total_minutes"], 25)
        self.assertEqual(line["current_block_minutes"], 20)
        self.assertTrue(line.get("last_meaningful_at"))

    def test_report_telemetry_since_filters_old_events_and_searches(self) -> None:
        tpath = self.root / ".genkit" / "telemetry.jsonl"
        tpath.parent.mkdir(parents=True, exist_ok=True)
        tpath.write_text(
            "\n".join(
                [
                    json.dumps({"ts": "2026-11-28T10:00:00Z", "event": "friction_note", "ok": False, "meta": {"category": "tool", "severity": "med", "summary": "Old sprint note"}}),
                    json.dumps({"ts": "2026-11-29T16:05:00Z", "event": "friction_note", "ok": True, "meta": {"category": "browser", "severity": "positive", "summary": "New sprint note"}}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        spath = self.root / "data" / "searches.jsonl"
        spath.write_text(
            "\n".join(
                [
                    json.dumps({"id": "SRCH-0001", "timestamp": "2026-11-28T10:01:00Z", "actor": "a", "line": "l1", "question": "old", "mode": "manual_eyes", "outcome": "empty", "covered_range": "1-2"}),
                    json.dumps({"id": "SRCH-0002", "timestamp": "2026-11-29T16:10:00Z", "actor": "a", "line": "l1", "question": "new", "mode": "manual_eyes", "outcome": "matches", "covered_range": "3-5"}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        res = _cli("--json", "report-telemetry", "--project", str(self.root), "--since", "2026-11-29T16:00:00Z")
        self.assertEqual(res.returncode, 0, res.stderr)
        rep = json.loads(res.stdout)
        self.assertEqual(rep["since"], "2026-11-29T16:00:00Z")
        self.assertEqual(rep["telemetry_events_total"], 1)
        self.assertEqual(len(rep["friction_notes"]), 1)
        self.assertEqual(rep["friction_notes"][0]["summary"], "New sprint note")
        self.assertEqual(rep["searches"]["total"], 1)
        self.assertEqual(rep["searches"]["by_outcome"], {"matches": 1})

    def test_board_update_repeatable_remove_step(self) -> None:
        _cli(
            "--json", "board-update", "--project", str(self.root),
            "--line", "line-a", "--push-step", "Alpha", "--push-step", "Beta", "--push-step", "Gamma", "--push-step", "Delta",
        )
        res = _cli(
            "--json", "board-update", "--project", str(self.root),
            "--line", "line-a", "--remove-step", "beta", "--remove-step", "delta",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["ready_queue"], ["Alpha", "Gamma"])

        res_idx = _cli(
            "--json", "board-update", "--project", str(self.root),
            "--line", "line-a", "--remove-step", "0", "--remove-step", "1",
        )
        self.assertEqual(res_idx.returncode, 0, res_idx.stderr)
        self.assertEqual(json.loads(res_idx.stdout)["ready_queue"], [])

    def test_update_hypothesis_remove_flags_and_log_search_over_timebox(self) -> None:
        self.store.add_hypothesis(
            {
                "id": "H-0001",
                "line": "line-a",
                "claim_kind": "identity",
                "question": "Q?",
                "statement": "S",
                "competing_explanations": ["Alt1", "Alt2"],
                "evidence_for": ["E-0001", "E-0002"],
                "evidence_against": ["E-0003"],
                "search_refs": ["SRCH-0001", "SRCH-0002"],
                "found_by": "claude",
                "verified_by": "",
            }
        )
        res = _cli(
            "--json", "update-hypothesis", "--project", str(self.root),
            "--id", "H-0001", "--actor", "claude",
            "--remove-search-ref", "SRCH-0001",
            "--remove-evidence-for", "E-0002",
            "--remove-evidence-against", "E-0003",
            "--remove-competing", "Alt1",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        h = json.loads(res.stdout)
        self.assertEqual(h["search_refs"], ["SRCH-0002"])
        self.assertEqual(h["evidence_for"], ["E-0001"])
        self.assertEqual(h["evidence_against"], [])
        self.assertEqual(h["competing_explanations"], ["Alt2"])
        self.assertEqual(h["verified_by"], "")

        self.store.save_board(
            {
                "version": 1,
                "timebox_minutes": 30,
                "lines": [
                    {
                        "id": "line-a",
                        "name": "Line A",
                        "status": "active",
                        "priority": "high",
                        "owner": "claude",
                        "current_block_minutes": 20,
                        "total_minutes": 20,
                        "ready_queue": ["Step 1"],
                    }
                ],
            }
        )
        res_s = _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "claude", "--line", "line-a", "--question", "Check",
            "--mode", "manual_eyes", "--outcome", "empty", "--covered-range", "1-5",
            "--minutes", "15",
        )
        self.assertEqual(res_s.returncode, 0, res_s.stderr)
        payload = json.loads(res_s.stdout)
        self.assertEqual(payload["line_block_minutes"], 35)
        self.assertTrue(payload["over_timebox"])


if __name__ == "__main__":
    unittest.main()
