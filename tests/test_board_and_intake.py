import tempfile
import unittest
from pathlib import Path

from genealogy_kit.board import recommend_next, upsert_line
from genealogy_kit.intake import intake_frames
from genealogy_kit.store import ProjectStore


class BoardAndIntakeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ProjectStore(Path(self.tmp.name))
        self.store.init(title="Board Test")
        self.store.add_source({"id": "S0001", "title": "Demo Film"})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_anti_tunneling_strictly_rotates_away_from_over_timebox_line(self) -> None:
        upsert_line(
            self.store,
            "line-tunnel",
            name="Tunnel Line",
            status="active",
            priority="high",
            push_step="Read another 50 frames",
            add_minutes=90,
        )
        upsert_line(
            self.store,
            "line-fresh",
            name="Fresh Ready Line",
            status="active",
            priority="low",
            push_step="Open ready marriage film",
            add_minutes=0,
        )
        rec = recommend_next(self.store)
        self.assertEqual(rec["recommended"]["line_id"], "line-fresh")
        self.assertIn("line-tunnel", rec["lines_over_timebox"])

    def test_intake_detects_missing_frame_duplicates_collisions_and_exact_ranges(self) -> None:
        inbox = Path(self.tmp.name) / "inbox_batch"
        inbox.mkdir()
        (inbox / "i201.jpg").write_bytes(b"frame-201-bytes")
        (inbox / "i202.jpg").write_bytes(b"frame-202-dup")
        (inbox / "p202.jpg").write_bytes(b"frame-202-different-file-same-num")
        # frame 203 intentionally missing!
        (inbox / "i204.jpg").write_bytes(b"frame-202-dup")

        manifest = intake_frames(
            self.store,
            inbox,
            source_id="S0001",
            line="line-a",
            question="Check frames",
            make_strips=False,
        )
        self.assertEqual(manifest["present_frames"], [201, 202, 204])
        self.assertEqual(manifest["gaps"], [{"range": "203", "reason": "missing_file"}])
        self.assertIn("202", manifest["frame_number_collisions"])
        self.assertEqual(len(manifest["duplicates"]), 1)

        searches = self.store.load_searches()
        self.assertEqual(len(searches), 1)
        self.assertEqual(searches[0]["covered_range"], "201-202,204")
        self.assertEqual(searches[0]["outcome"], "partial")


if __name__ == "__main__":
    unittest.main()
