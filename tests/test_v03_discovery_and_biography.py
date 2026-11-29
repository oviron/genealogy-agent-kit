import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genealogy_kit.gedcom_export import export_gedcom, validate_gedcom_text
from genealogy_kit.html_export import export_html
from genealogy_kit.markdown_export import export_people_md, export_sources_md
from genealogy_kit.store import ProjectStore
from genealogy_kit.validate import validate_project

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


class V03DiscoveryAndBiographyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = ProjectStore(self.root)
        # Country-agnostic workspace with NO regional packs attached
        self.store.init(title="Alderford Study", packs=[])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_country_agnostic_discovery_enrichment_fan_and_coverage_e2e(self) -> None:
        # 1. Seed deceased anchored person & active line
        r_p = _cli(
            "--json", "add-person", "--project", str(self.root),
            "--id", "P0001", "--given", "Thomas", "--surname", "Miller",
            "--sex", "M", "--living", "false", "--confidence", "fact",
            "--birth-date", "1880-03-14", "--birth-place", "Alderford",
            "--death-date", "1948-11-02", "--death-place", "Alderford",
        )
        self.assertEqual(r_p.returncode, 0, r_p.stderr)
        _cli("--json", "board-update", "--project", str(self.root), "--line", "alderford", "--name", "Alderford Line", "--status", "active")

        # 2. Discovery sweep registers a candidate source outside packs + logs discovery & a blocked catalog
        r_s = _cli(
            "--json", "add-source", "--project", str(self.root),
            "--id", "S0001", "--title", "Alderford Trade Directory 1912",
            "--repository", "Alderford Municipal Library", "--kind", "directory",
            "--status", "candidate", "--coverage-place", "Alderford",
            "--coverage-from", "1912", "--coverage-to", "1912",
            "--text-layer", "fulltext", "--discovered-via", "municipal_catalog",
            "--line", "alderford",
        )
        self.assertEqual(r_s.returncode, 0, r_s.stderr)

        r_disc = _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "scout", "--line", "alderford", "--purpose", "discovery",
            "--question", "Alderford directories & press 1900-1930",
            "--target-url", "https://alderford.example/catalog",
            "--mode", "catalog_only", "--outcome", "sources_found",
            "--found-source", "S0001", "--minutes", "15",
        )
        self.assertEqual(r_disc.returncode, 0, r_disc.stderr)

        _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "scout", "--line", "alderford", "--purpose", "discovery",
            "--question", "Guild archive portal",
            "--target-url", "https://guild.example/portal",
            "--mode", "catalog_only", "--outcome", "access_blocked", "--minutes", "5",
        )

        # Before searching S0001, coverage and validate flag it as unexploited candidate
        cov_before = json.loads(_cli("--json", "coverage", "--project", str(self.root), "--line", "alderford").stdout)
        self.assertEqual([c["id"] for c in cov_before["unexploited_candidate_sources"]], ["S0001"])
        self.assertEqual(cov_before["lines"][0]["blocked_passes"], 1)
        val_codes = {i.code for i in validate_project(self.store)}
        self.assertIn("CANDIDATE_SOURCE_UNSEARCHED", val_codes)

        # 3. Exploit S0001: merge-update status to in_use, extract 2 entries with a recurring FAN associate
        r_s_upd = _cli("--json", "add-source", "--project", str(self.root), "--id", "S0001", "--status", "in_use")
        self.assertEqual(r_s_upd.returncode, 0, r_s_upd.stderr)
        self.assertEqual(json.loads(r_s_upd.stdout)["title"], "Alderford Trade Directory 1912")

        r_e1 = _cli(
            "--json", "add-entry", "--project", str(self.root),
            "--id", "E-0001", "--source-id", "S0001", "--kind", "directory",
            "--leaf", "p. 44", "--date", "1912", "--transcript", "Miller, Thomas, clockmaker, 12 Bridge St",
            "--mention", "subject|Thomas Miller|P0001||12 Bridge St|name+address+city",
            "--mention", "neighbor|Arthur Vance|||14 Bridge St",
            "--actor", "judge",
        )
        self.assertEqual(r_e1.returncode, 0, r_e1.stderr)
        r_e2 = _cli(
            "--json", "add-entry", "--project", str(self.root),
            "--id", "E-0002", "--source-id", "S0001", "--kind", "press",
            "--leaf", "p. 3", "--date", "1928-06-10", "--transcript", "Clockmaker Thomas Miller honored; witness Arthur Vance",
            "--mention", "subject|Thomas Miller|P0001||Alderford|name+occupation+city",
            "--mention", "witness|Arthur Vance|||Alderford",
            "--actor", "judge",
        )
        self.assertEqual(r_e2.returncode, 0, r_e2.stderr)

        # 4. Add sourced biographical events (and verify idempotency on duplicate)
        for _ in range(2):
            r_ev1 = _cli(
                "--json", "add-event", "--project", str(self.root),
                "--person", "P0001", "--category", "occupation",
                "--value", "Master clockmaker", "--date", "1912", "--place", "Alderford",
                "--entry", "E-0001",
            )
            self.assertEqual(r_ev1.returncode, 0, r_ev1.stderr)
        r_ev2 = _cli(
            "--json", "add-event", "--project", str(self.root),
            "--person", "P0001", "--category", "press", "--type", "Newspaper Notice",
            "--value", "Guild exhibition mention", "--date", "1928-06-10", "--place", "Alderford",
            "--entry", "E-0002",
        )
        self.assertEqual(r_ev2.returncode, 0, r_ev2.stderr)

        # Duplicate add-event did not create two copies
        self.assertEqual(len(self.store.load_people()["P0001"]["events"]), 2)

        # Log an empty enrichment pass for education
        _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "scout", "--line", "alderford", "--purpose", "enrichment",
            "--person", "P0001", "--facet", "education",
            "--question", "Alderford technical school rolls 1894-1900",
            "--source-id", "S0001", "--covered-range", "1894-1900",
            "--mode", "catalog_only", "--outcome", "empty", "--minutes", "10",
        )

        # 5. Coverage report checks facets, timeline gaps (>=10y), and FAN co-mentions
        cov = json.loads(
            _cli("--json", "coverage", "--project", str(self.root), "--person", "P0001", "--fan", "--gap-years", "10").stdout
        )
        p_cov = cov["people"][0]
        self.assertEqual(p_cov["facet_matrix"]["occupation"], "attested")
        self.assertEqual(p_cov["facet_matrix"]["press"], "attested")
        self.assertEqual(p_cov["facet_matrix"]["associates"], "attested")
        self.assertEqual(p_cov["facet_matrix"]["education"], "searched_empty")
        self.assertEqual(p_cov["facet_matrix"]["residence"], "unsearched")
        # 1880->1912 (32y), 1912->1928 (16y), 1928->1948 (20y)
        self.assertEqual(len(p_cov["timeline_gaps"]), 3)
        # Recurring FAN associate Arthur Vance across E-0001 & E-0002
        self.assertEqual(len(cov["fan_recurring_associates"]), 1)
        self.assertEqual(cov["fan_recurring_associates"][0]["entries"], ["E-0001", "E-0002"])

        # 6. Exports render GEDCOM 5.5.1 attribute values, Markdown citations, and HTML timeline
        ged = export_gedcom(self.store, public=False)
        self.assertEqual(validate_gedcom_text(ged), [])
        self.assertIn("1 OCCU Master clockmaker", ged)
        self.assertIn("2 TYPE Newspaper Notice: Guild exhibition mention", ged)

        md = export_people_md(self.store, public=False)
        self.assertIn("Master clockmaker", md)
        self.assertIn("`E-0001`", md)
        self.assertIn("`E-0002`", md)

        s_md = export_sources_md(self.store)
        self.assertIn("| `S0001` | Alderford Trade Directory 1912 | directory | in_use |", s_md)

        html_doc = export_html(self.store, public=False)
        self.assertIn("Timeline &amp; Biography", html_doc)
        self.assertIn("Master clockmaker", html_doc)

    def test_merge_on_update_preserves_existing_person_fields(self) -> None:
        self.store.add_person(
            {
                "id": "P0001",
                "names": {"given": "Anna", "surname": "Keller"},
                "sex": "F",
                "living": False,
                "confidence": "fact",
                "events": [{"category": "occupation", "type": "occupation", "value": "Midwife", "source_entries": []}],
                "families_as_spouse": ["F0001"],
                "media": [{"path": "sources/a.jpg", "title": "Portrait"}],
            }
        )
        res = _cli(
            "--json", "add-person", "--project", str(self.root),
            "--id", "P0001", "--burial-date", "1939-05-10", "--burial-place", "Old Cemetery",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        p = json.loads(res.stdout)
        self.assertEqual(p["names"], {"given": "Anna", "surname": "Keller"})
        self.assertEqual(p["sex"], "F")
        self.assertEqual(len(p["events"]), 1)
        self.assertEqual(p["families_as_spouse"], ["F0001"])
        self.assertEqual(len(p["media"]), 1)
        self.assertEqual(p["burial"]["place"], "Old Cemetery")

    def test_public_export_redacts_event_notes_living_events_and_recent_unlinked_mentions(self) -> None:
        self.store.add_person({"id": "P0001", "names": {"given": "John", "surname": "Doe"}, "living": False, "confidence": "fact"})
        self.store.add_person({"id": "P0002", "names": {"given": "Living", "surname": "Child"}, "living": True, "confidence": "user_reported"})
        self.store.add_source({"id": "S0001", "title": "Archive"})
        self.store.add_entry({"id": "E-OLD", "source_id": "S0001", "citation": {"leaf": "1"}, "date": {"value": "1905"}, "mentions": [{"role": "subject", "name_as_written": "John Doe", "person_id": "P0001"}]})
        self.store.add_entry({"id": "E-LIV", "source_id": "S0001", "citation": {"leaf": "2"}, "date": {"value": "1940"}, "mentions": [{"role": "subject", "name_as_written": "John Doe", "person_id": "P0001"}, {"role": "child", "name_as_written": "Living Child", "person_id": "P0002"}]})
        self.store.add_entry({"id": "E-REC", "source_id": "S0001", "citation": {"leaf": "3"}, "date": {"value": "2015"}, "mentions": [{"role": "subject", "name_as_written": "John Doe", "person_id": "P0001"}, {"role": "informant", "name_as_written": "Third Party Living"}]})

        self.store.add_event("P0001", {"category": "occupation", "type": "occupation", "gedcom_tag": "OCCU", "value": "Baker", "date": {"value": "1905"}, "note": "PRIVATE_EVENT_NOTE", "source_entries": ["E-OLD"]})
        self.store.add_event("P0001", {"category": "residence", "type": "residence", "gedcom_tag": "RESI", "value": "SECRET_LIVING_ADDR", "date": {"value": "1940"}, "source_entries": ["E-LIV"]})
        self.store.add_event("P0001", {"category": "burial", "type": "memorial", "gedcom_tag": "EVEN", "value": "RECENT_UNLINKED_MEMORIAL", "date": {"value": "2015"}, "source_entries": ["E-REC"]})

        ged_pub = export_gedcom(self.store, public=True)
        md_pub = export_people_md(self.store, public=True)
        html_pub = export_html(self.store, public=True)

        for blob in (ged_pub, md_pub, html_pub):
            self.assertIn("Baker", blob)
            self.assertNotIn("PRIVATE_EVENT_NOTE", blob)
            self.assertNotIn("SECRET_LIVING_ADDR", blob)
            self.assertNotIn("RECENT_UNLINKED_MEMORIAL", blob)

    def test_validation_rejects_unsourced_fact_event_and_empty_sources_found(self) -> None:
        self.store.add_person({"id": "P0001", "names": {"given": "A"}, "living": False, "confidence": "fact"})
        r_bad_ev = _cli("--json", "add-event", "--project", str(self.root), "--person", "P0001", "--category", "occupation", "--value", "Clerk")
        self.assertNotEqual(r_bad_ev.returncode, 0)

        r_bad_disc = _cli(
            "--json", "log-search", "--project", str(self.root),
            "--actor", "scout", "--line", "l1", "--question", "Q",
            "--mode", "catalog_only", "--outcome", "sources_found",
        )
        self.assertNotEqual(r_bad_disc.returncode, 0)

        # Hand-written unsourced fact event is caught by validate_project
        people = self.store.load_people()
        people["P0001"]["events"].append({"category": "occupation", "value": "Clerk", "confidence": "fact", "source_entries": []})
        self.store.save_people(people)
        errs = [i for i in validate_project(self.store) if i.severity == "error"]
        self.assertTrue(any(e.code == "EVENT_WITHOUT_SOURCE" for e in errs))

    def test_crop_rejects_pixel_coordinates_with_clear_error(self) -> None:
        r = _cli(
            "crop", "--input", str(self.root / "in.jpg"), "--output", str(self.root / "out.jpg"),
            "--x", "400", "--y", "100", "--w", "500", "--h", "200",
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not pixels", r.stderr)


if __name__ == "__main__":
    unittest.main()
