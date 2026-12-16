import unittest
from unittest.mock import Mock

from backend.app.services.voice.day1 import confirmed_turn, describe_result


class GuideCalls(unittest.TestCase):
    def test_only_corrected_question_reaches_guide(self):
        read = Mock(side_effect=["rice", "no", "maize silk", "yes"])
        speak = Mock()
        search = Mock(return_value={"mode": "iita_review", "matches": [
            {"text": "Example passage.", "source": {"section": "Harvesting", "printed_page": 14}}
        ]})
        confirmed_turn(read, speak, search)
        search.assert_called_once_with("maize silk")
        last = speak.call_args.args[0]
        self.assertIn("Harvesting", last)
        self.assertIn("printed page 14", last)

    def test_cancel_after_rejection(self):
        search = Mock()
        confirmed_turn(Mock(side_effect=["wrong", "no", ""]), Mock(), search)
        search.assert_not_called()

    def test_empty_guide_result(self):
        message = describe_result({"mode": "iita_review", "matches": []})
        self.assertIn("maize guide", message)
        self.assertNotIn("page", message)

    def test_confirmation_with_spaces(self):
        search = Mock(return_value={"mode": "iita_review", "matches": []})
        confirmed_turn(Mock(side_effect=["maize silk", " YES "]), Mock(), search)
        search.assert_called_once_with("maize silk")
        