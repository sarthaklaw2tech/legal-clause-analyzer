"""Run with: python -m unittest tests.test_measure_accuracy"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import measure_accuracy as m  # noqa: E402

with open(m.TEST_SET, newline="", encoding="utf-8") as file:
    ROWS = list(csv.DictReader(file))


class TestSetFile(unittest.TestCase):
    def test_rows_are_well_formed(self):
        self.assertEqual(len({r["id"] for r in ROWS}), len(ROWS))
        self.assertEqual(len({r["clause_text"] for r in ROWS}), len(ROWS))
        for r in ROWS:
            self.assertIn(r["area"], m.AREAS)
            self.assertIn(r["expected_status"], {"compliant", "non_compliant"})
            for act, section in m.accepted_citations(r):
                self.assertTrue(act and m.main_section(section), r["id"])

    def test_each_area_has_both_kinds(self):
        for area in m.AREAS:
            kinds = {r["expected_status"] for r in ROWS if r["area"] == area}
            self.assertEqual(kinds, {"compliant", "non_compliant"})


class Scoring(unittest.TestCase):
    def test_perfect_engine_scores_full_marks(self):
        by_text = {r["clause_text"]: r for r in ROWS}

        def perfect(text, facts=None):
            r = by_text[text]
            return {"status": r["expected_status"],
                    "findings": [{"act": r["act"], "section": r["section"]}]}
        s = m.summarise(m.evaluate(perfect, ROWS))
        self.assertEqual(s["correct"], len(ROWS))
        self.assertEqual(s["caught_and_cited"], s["problems"])
        self.assertEqual(s["false_alarms"], 0)

    def test_review_and_not_covered_are_not_correct(self):
        for status in ("needs_review", "not_covered"):
            s = m.summarise(m.evaluate(lambda text: {"status": status}, ROWS))
            self.assertEqual((s["correct"], s[status]), (0, len(ROWS)))

    def test_no_issue_found_means_compliant(self):
        s = m.summarise(m.evaluate(lambda text: {"status": "no_issue_found"}, ROWS))
        self.assertEqual(s["correct"], s["fine"])

    def test_citations(self):
        same = m.same_citation
        self.assertTrue(same(("The Indian Contract Act, 1872", "Section 27"), ("Contract Act", "27")))
        self.assertTrue(same(("Foreign Exchange Management Act, 1999", "8"), ("FEMA, 1999", "8")))
        self.assertFalse(same(("Income-tax Act, 1961", "393"), ("Income-tax Act, 2025", "393(1)")))
        self.assertFalse(same(("Commercial Courts Act, 2015", "12"), ("Commercial Courts Act, 2015", "12A")))

    def test_default_engine_runs_on_every_clause(self):
        results = m.evaluate(m.load_engine(m.DEFAULT_ENGINE), ROWS)
        self.assertEqual(len(results), len(ROWS))


if __name__ == "__main__":
    unittest.main()
