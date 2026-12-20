"""Keyboard call simulator. Only confirmed text is sent to the shared API."""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def describe_result(result):
    if result.get("mode") != "iita_review":
        if not result["matches"]:
            return "The practice notebook has no matching passage."
        first = result["matches"][0]
        return first["text"] + " Source: " + first["source"]["section"]
    if not result["matches"]:
        if result.get("reason") == "unsupported_crop":
            return "This guide covers maize only. Please ask about maize."
        if result.get("reason") == "price_lookup_outside_guide":
            return "This guide has no live market prices. Please ask a farming question."
        return "I could not find that in the maize guide. Please ask another question."
    match = result["matches"][0]
    source = match["source"]
    return (f"Guide review. {match['text']} Source: IITA, {source['section']}, "
            f"printed page {source['printed_page']}.")


def confirmed_turn(read, speak, search):
    while True:
        transcript = read("Enter what the caller said (blank ends the call): ").strip()
        if not transcript:
            speak("Call ended.")
            return None
        if len(transcript) > 500:
            speak("Please repeat in 500 characters or fewer.")
            continue
        speak("I heard: " + transcript)
        if read("Is that correct? Type yes to send, or no to repeat: ").strip().lower() == "yes":
            result = search(transcript)
            speak(describe_result(result))
            return result
        speak("Please repeat or correct the question.")


def ask_api(base_url, question, guide=False):
    body = json.dumps({"question": question, "channel": "voice", "language": "en"}).encode()
    route = "/api/day2/retrieve" if guide else "/api/retrieve"
    request = Request(base_url.rstrip("/") + route, data=body,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:
        result = json.load(response)
    if guide and (not isinstance(result, dict) or result.get("mode") != "iita_review"
                  or not isinstance(result.get("matches"), list)):
        raise ValueError("Unexpected guide response")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--guide", action="store_true", help="Use the IITA review service")
    args = parser.parse_args()
    try:
        confirmed_turn(input, print, lambda q: ask_api(args.api, q, guide=args.guide))
    except HTTPError as exc:
        if args.guide and exc.code in (404, 405):
            raise SystemExit("Guide route missing. Check the API branch and restart the server.")
        if args.guide and exc.code == 503:
            raise SystemExit("Maize guide unavailable. Ask the host to check the PDF import.")
        raise SystemExit(f"Search request failed (HTTP {exc.code}). Check the API branch.")
    except (ValueError, KeyError, TypeError, IndexError):
        raise SystemExit("Unexpected search response. Check the API and try again.")
    except (URLError, TimeoutError) as exc:
        raise SystemExit("Could not complete the API request. Check /health and retry. " + str(exc))
