"""Local keyboard simulator. It keeps the last reply in memory for this call only."""
import argparse
from urllib.error import HTTPError, URLError
from .day1 import ask_api, confirmed_turn


def citation(result):
    if not result or not result.get("matches"):
        return "There is no source to read for this question."
    src = result["matches"][0]["source"]
    if not src.get("publisher") or not src.get("version"):
        return "The full citation is unavailable. Please check the original guide."
    return (f"{src['publisher']}, {src['version']}. {src['section']}, "
            f"printed page {src['printed_page']}.")


def session(read, say, search, max_turns=5):
    """Each turn needs fresh confirmation. Never reuse a previous turn's source."""
    for number in range(1, max_turns + 1):
        replies = []

        def remember(message):
            replies.append(message)
            say(message)

        try:
            result = confirmed_turn(read, remember, search)
        except HTTPError as exc:
            say("The guide is unavailable." if exc.code == 503 else "The service could not process that question.")
            return
        except (URLError, TimeoutError, OSError):
            say("I cannot reach the guide. Please try again later.")
            return
        except (KeyError, IndexError, TypeError, ValueError):
            say("I could not read the response. Please try again later.")
            return
        if result is None:
            return
        last = replies[-1]
        while True:
            cmd = read("repeat/again, source, next/another or stop? ").strip().casefold()
            if cmd in {"", "stop"}:
                say("Call ended.")
                return
            if cmd in {"repeat", "again"}:
                say(last)
            elif cmd == "source":
                say(citation(result))
            elif cmd in {"next", "another"}:
                break
            else:
                say("Choose repeat, source, next or stop.")
    say("Turn limit reached. Call ended.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        session(input, print, lambda q: ask_api(args.api, q, guide=True))
    except (EOFError, KeyboardInterrupt):
        print("Call ended.")
