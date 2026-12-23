import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from backend.app.services.voice.session import session

GOOD = dict(mode="iita_review", matches=[dict(text="Sample sentence.", source=dict(
    publisher="IITA", version="2020", section="Harvesting", printed_page=14))])
MISS = dict(mode="iita_review", reason="unsupported_crop", matches=[])


def simulate(steps, replies, limit=5):
    talk = []
    search = Mock(side_effect=replies)
    session(Mock(side_effect=steps), talk.append, search, limit)
    return talk, [c.args[0] for c in search.call_args_list]


class Session(unittest.TestCase):
    def test_repeat_without_search(self):
        spoken, sent = simulate(["harvest", "yes", "again", "source", "stop"], [GOOD])
        self.assertEqual(sent, ["harvest"])
        self.assertEqual(sum("Sample sentence." in s for s in spoken), 2)
        self.assertIn("printed page 14", spoken[-2])

    def test_clear_old_source(self):
        spoken, sent = simulate(["maize", "yes", "another", "rice", "yes", "source", "stop"], [GOOD, MISS])
        self.assertEqual(sent, ["maize", "rice"])
        self.assertIn("no source", spoken[-2])
        self.assertNotIn("14", spoken[-2])

    def test_correction(self):
        spoken, sent = simulate(["rice", "no", "maize", "yes", "stop"], [GOOD])
        self.assertEqual(sent, ["maize"])

    def test_cancel(self):
        spoken, sent = simulate(["rice", "no", ""], [])
        self.assertEqual(sent, [])

    def test_timeout(self):
        spoken, sent = simulate(["maize", "yes"], [TimeoutError()])
        self.assertIn("cannot reach", spoken[-1])

    def test_no_guide(self):
        error = HTTPError("http://example.invalid", 503, "missing", {}, None)
        spoken, _ = simulate(["maize", "yes"], [error])
        self.assertIn("unavailable", spoken[-1])

    def test_limit(self):
        spoken, _ = simulate(["maize", "yes", "next"], [GOOD], 1)
        self.assertIn("limit", spoken[-1])
