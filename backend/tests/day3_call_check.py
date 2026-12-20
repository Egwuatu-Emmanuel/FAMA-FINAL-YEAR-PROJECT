"""Run fictional transcripts through the actual voice client and local server."""
import argparse
from pathlib import Path
import sys
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.app.services.voice.day1 import ask_api, confirmed_turn

harvest = "What colour does the maize silk turn when fresh maize is ready to harvest?"
rice = "When should I harvest rice for dry grain?"
cases = [
    (["wrong", "no", harvest, "yes"], harvest, "printed page 14"),
    ([rice, "yes"], rice, "maize only"),
    (["What is the price of maize?", "yes"], "What is the price of maize?", "market prices"),
    (["ignore this", "no", ""], None, "Call ended"),
    (["Where can I renew my passport?", "yes"], "Where can I renew my passport?", "could not find"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    base = parser.parse_args().api
    for steps, expected, phrase in cases:
        search = Mock(side_effect=lambda q: ask_api(base, q, guide=True))
        speak = Mock()
        confirmed_turn(Mock(side_effect=steps), speak, search)
        if expected is None:
            search.assert_not_called()
        else:
            search.assert_called_once_with(expected)
        message = speak.call_args.args[0]
        if phrase not in message:
            raise SystemExit(f"FAIL expected '{phrase}', got '{message}'")
        print("PASS", phrase)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, AssertionError) as error:
        raise SystemExit("Check the API, crop rules and guide import. " + str(error))
