import unittest

from backend.app.services.advisory.maize import load_index, retrieve


class MaizeTests(unittest.TestCase):
    def test_pages_and_unique_ids(self):
        rows = load_index()["passages"]
        self.assertEqual(set(range(1, 19)), {p["printed_page"] for p in rows})
        self.assertEqual(len(rows), len({p["id"] for p in rows}))

    def test_harvest_evidence(self):
        result = retrieve("What colour does the maize silk turn when fresh maize is ready to harvest?")
        first = result["matches"][0]
        self.assertIn("silk has turned brown", first["text"].casefold())
        self.assertEqual(first["source"]["printed_page"], 14)
        self.assertEqual(first["source"]["section"], "Harvesting")

    def test_outside_guide(self):
        self.assertEqual(retrieve("Where can I renew my passport?")["status"], "no_match")


    def test_my_paraphrase(self):
        result = retrieve("When does maize silk turn brown for fresh harvest?")
        self.assertEqual(result["matches"][0]["source"]["printed_page"], 14)
  