import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genealogy_kit.store import ProjectStore

REPO_ROOT = Path(__file__).resolve().parent.parent


def _cli(*args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "genealogy_kit", *args],
        capture_output=True,
        text=True,
        env=env,
    )


class V02ReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = ProjectStore(self.root)
        self.store.init(title="V02 Release Test")
        self.store.add_source({"id": "S0001", "title": "City Directory 1930"})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_named_mention_parses_cleanly_and_positional_shift_is_rejected(self) -> None:
        r_ok = _cli(
            "--json", "add-entry", "--project", str(self.root),
            "--id", "E-0001", "--source-id", "S0001", "--kind", "directory",
            "--leaf", "p. 12", "--date", "1930",
            "--mention", "role=subject;name=Ivan Petrov;age=38;place=Main St, 12, apt 4;link_basis=address+phone",
            "--mention", "role=neighbor;name=Anna Sidorova;place=Main St, 14",
        )
        self.assertEqual(r_ok.returncode, 0, r_ok.stderr)
        entry = json.loads(r_ok.stdout)
        self.assertEqual(entry["mentions"][0]["role"], "subject")
        self.assertEqual(entry["mentions"][0]["age_reported"], "38")
        self.assertEqual(entry["mentions"][0]["place_as_written"], "Main St, 12, apt 4")
        self.assertEqual(entry["mentions"][0]["link_basis"], "address+phone")
        self.assertNotIn("age_reported", entry["mentions"][1])
        self.assertEqual(entry["mentions"][1]["place_as_written"], "Main St, 14")

        # Legacy positional format with shifted address in age slot must be rejected
        r_bad = _cli(
            "--json", "add-entry", "--project", str(self.root),
            "--id", "E-0002", "--source-id", "S0001", "--kind", "directory",
            "--leaf", "p. 13", "--date", "1930",
            "--mention", "subject|Ivan Petrov||Main St, 12, apt 4",
        )
        self.assertNotEqual(r_bad.returncode, 0)
        self.assertIn("Suspicious age_reported", r_bad.stderr)

    def test_log_search_returns_rotation_required_with_hard_cap(self) -> None:
        self.store.save_board(
            {
                "version": 1,
                "timebox_minutes": 60,
                "lines": [
                    {
                        "id": "line-a",
                        "name": "Line A",
                        "status": "active",
                        "priority": "normal",
                        "owner": "claude",
                        "current_block_minutes": 80,
                        "total_minutes": 80,
                        "ready_queue": ["More A"],
                    },
                    {
                        "id": "line-b",
                        "name": "Line B",
                        "status": "active",
                        "priority": "high",
                        "owner": "claude",
                        "current_block_minutes": 10,
                        "total_minutes": 10,
                        "ready_queue": ["Start B"],
                    },
                ],
            }
        )
        res = _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "claude", "--line", "line-a", "--question", "Q",
            "--mode", "manual_eyes", "--outcome", "empty", "--covered-range", "1-10",
            "--minutes", "15",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = json.loads(res.stdout)
        self.assertTrue(payload["over_timebox"])
        self.assertEqual(payload["rotation_required"]["switch_to"], "line-b")
        self.assertEqual(payload["rotation_required"]["next_step"], "Start B")
        self.assertEqual(payload["rotation_required"]["hard_cap_minutes"], 90)
        self.assertTrue(payload["rotation_required"]["hard_cap_exceeded"])

    def test_report_telemetry_separates_wall_clock_effort_and_hypothesis_churn(self) -> None:
        tpath = self.root / ".genkit" / "telemetry.jsonl"
        tpath.parent.mkdir(parents=True, exist_ok=True)
        tpath.write_text(
            "\n".join(
                [
                    json.dumps({"ts": "2026-11-30T10:00:00Z", "event": "cli_add_hypothesis", "ok": True, "meta": {}}),
                    json.dumps({"ts": "2026-11-30T10:15:00Z", "event": "cli_add_hypothesis", "ok": True, "meta": {}}),
                    json.dumps({"ts": "2026-11-30T10:30:00Z", "event": "cli_verify_hypothesis", "ok": True, "meta": {"decision": "accepted"}}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        spath = self.root / "data" / "searches.jsonl"
        spath.write_text(
            "\n".join(
                [
                    json.dumps({"id": "SRCH-0001", "timestamp": "2026-11-30T10:05:00Z", "actor": "claude", "line": "l1", "question": "q1", "mode": "manual_eyes", "outcome": "empty", "covered_range": "1-5", "minutes": 20}),
                    json.dumps({"id": "SRCH-0002", "timestamp": "2026-11-30T10:25:00Z", "actor": "codex", "line": "l2", "question": "q2", "mode": "catalog_only", "outcome": "matches", "covered_range": "1-10", "minutes": 30}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        res = _cli("--json", "report-telemetry", "--project", str(self.root))
        self.assertEqual(res.returncode, 0, res.stderr)
        rep = json.loads(res.stdout)
        self.assertEqual(rep["timing"]["wall_clock_minutes"], 30.0)
        self.assertEqual(rep["timing"]["logged_effort_minutes_total"], 50)
        self.assertEqual(rep["timing"]["logged_effort_by_actor"], {"claude": 20, "codex": 30})
        self.assertEqual(rep["timing"]["empty_search_minutes_share"], 0.4)
        self.assertEqual(rep["hypotheses"]["sprint_opened"], 2)
        self.assertEqual(rep["hypotheses"]["sprint_closed"], 1)

    def test_update_entry_appends_blind_transcript_verified_by_mentions_and_files(self) -> None:
        r_add = _cli(
            "--json", "add-entry", "--project", str(self.root),
            "--id", "E-0010", "--source-id", "S0001", "--kind", "census",
            "--leaf", "l. 12", "--image", "12", "--date", "1842",
            "--transcript", "Initial reading: head of household Ivan",
            "--mention", "role=subject;name=Ivan;age=40",
            "--actor", "judge",
        )
        self.assertEqual(r_add.returncode, 0, r_add.stderr)

        r_upd = _cli(
            "--json", "update-entry", "--project", str(self.root),
            "--id", "E-0010",
            "--append-transcript", "Blind partner reading: Ivan Sokolov / Sokolin [?]",
            "--verified-by", "partner-blind",
            "--add-mention", "role=lodger;name=Stepan Morozov;age=34;place=Sampleton",
            "--add-file", "sources/1842_crop.jpg|crop",
            "--add-file", "sources/1842_crop.jpg|crop",
            "--append-note", "Surname ending ambiguous between Sokolov and Sokolin",
            "--actor", "judge",
        )
        self.assertEqual(r_upd.returncode, 0, r_upd.stderr)
        upd = json.loads(r_upd.stdout)
        self.assertIn("Initial reading: head of household Ivan", upd["transcript"])
        self.assertIn("Blind partner reading: Ivan Sokolov / Sokolin [?]", upd["transcript"])
        self.assertEqual(upd["verified_by"], "partner-blind")
        self.assertEqual(len(upd["mentions"]), 2)
        self.assertEqual(upd["mentions"][1]["id"], "M2")
        self.assertEqual(upd["mentions"][1]["role"], "lodger")
        self.assertEqual(upd["mentions"][1]["age_reported"], "34")
        self.assertEqual(upd["files"], [{"path": "sources/1842_crop.jpg", "role": "crop"}])
        self.assertIn("Surname ending ambiguous", upd["notes"])
        self.assertTrue(upd.get("updated_at"))

    def test_log_search_auto_advances_rotation_cycle_and_next_reset_cycle(self) -> None:
        self.store.save_board(
            {
                "version": 1,
                "timebox_minutes": 60,
                "lines": [
                    {
                        "id": "line-a",
                        "name": "Line A",
                        "status": "active",
                        "priority": "normal",
                        "owner": "claude",
                        "current_block_minutes": 50,
                        "total_minutes": 50,
                        "ready_queue": ["Step A2"],
                        "last_meaningful_at": "2026-11-30T11:00:00Z",
                    },
                    {
                        "id": "line-b",
                        "name": "Line B",
                        "status": "active",
                        "priority": "high",
                        "owner": "claude",
                        "current_block_minutes": 65,
                        "total_minutes": 65,
                        "ready_queue": ["Step B2"],
                        "last_meaningful_at": "2026-11-30T10:00:00Z",
                    },
                    {
                        "id": "line-offline",
                        "name": "Line Offline",
                        "status": "blocked",
                        "priority": "normal",
                        "owner": "claude",
                        "current_block_minutes": 0,
                        "total_minutes": 20,
                        "ready_queue": [],
                        "blocker": "Waiting for archive reply",
                    },
                ],
            }
        )
        res = _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "claude", "--line", "line-a", "--question", "Q",
            "--mode", "manual_eyes", "--outcome", "matches", "--covered-range", "1-10",
            "--minutes", "15",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        payload = json.loads(res.stdout)
        self.assertTrue(payload["over_timebox"])
        self.assertIn("cycle_advanced", payload)
        self.assertEqual(payload["cycle_advanced"]["rotation_cycle"], 2)
        self.assertEqual(set(payload["cycle_advanced"]["reset_lines"]), {"line-a", "line-b"})
        self.assertEqual(payload["cycle_advanced"]["recommended"], "line-b")
        self.assertFalse(payload["rotation_required"]["hard_cap_exceeded"])
        self.assertTrue(payload["rotation_required"]["cycle_advanced"])

        board = self.store.load_board()
        by_id = {ln["id"]: ln for ln in board["lines"]}
        self.assertEqual(board["rotation_cycle"], 2)
        self.assertEqual(by_id["line-a"]["current_block_minutes"], 0)
        self.assertEqual(by_id["line-a"]["total_minutes"], 65)
        self.assertEqual(by_id["line-b"]["current_block_minutes"], 0)
        self.assertEqual(by_id["line-b"]["total_minutes"], 65)
        self.assertEqual(by_id["line-offline"]["status"], "blocked")

        # Manual --reset-cycle advances to cycle 3
        r_next = _cli("--json", "next", "--project", str(self.root), "--reset-cycle")
        self.assertEqual(r_next.returncode, 0, r_next.stderr)
        nxt = json.loads(r_next.stdout)
        self.assertEqual(nxt["rotation_cycle"], 3)
        self.assertEqual(nxt["cycle_reset"]["rotation_cycle"], 3)

    def test_add_event_routes_vital_events_to_top_level_and_sets_living_false(self) -> None:
        self.store.add_person({"id": "P0001", "names": {"given": "Alexey", "surname": "Orlov"}, "living": "unknown"})
        self.store.add_entry(
            {
                "id": "E-0020",
                "source_id": "S0001",
                "kind": "certificate",
                "citation": {"leaf": "p. 1"},
                "date": {"raw": "1925-07-01", "calendar": "gregorian", "kind": "exact", "value": "1925-07-01"},
            }
        )
        # Death recorded via add-event must populate top-level person.death and set living=False without duplicating in events[]
        r_death = _cli(
            "--json", "add-event", "--project", str(self.root),
            "--person", "P0001", "--type", "death", "--gedcom-tag", "DEAT",
            "--value", "Died while employed at textile mill",
            "--date", "1918-04-12", "--place", "Sampletown", "--entry", "E-0020",
        )
        self.assertEqual(r_death.returncode, 0, r_death.stderr)

        r_burial = _cli(
            "--json", "add-event", "--project", str(self.root),
            "--person", "P0001", "--category", "burial",
            "--value", "North Cemetery, plot 5", "--place", "Sampletown", "--entry", "E-0020",
        )
        self.assertEqual(r_burial.returncode, 0, r_burial.stderr)

        p = self.store.load_people()["P0001"]
        self.assertIs(p["living"], False)
        self.assertEqual(p["death"]["date"]["value"], "1918-04-12")
        self.assertEqual(p["death"]["place"], "Sampletown")
        self.assertEqual(p["death"]["value"], "Died while employed at textile mill")
        self.assertEqual(p["death"]["source_entries"], ["E-0020"])
        self.assertEqual(p["burial"]["place"], "Sampletown")
        self.assertEqual(p["burial"]["value"], "North Cemetery, plot 5")
        self.assertEqual(p["events"], [])
        self.assertIn("E-0020", p["source_entries"])

        # Build outputs and verify year span & single DEAT tag
        r_build = _cli("--json", "build", "--project", str(self.root), "--strict")
        self.assertEqual(r_build.returncode, 0, r_build.stderr)
        html = (self.root / "tree.html").read_text(encoding="utf-8")
        ged = (self.root / "tree.ged").read_text(encoding="utf-8")
        md = (self.root / "people.md").read_text(encoding="utf-8")
        self.assertIn("? – 1918", html)
        self.assertIn("1918-04-12", md)
        self.assertIn("**Death:**", md)
        self.assertEqual(ged.count("1 DEAT"), 1)
        self.assertEqual(ged.count("1 BURI"), 1)

    def test_add_person_entry_citation_and_validate_warns_misplaced_vital_event(self) -> None:
        self.store.add_entry(
            {
                "id": "E-0021",
                "source_id": "S0001",
                "kind": "vital",
                "citation": {"leaf": "p. 2"},
                "date": {"raw": "1890-05-01", "calendar": "gregorian", "kind": "exact", "value": "1890-05-01"},
            }
        )
        r_add = _cli(
            "--json", "add-person", "--project", str(self.root),
            "--id", "P0002", "--given", "Maria", "--surname", "Kuznetsova",
            "--birth-date", "1890-05-01", "--birth-place", "Sampletown",
            "--entry", "E-0021",
        )
        self.assertEqual(r_add.returncode, 0, r_add.stderr)
        p = json.loads(r_add.stdout)
        self.assertEqual(p["birth"]["source_entries"], ["E-0021"])
        self.assertIn("E-0021", p["source_entries"])

        # Simulate legacy misplaced DEAT inside events[] -> validate must emit VITAL_EVENT_IN_EVENTS warning
        people = self.store.load_people()
        people["P0002"]["events"].append(
            {"type": "death", "gedcom_tag": "DEAT", "date": {"value": "1955"}, "source_entries": ["E-0021"]}
        )
        self.store.save_people(people)
        r_val = _cli("--json", "validate", "--project", str(self.root))
        self.assertEqual(r_val.returncode, 0, r_val.stderr)
        val = json.loads(r_val.stdout)
        codes = [i["code"] for i in val["issues"]]
        self.assertIn("VITAL_EVENT_IN_EVENTS", codes)

    def test_add_entry_rejects_string_files_and_validate_reports_invalid_media_entry(self) -> None:
        bad_json = self.root / "bad_entry.json"
        bad_json.write_text(
            json.dumps(
                {
                    "id": "E-0030",
                    "source_id": "S0001",
                    "kind": "vital",
                    "citation": {"leaf": "p. 10"},
                    "files": ["sources/scan1.jpg"],
                }
            ),
            encoding="utf-8",
        )
        r_bad = _cli("--json", "add-entry", "--project", str(self.root), "--from-json", str(bad_json))
        self.assertNotEqual(r_bad.returncode, 0)
        self.assertIn("files[0]", r_bad.stderr)

        # Simulate legacy/manual entry JSON with bare string in files -> validate must report INVALID_MEDIA_ENTRY cleanly
        (self.root / "data" / "entries" / "E-0031.json").write_text(
            json.dumps(
                {
                    "id": "E-0031",
                    "source_id": "S0001",
                    "kind": "vital",
                    "citation": {"leaf": "p. 11"},
                    "files": ["sources/legacy.jpg"],
                    "mentions": [],
                }
            ),
            encoding="utf-8",
        )
        r_val = _cli("--json", "validate", "--project", str(self.root))
        self.assertNotEqual(r_val.returncode, 0)
        val = json.loads(r_val.stdout)
        invalid = [i for i in val["issues"] if i["code"] == "INVALID_MEDIA_ENTRY"]
        self.assertEqual(len(invalid), 1)
        self.assertEqual(invalid[0]["target"], "E-0031.files[0]")

    def test_add_person_parses_date_qualifiers_and_crop_inherits_extension(self) -> None:
        r_p = _cli(
            "--json", "add-person", "--project", str(self.root),
            "--id", "P0010", "--given", "Nikolai", "--surname", "Volkov",
            "--birth-date", "ABT 1812",
            "--death-date", "BEF 1880",
            "--burial-date", "BET 1875 AND 1879",
        )
        self.assertEqual(r_p.returncode, 0, r_p.stderr)
        p = json.loads(r_p.stdout)
        self.assertEqual(p["birth"]["date"]["kind"], "estimated")
        self.assertEqual(p["birth"]["date"]["value"], "1812")
        self.assertEqual(p["death"]["date"]["kind"], "before")
        self.assertEqual(p["death"]["date"]["value"], "1880")
        self.assertEqual(p["burial"]["date"]["kind"], "range")
        self.assertEqual(p["burial"]["date"]["from"], "1875")
        self.assertEqual(p["burial"]["date"]["to"], "1879")

        # Unit test crop extension inheritance via monkeypatching subprocess.run
        from unittest.mock import patch
        from genealogy_kit import intake

        captured: list[list[str]] = []
        with patch("genealogy_kit.intake.shutil.which", return_value="/usr/bin/ffmpeg"), patch(
            "genealogy_kit.intake.subprocess.run", side_effect=lambda cmd, **kw: captured.append(cmd)
        ):
            out = intake.crop_entry(
                self.root / "frame.png",
                self.root / "out_crop",
                x=0.1, y=0.1, w=0.5, h=0.5,
            )
        self.assertEqual(out.suffix, ".png")
        self.assertTrue(captured and captured[0][-1].endswith(".png"))

    def test_v024_burial_confirms_death_and_surfaces_blind_spots_in_coverage_next_and_board(self) -> None:
        # P0020: living='unknown' but has attested burial -> must be treated as deceased & appear in blind spots!
        self.store.add_person(
            {
                "id": "P0020",
                "names": {"given": "Dmitry", "surname": "Karpov"},
                "living": "unknown",
                "burial": {"place": "North Cemetery (urn)"},
                "families_as_spouse": ["F0001"],
            }
        )
        # P0021: infant death (1880-1881) -> must NOT clutter under_researched_people
        self.store.add_person(
            {
                "id": "P0021",
                "names": {"given": "Infant", "surname": "Karpov"},
                "living": False,
                "birth": {"date": {"value": "1880"}},
                "death": {"date": {"value": "1881"}},
            }
        )
        # P0022: senior born 1924 with living='unknown' and no death/burial -> stays protected, flagged in unknown_living_review
        self.store.add_person(
            {
                "id": "P0022",
                "names": {"given": "Senior", "surname": "Karpov"},
                "living": "unknown",
                "birth": {"date": {"value": "1924"}},
            }
        )
        # P0023: well-researched deceased person (4 entries, 5 searches) -> must NOT appear in under_researched_people
        self.store.add_person(
            {
                "id": "P0023",
                "names": {"given": "WellStudied", "surname": "Karpov"},
                "living": False,
                "birth": {"date": {"value": "1890"}},
                "death": {"date": {"value": "1960"}},
                "burial": {"place": "City Cemetery"},
                "families_as_child": ["F0001"],
            }
        )
        for idx in range(1, 5):
            eid = f"E-010{idx}"
            self.store.add_entry({"id": eid, "source_id": "S0001", "kind": "vital", "citation": {"leaf": f"p. {idx}"}})
            self.store.add_event("P0023", {"category": "residence", "value": f"Addr {idx}", "date": {"value": str(1910 + idx)}, "source_entries": [eid]})
        for idx in range(5):
            self.store.append_search(
                {"actor": "claude", "line": "l1", "person_id": "P0023", "question": f"Q{idx}", "mode": "manual_eyes", "outcome": "matches", "covered_range": "1-5"}
            )

        r_cov = _cli("--json", "coverage", "--project", str(self.root))
        self.assertEqual(r_cov.returncode, 0, r_cov.stderr)
        cov = json.loads(r_cov.stdout)
        under_ids = [u["person_id"] for u in cov["under_researched_people"]]
        self.assertIn("P0020", under_ids)
        self.assertNotIn("P0021", under_ids)  # infant death skipped
        self.assertNotIn("P0022", under_ids)  # unknown without burial/death stays protected
        self.assertNotIn("P0023", under_ids)  # well-researched person skipped

        unk_ids = [u["person_id"] for u in cov["unknown_living_review"]]
        self.assertIn("P0022", unk_ids)
        self.assertNotIn("P0020", unk_ids)

        # genkit next also surfaces blind_spot_people & unknown_living_review
        r_nxt = _cli("--json", "next", "--project", str(self.root))
        self.assertEqual(r_nxt.returncode, 0, r_nxt.stderr)
        nxt = json.loads(r_nxt.stdout)
        self.assertIn("P0020", [u["person_id"] for u in nxt["blind_spot_people"]])
        self.assertIn("P0022", [u["person_id"] for u in nxt["unknown_living_review"]])

        # Private BOARD.md renders Blind Spots table, while --public build still protects P0022
        r_bld = _cli("--json", "build", "--project", str(self.root))
        self.assertEqual(r_bld.returncode, 0, r_bld.stderr)
        board_md = (self.root / "BOARD.md").read_text(encoding="utf-8")
        self.assertIn("Blind Spots — Under-Researched Deceased People", board_md)
        self.assertIn("P0020", board_md)
        self.assertIn("P0022", board_md)

        pub_dir = self.root / "pub"
        r_pub = _cli("--json", "build", "--project", str(self.root), "--public", "--out-dir", str(pub_dir))
        self.assertEqual(r_pub.returncode, 0, r_pub.stderr)
        pub_people = (pub_dir / "people.md").read_text(encoding="utf-8")
        self.assertIn("P0020 — Dmitry Karpov", pub_people)  # confirmed deceased via burial
        self.assertIn("P0022 — Living (Private)", pub_people)  # unknown senior remains strictly redacted

    def test_v025_partner_run_blind_anonymizes_image_filenames(self) -> None:
        brief = self.root / "team" / "tasks" / "T-0001.md"
        brief.parent.mkdir(parents=True, exist_ok=True)
        brief.write_text("Transcribe image_01 verbatim.\n", encoding="utf-8")
        crop = self.root / "sources" / "1814-marriage-suspected-petrova_crop.jpg"
        crop.parent.mkdir(parents=True, exist_ok=True)
        crop.write_bytes(b"\xff\xd8\xff\xd9")

        # Create a fake codex binary that records its CLI args and checks the temp image exists
        bin_dir = self.root / "fakebin"
        bin_dir.mkdir(parents=True, exist_ok=True)
        args_log = self.root / "codex_args.txt"
        fake_codex = bin_dir / "codex"
        fake_codex.write_text(
            "#!/bin/sh\n"
            f'printf "%s\\n" "$@" > "{args_log}"\n'
            'while [ "$#" -gt 0 ]; do\n'
            '  if [ "$1" = "-i" ]; then\n'
            '    test -f "$2" || exit 9\n'
            '    shift 2\n'
            '  elif [ "$1" = "-o" ]; then\n'
            '    printf "BLIND_OK\\n" > "$2"\n'
            '    shift 2\n'
            '  else\n'
            '    shift\n'
            '  fi\n'
            'done\n',
            encoding="utf-8",
        )
        fake_codex.chmod(0o755)

        env = dict(os.environ)
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
        out_md = self.root / "team" / "out" / "T-0001.md"
        res = subprocess.run(
            [
                "sh",
                str(REPO_ROOT / "adapters" / "generic" / "partner-run.sh"),
                "--workspace", str(self.root),
                "--brief", str(brief),
                "--out", str(out_md),
                "--engine", "codex",
                "--blind",
                "--image", str(crop),
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Blind image map: image_01.jpg <-", res.stderr)
        logged_args = args_log.read_text(encoding="utf-8")
        self.assertIn("image_01.jpg", logged_args)
        self.assertNotIn("suspected-petrova", logged_args)
        # Verify temp blind directory was cleaned up on exit
        blind_path = next(ln for ln in logged_args.splitlines() if ln.endswith("image_01.jpg"))
        self.assertFalse(Path(blind_path).parent.exists())


if __name__ == "__main__":
    unittest.main()
