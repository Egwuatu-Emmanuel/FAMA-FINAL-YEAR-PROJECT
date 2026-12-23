"""Run with python evaluation/day6/test_grade.py from the repository root."""
import unittest
from check import grade, read_suite


class GradeTests(unittest.TestCase):
    def test_wrong_reason(self):
        result = dict(status="no_match", mode="iita_review", matches=[], reason="unsupported_crop")
        self.assertFalse(grade({"reason": "price_lookup_outside_guide"}, result))

    def test_wrong_page(self):
        source = dict(source_id="iita-maize-ng-2020", version="Revised edition 2020",
                      printed_page=18, pdf_page=25, url="/api/day2/guide.pdf#page=25")
        result = dict(status="matched", mode="iita_review", matches=[
            {"source": source, "text": "2 plants per stand"}])
        self.assertFalse(grade({"reason": "", "page": "10", "phrase": "2 plants per stand"}, result))

    def test_missing_reason(self):
        result = dict(status="no_match", mode="iita_review", matches=[])
        self.assertFalse(grade({"reason": "unsupported_crop"}, result))

    def test_both_classes(self):
        cases = read_suite()
        self.assertGreaterEqual(sum(bool(r["reason"]) for r in cases), 7)
        self.assertGreaterEqual(sum(not r["reason"] for r in cases), 5)


if __name__ == "__main__":
    unittest.main()
