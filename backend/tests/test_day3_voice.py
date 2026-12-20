import unittest
from unittest.mock import Mock

from backend.app.services.voice.day1 import confirmed_turn, describe_result


class VoiceReplies(unittest.TestCase):
    def test_crop_and_price(self):
        for reason, phrase in [("unsupported_crop", "maize only"),
                               ("price_lookup_outside_guide", "market prices")]:
            with self.subTest(reason=reason):
                reply = describe_result(dict(mode="iita_review", matches=[], reason=reason))
                self.assertIn(phrase, reply)
                self.assertNotIn("printed page", reply)

    def test_corrected_question_only(self):
        read = Mock(side_effect=["harvest rice", "no", "maize silk", " YES "])
        search = Mock(return_value=dict(mode="iita_review", matches=[]))
        confirmed_turn(read, Mock(), search)
        search.assert_called_once_with("maize silk")

    def test_silence_cancels(self):
        search = Mock()
        confirmed_turn(Mock(return_value=" "), Mock(), search)
        search.assert_not_called()
