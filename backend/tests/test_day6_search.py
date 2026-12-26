import unittest
from unittest.mock import patch
from backend.app.services.advisory import maize
from backend.app.services.advisory.windows import evidence_window


def row(i, page=10, section="Spacing and planting", text="Test sentence."):
    return dict(id=str(i), text=text, section=section, printed_page=page, pdf_page=page + 7)


class Scope(unittest.TestCase):
    def test_other_crops(self):
        for crop in ("watermelon", "sesame", "sunflower", "carrots", "pumpkins"):
            with self.subTest(crop=crop):
                self.assertEqual(maize.outside_scope("Rainfall for " + crop), "unsupported_crop")

    def test_price_or_quantity(self):
        for q in ["How much is a bag of maize in Abuja today?", "How much for a sack of maize?"]:
            self.assertEqual(maize.outside_scope(q), "price_lookup_outside_guide")
        self.assertIsNone(maize.outside_scope("How much water does maize need?"))

    def test_plant_distance(self):
        self.assertTrue(maize.spacing_intent("How far apart should I plant maize rows?"))
        self.assertFalse(maize.spacing_intent("How far apart are Lagos and Kano?"))
        self.assertTrue(maize.spacing_intent("What row distance should I use for maize?"))
    def test_numeric_evidence_first(self):
        meta = dict(source_id="x", version="1", publisher="Demo", title="Demo", review_status="pending")
        rows = [row(1, 18, "Summary", "Use correct spacing when sowing."),
                row(2, text="Plant spacing for the demonstration is 30 cm.")]
        with patch.object(maize, "load_index", return_value=dict(source=meta, passages=rows)):
            for q in ["How far apart should I plant maize rows?", "What spacing should I use between maize rows?"]:
                self.assertEqual(maize.retrieve(q)["matches"][0]["chunk_id"], "2")


class Windows(unittest.TestCase):
    def test_adjacent(self):
        rows = [row(i) for i in range(5)]
        self.assertEqual([r["id"] for r in evidence_window(rows, "2")["items"]], ["1", "2", "3"])

    def test_page_and_section(self):
        rows = [row(1, 9), row(2), row(3, section="Different")]
        self.assertEqual([r["id"] for r in evidence_window(rows, "2")["items"]], ["2"])

    def test_first_row(self):
        window = evidence_window([row(1), row(2), row(3)], "1")
        self.assertEqual([p["position"] for p in window["items"]], ["match", "after"])

    def test_unknown(self):
        with self.assertRaises(KeyError):
            evidence_window([row(1)], "missing")

    def test_duplicate(self):
        with self.assertRaises(maize.GuideUnavailable):
            evidence_window([row(1), row(1)], "1")
