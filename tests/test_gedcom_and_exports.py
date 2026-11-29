import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from genealogy_kit.gedcom_export import export_gedcom, format_gedcom_date, validate_gedcom_text
from genealogy_kit.html_export import export_html
from genealogy_kit.markdown_export import export_people_md, export_scans_readme_md, export_sources_md
from genealogy_kit.store import ProjectStore

REPO_ROOT = Path(__file__).resolve().parent.parent


class GedcomAndExportsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ProjectStore(Path(self.tmp.name))
        self.store.init(title="Export Test Family", submitter="Test Submitter", language="en")
        self.store.add_source(
            {
                "id": "S0001",
                "title": "Parish Register 1871",
                "repository": "Demo Archive",
                "call_number": "F.1 Op.2 D.3",
                "url": "https://example.org/s1",
            }
        )
        self.store.add_source(
            {
                "id": "S0002",
                "title": "Private Living Note Source",
                "repository": "Private",
                "notes": "Contains SecretLivingNote",
            }
        )
        self.store.add_entry(
            {
                "id": "E-0001",
                "source_id": "S0001",
                "kind": "birth",
                "citation": {"leaf": "14v", "image": 38, "entry_no": "10"},
                "date": {"raw": "18 April 1871", "calendar": "julian", "kind": "exact", "value": "1871-04-18"},
                "mentions": [{"id": "M1", "role": "child", "person_id": "P0003"}],
                "files": [{"path": "sources/old_birth.jpg", "kind": "original", "title": "Old birth scan"}],
            }
        )
        self.store.add_entry(
            {
                "id": "E-0002",
                "source_id": "S0002",
                "kind": "house_book",
                "citation": {"note": "Shared household"},
                "mentions": [
                    {"id": "M1", "role": "head", "person_id": "P0003"},
                    {"id": "M2", "role": "child", "person_id": "P0001"},
                ],
                "files": [{"path": "sources/shared_with_living.jpg", "kind": "original", "title": "SharedLivingScan"}],
            }
        )
        self.store.add_person(
            {
                "id": "P0001",
                "names": {"given": "LivingPerson", "surname": "SecretSurname"},
                "sex": "M",
                "living": True,
                "confidence": "user_reported",
                "birth": {"date": {"raw": "1991-05-01", "calendar": "gregorian", "kind": "exact", "value": "1991-05-01"}, "place": "Secret City"},
                "bio_notes": ["Private address 123 Main St"],
                "media": [{"path": "sources/private.jpg", "title": "Private scan"}],
                "families_as_child": ["F0001"],
            }
        )
        self.store.add_person(
            {
                "id": "P0002",
                "names": {"given": "UnknownStatus", "surname": "MaybeLiving"},
                "sex": "F",
                "living": "unknown",
                "confidence": "probable",
                "birth": {"date": {"raw": "1955", "calendar": "gregorian", "kind": "exact", "value": "1955"}},
            }
        )
        long_cyrillic = "Очень длинная биографическая заметка с кириллицей и тегом </script> " * 12
        self.store.add_person(
            {
                "id": "P0003",
                "names": {"given": "Ivan", "patronymic": "Petrovich", "surname": "OldAncestor"},
                "sex": "X",
                "living": False,
                "confidence": "fact",
                "birth": {
                    "date": {"raw": "18 April 1871", "calendar": "julian", "kind": "exact", "value": "1871-04-18"},
                    "place": "Novoe Selo",
                    "source_entries": ["E-0001"],
                },
                "death": {"date": {"raw": "1930", "calendar": "gregorian", "kind": "exact", "value": "1930"}},
                "bio_notes": [long_cyrillic],
                "source_entries": ["E-0001", "E-0002"],
                "media": [
                    {"path": "sources/old_birth.jpg", "title": "Old birth scan"},
                    {"path": "sources/shared_with_living.jpg", "title": "SharedLivingScan"},
                ],
                "families_as_spouse": ["F0001"],
            }
        )
        self.store.save_families(
            {
                "F0001": {
                    "id": "F0001",
                    "partner1": "P0003",
                    "children": ["P0001"],
                    "marriage": {"date": {"raw": "1989", "value": "1989"}, "place": "SecretMarriageTown"},
                    "source_entries": ["E-0002"],
                }
            }
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_gedcom_551_compliance_and_line_wrapping(self) -> None:
        ged = export_gedcom(self.store, public=False)
        self.assertEqual(validate_gedcom_text(ged), [])
        self.assertIn("1 LANG English", ged)
        self.assertIn("1 SEX U", ged)  # X mapped to U
        self.assertIn("1 SUBM @SUBM1@", ged)
        self.assertIn("0 @S0001@ SOUR", ged)
        self.assertIn("2 SOUR @S0001@", ged)
        self.assertIn("2 TITL Old birth scan", ged)  # level 2 TITL under inline OBJE
        self.assertIn("@#DJULIAN@ 18 APR 1871", ged)
        self.assertIn(" CONC ", ged)
        for line in ged.splitlines():
            self.assertLessEqual(len(line.encode("utf-8")), 255)
            if " CONC " in line:
                self.assertFalse(line.endswith(" "))

    def test_non_gregorian_calendar_never_fabricates_gregorian_month(self) -> None:
        hebrew = format_gedcom_date({"raw": "4 Tishrei 5784", "calendar": "hebrew", "kind": "exact", "value": "5784-01-04"})
        self.assertNotIn("JAN", hebrew or "")
        self.assertIn("hebrew", hebrew or "")

    def test_public_export_redacts_living_shared_evidence_and_omits_board_logs(self) -> None:
        ged_pub = export_gedcom(self.store, public=True)
        self.assertEqual(validate_gedcom_text(ged_pub), [])
        for leaked in (
            "SecretSurname", "Secret City", "123 Main St", "MaybeLiving",
            "sources/private.jpg", "SharedLivingScan", "SecretLivingNote", "SecretMarriageTown", "S0002",
        ):
            self.assertNotIn(leaked, ged_pub)
        self.assertIn("OldAncestor", ged_pub)

        html_pub = export_html(self.store, public=True)
        for leaked in ("SecretSurname", "Secret City", "123 Main St", "MaybeLiving", "SharedLivingScan"):
            self.assertNotIn(leaked, html_pub)
        m = re.search(r'<script id="tree-data" type="application/json">\s*(.*?)\s*</script>', html_pub, re.S)
        self.assertIsNotNone(m)
        payload = json.loads(m.group(1))
        self.assertNotIn("open_hypotheses", payload["stats"])
        self.assertNotIn("searches", payload["stats"])

        md_pub = export_people_md(self.store, public=True)
        self.assertNotIn("SecretSurname", md_pub)
        self.assertNotIn("SharedLivingScan", md_pub)
        self.assertIn("OldAncestor", md_pub)

        scans_pub = export_scans_readme_md(self.store, public=True)
        self.assertIn("old_birth.jpg", scans_pub)
        self.assertNotIn("shared_with_living.jpg", scans_pub)

        # CLI build --public must omit BOARD.md and sources.md from out-dir
        pub_dir = Path(self.tmp.name) / "pub_out"
        res = subprocess.run(
            [sys.executable, "-m", "genealogy_kit", "--json", "build", "--project", self.tmp.name, "--public", "--out-dir", str(pub_dir)],
            capture_output=True,
            text=True,
            env={"PYTHONPATH": str(REPO_ROOT / "src")},
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((pub_dir / "tree.ged").is_file())
        self.assertFalse((pub_dir / "BOARD.md").exists())
        self.assertFalse((pub_dir / "sources.md").exists())


if __name__ == "__main__":
    unittest.main()
