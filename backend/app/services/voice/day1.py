"""Keyboard call simulator. Only confirmed text is sent to the shared API."""
import argparse
import json
from urllib.error import URLError
from urllib.request import Request, urlopen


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
            if result["matches"]:
                first = result["matches"][0]
                speak(first["text"] + " Source: " + first["source"]["section"])
            else:
                speak("The practice notebook has no matching passage.")
            return result
        speak("Please repeat or correct the question.")


def ask_api(base_url, question):
    body = json.dumps({"question": question, "channel": "voice", "language": "en"}).encode()
    request = Request(base_url.rstrip("/") + "/api/retrieve", data=body,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        confirmed_turn(input, print, lambda q: ask_api(args.api, q))
    except (URLError, TimeoutError) as exc:
        raise SystemExit("Could not complete the API request. Check /health and retry. " + str(exc))
