"""Check the crop boundary independently of the guide on disk."""
import unittest
from unittest.mock import patch

from backend.app.services.advisory import maize


class ScopeTests(unittest.TestCase):
    def test_blocked_before_ranking(self):
        cases = [
            ("When should I harvest rice for dry grain?", "unsupported_crop"),
            ("How should I harvest CASSAVA?", "unsupported_crop"),
            ("When should I harvest cucumbers for dry grain?", "unsupported_crop"),
            ("Compare maize and sorghum harvests.", "unsupported_crop"),
            ("What price is maize in Kano?", "price_lookup_outside_guide"),
            ("How much does maize sell for in Abuja?", "price_lookup_outside_guide"),
        ]
        for question, reason in cases:
            with self.subTest(question=question):
                with patch.object(maize, "load_index", return_value={"source": {}}):
                    result = maize.retrieve(question)
                self.assertEqual(result["status"], "no_match")
                self.assertEqual(result["reason"], reason)
                self.assertEqual(result["matches"], [])

    def test_word_boundaries(self):
        self.assertIsNone(maize.outside_scope("Is maize silk brown?"))
        self.assertIsNone(maize.outside_scope("What is the rainfall requirement?"))
        self.assertIsNone(maize.outside_scope("Does maize grow in a greenhouse?"))

    def test_supported_question_still_ranks(self):
        sample = {"source": dict(source_id="sample", version="1", title="Test",
                                  publisher="FAMA", review_status="pending"),
                  "passages": [dict(text="Maize silk has turned brown.", id="one",
                                    section="Harvesting", printed_page=14, pdf_page=21)]}
        with patch.object(maize, "load_index", return_value=sample):
            result = maize.retrieve("When does maize silk turn brown?")
        self.assertEqual(result["matches"][0]["chunk_id"], "one")

    def test_phrase_order_and_definition(self):
        q = "Which garden tools fit?"
        direct = maize.phrase_bonus(q, "Garden tools include hoes.")
        adjacent = maize.phrase_bonus(q, "Consider these garden tools.")
        separated = maize.phrase_bonus(q, "Tools for a small garden.")
        self.assertGreater(direct, adjacent)
        self.assertGreater(adjacent, separated)
