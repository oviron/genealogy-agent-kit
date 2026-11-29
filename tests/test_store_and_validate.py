import tempfile
import unittest
from pathlib import Path

from genealogy_kit.store import ProjectStore
from genealogy_kit.validate import is_living_or_unknown, validate_project


class StoreAndValidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ProjectStore(Path(self.tmp.name))
        self.store.init(title="Test Tree", submitter="Tester")
        self.store.add_source({"id": "S0001", "title": "Confession List 1790", "repository": "Demo Archive", "call_number": "F.19 D.373"})
        self.store.add_entry(
            {
                "id": "E-0001",
                "source_id": "S0001",
                "kind": "confession_list",
                "citation": {"image": 202, "leaf": "101"},
                "date": {"raw": "1790", "calendar": "julian", "kind": "exact", "value": "1790"},
                "transcript": "Sample household record",
            }
        )
        self.store.add_entry(
            {
                "id": "E-0002",
                "source_id": "S0001",
                "kind": "confession_list",
                "citation": {"image": 203, "leaf": "102"},
                "date": {"raw": "1790", "calendar": "julian", "kind": "exact", "value": "1790"},
                "transcript": "Contradicting household record on previously skipped frame 203",
            }
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_scenario_a_missing_frame_and_non_exhaustive_negative_rejected(self) -> None:
        srch = self.store.append_search(
            {
                "actor": "scan-reader-haiku",
                "line": "line-a",
                "question": "Is Village X in 1790 confession list?",
                "source_id": "S0001",
                "intended_range": "183-212",
                "covered_range": "183-202,204-212",
                "gaps": [{"range": "203", "reason": "missing_frame"}],
                "mode": "vision_reader",
                "outcome": "empty",
                "matched_entries": [],
            }
        )
        self.store.add_hypothesis(
            {
                "id": "H-0001",
                "line": "line-a",
                "claim_kind": "negative_search",
                "status": "accepted",
                "question": "Is Village X absent from 1790?",
                "statement": "Village X is absent from 1790.",
                "search_refs": [srch["id"]],
                "found_by": "judge",
                "verified_by": "partner",
                "decision_rationale": "",
            }
        )
        codes = {i.code for i in validate_project(self.store) if i.severity == "error"}
        self.assertIn("NEGATIVE_ONLY_NON_EXHAUSTIVE", codes)
        self.assertIn("UNADDRESSED_COVERAGE_GAP", codes)

    def test_intake_staged_cannot_close_negative_search(self) -> None:
        srch = self.store.append_search(
            {
                "actor": "fetcher",
                "line": "line-a",
                "question": "Stage frames",
                "source_id": "S0001",
                "covered_range": "1-10",
                "mode": "intake_staged",
                "outcome": "staged",
            }
        )
        self.store.add_hypothesis(
            {
                "id": "H-0005",
                "line": "line-a",
                "claim_kind": "negative_search",
                "status": "accepted",
                "question": "Absent?",
                "statement": "Absent",
                "search_refs": [srch["id"]],
                "found_by": "a",
                "verified_by": "b",
                "decision_rationale": "Checked.",
            }
        )
        codes = {i.code for i in validate_project(self.store) if i.severity == "error"}
        self.assertIn("NEGATIVE_ONLY_NON_EXHAUSTIVE", codes)

    def test_scenario_b_self_verified_identity_merge_rejected(self) -> None:
        self.store.add_hypothesis(
            {
                "id": "H-0002",
                "line": "line-a",
                "claim_kind": "identity",
                "status": "accepted",
                "question": "Is Candidate A same as Candidate B?",
                "statement": "A == B",
                "evidence_for": ["E-0001"],
                "found_by": "primary-agent",
                "verified_by": "primary-agent",
                "decision_rationale": "Same name",
            }
        )
        codes = {i.code for i in validate_project(self.store) if i.severity == "error"}
        self.assertIn("SELF_VERIFICATION", codes)

    def test_scenario_c_overturn_published_conclusion_requires_rationale_or_supersede(self) -> None:
        self.store.add_hypothesis(
            {
                "id": "H-0003",
                "line": "line-a",
                "claim_kind": "parentage",
                "status": "accepted",
                "question": "Parentage of X",
                "statement": "Y is father of X",
                "evidence_for": ["E-0001"],
                "evidence_against": ["E-0002"],
                "found_by": "agent-a",
                "verified_by": "agent-b",
                "decision_rationale": "",
            }
        )
        codes = {i.code for i in validate_project(self.store) if i.severity == "error"}
        self.assertIn("UNRESOLVED_CONTRADICTION", codes)

        hyps = self.store.load_hypotheses()
        hyps["H-0003"]["status"] = "superseded"
        hyps["H-0003"]["superseded_by"] = "H-0004"
        self.store.save_hypothesis(hyps["H-0003"])
        self.store.add_hypothesis(
            {
                "id": "H-0004",
                "line": "line-a",
                "claim_kind": "parentage",
                "status": "accepted",
                "question": "Parentage of X (revised after frame 203)",
                "statement": "Z is father of X",
                "evidence_for": ["E-0002"],
                "evidence_against": ["E-0001"],
                "found_by": "agent-b",
                "verified_by": "agent-a",
                "decision_rationale": "Frame 203 directly names Z; E-0001 belonged to homonym household.",
            }
        )
        errors = [i for i in validate_project(self.store) if i.severity == "error"]
        self.assertEqual(errors, [])

    def test_path_traversal_and_reserved_id_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_entry({"id": "../../evil", "source_id": "S0001", "citation": {"note": "x"}})
        with self.assertRaises(ValueError):
            self.store.add_person({"id": "SUBM1", "names": {"given": "Collision"}})

    def test_unconfirmed_death_note_keeps_person_protected_as_living(self) -> None:
        p = {"id": "P0001", "living": "unknown", "death": {"note": "Unconfirmed rumor"}}
        self.assertTrue(is_living_or_unknown(p))
        p_confirmed = {"id": "P0002", "living": "unknown", "death": {"date": {"raw": "1945", "value": "1945"}}}
        self.assertFalse(is_living_or_unknown(p_confirmed))

    def test_asymmetric_family_link_caught(self) -> None:
        self.store.add_person({"id": "P0001", "living": False, "death": {"confirmed": True}})
        self.store.save_families({"F0001": {"id": "F0001", "children": ["P0001"], "source_entries": []}})
        codes = {i.code for i in validate_project(self.store) if i.severity == "error"}
        self.assertIn("ASYMMETRIC_FAMILY_LINK", codes)


if __name__ == "__main__":
    unittest.main()
