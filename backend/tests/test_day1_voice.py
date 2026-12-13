import unittest
from backend.app.services.voice.day1 import confirmed_turn


class ConfirmationTests(unittest.TestCase):
    def turn(self, answers):
        calls = []
        def search(question):
            calls.append(question)
            return {"matches": []}
        confirmed_turn(lambda _: next(answers), lambda _: None, search)
        return calls

    def test_correction_reaches_search_once(self):
        answers = iter(["Where is the rice label?", "no", "What is on the harvest label?", "yes"])
        self.assertEqual(self.turn(answers), ["What is on the harvest label?"])

    def test_rejected_call_can_end_without_search(self):
        self.assertEqual(self.turn(iter(["wrong words", "no", ""])), [])

    def test_overlong_transcript_is_retried(self):
        self.assertEqual(self.turn(iter(["x" * 501, ""])), [])


if __name__ == "__main__":
    unittest.main()
