import tempfile
import unittest
from pathlib import Path

from genealogy_kit.importers import import_gedcom, import_scans
from genealogy_kit.store import ProjectStore


SAMPLE_LEGACY_GED = """0 HEAD
1 SOUR LEGACY
1 GEDC
2 VERS 5.5.1
1 CHAR UTF-8
0 @S1@ SOUR
1 TITL Parish Book
2 CONC  1883
0 @I1@ INDI
1 NAME Alexey /Ivanov/
1 SEX M
1 BIRT
2 DATE @#DJULIAN@ 1 SEP 1883
2 PLAC Village Alpha
2 SOUR @S1@
3 PAGE leaf 10
1 DEAT
2 DATE 1945
1 FAMS @F1@
1 OBJE
2 FILE sources/ivanov/1883-alexey-birth.jpg
3 FORM jpg
2 TITL Birth entry
0 @I2@ INDI
1 NAME Maria /Ivanova/
2 _MARNM Ivanova
1 DEAT
2 NOTE Unconfirmed rumor only
1 SEX F
1 FAMC @F1@
0 @F1@ FAM
1 HUSB @I1@
1 CHIL @I2@
0 TRLR
"""


class ImportersTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = ProjectStore(self.root)
        self.store.init(title="Migrated Tree")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_import_gedcom_preserves_citations_conc_spaces_and_protects_unconfirmed_death(self) -> None:
        ged_file = self.root / "legacy.ged"
        ged_file.write_text(SAMPLE_LEGACY_GED, encoding="utf-8")
        stats = import_gedcom(self.store, ged_file)
        self.assertEqual(stats["people"], 2)
        self.assertEqual(stats["families"], 1)
        self.assertEqual(stats["sources"], 1)
        self.assertEqual(stats["entries"], 1)

        sources = self.store.load_sources()
        self.assertEqual(sources["S1"]["title"], "Parish Book 1883")

        people = self.store.load_people()
        self.assertEqual(people["I1"]["birth"]["date"]["calendar"], "julian")
        self.assertEqual(people["I1"]["birth"]["date"]["value"], "1883-09-01")
        self.assertFalse(people["I1"]["living"])
        self.assertFalse(people["I1"]["needs_source_citation"])
        # I2 has DEAT with only a NOTE (no Y/DATE/PLAC) -> must remain unknown (protected as living!)
        self.assertEqual(people["I2"]["living"], "unknown")

        # Re-importing without overwrite=True must refuse silent clobber
        with self.assertRaises(ValueError):
            import_gedcom(self.store, ged_file, overwrite=False)

    def test_import_scans_parses_filename_and_pairs_crops(self) -> None:
        scans = self.root / "sources" / "demo"
        scans.mkdir(parents=True)
        (scans / "1883-alexey-birth_gapo-39-18-5_fs7570621-i124.jpg").write_bytes(b"full")
        (scans / "1883-alexey-birth_gapo-39-18-5_fs7570621-i124_crop.jpg").write_bytes(b"crop")

        stats = import_scans(self.store, self.root / "sources")
        self.assertEqual(stats["sources"], 1)
        self.assertEqual(stats["entries"], 1)

        entries = self.store.load_entries()
        entry = next(iter(entries.values()))
        self.assertEqual(entry["citation"]["film_id"], "007570621")
        self.assertEqual(entry["citation"]["image"], 124)
        self.assertEqual(len(entry["files"]), 2)
        self.assertEqual({f["kind"] for f in entry["files"]}, {"original", "crop"})


if __name__ == "__main__":
    unittest.main()
