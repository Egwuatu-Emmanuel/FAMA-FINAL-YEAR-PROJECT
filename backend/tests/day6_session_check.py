"""Replay a synthetic multi-turn call through a running FAMA server."""
from pathlib import Path
import argparse
import sys
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.app.services.voice.day1 import ask_api
from backend.app.services.voice.session import session


def main(base):
    row = "How far apart should I plant maize rows?"
    fruit = "What rainfall range is adequate for watermelon?"
    price = "How much is a bag of maize in Abuja today?"
    steps = ["wrong", "no", row, "yes", "again", "source", "another",
             fruit, "yes", "source", "next", price, "yes", "stop"]
    sent = []
    heard = []

    def find(q):
        sent.append(q)
        return ask_api(base, q, guide=True)

    session(Mock(side_effect=steps), heard.append, find)
    for line in heard:
        print(line)
    assert sent == [row, fruit, price], "Only confirmed questions should be sent"
    assert sum("printed page 10" in line for line in heard) == 3, "Check repeat and citation"
    assert any("maize only" in line for line in heard)
    assert any("no source" in line for line in heard)
    assert any("market prices" in line for line in heard)
    assert heard[-1] == "Call ended."
    print("PASS three confirmed searches and no stale citation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    main(parser.parse_args().api)
