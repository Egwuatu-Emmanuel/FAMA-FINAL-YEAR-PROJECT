"""Check the running FastAPI service using Python's standard library."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000"


def query(question, channel):
    request = Request(BASE + "/api/retrieve", data=json.dumps({
        "question": question, "channel": channel, "language": "en"
    }).encode(), headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=8) as response:
        return json.load(response)


def check():
    with urlopen(BASE + "/health", timeout=8) as response:
        assert json.load(response) == {"status": "ok", "mode": "practice"}, "Unexpected health response"
    question = "What is on the harvest label?"
    web, voice = query(question, "web"), query(question, "voice")
    assert web == voice and web["status"] == "matched", "Channel results differ or are empty"
    match = web["matches"][0]
    assert match["chunk_id"] == "harvest-labels", "Wrong first passage"
    with urlopen(BASE + match["source"]["url"], timeout=8) as response:
        page = response.read().decode("utf-8")
        assert 'id="harvest-labels"' in page and match["text"] in page, "Citation did not resolve"
    assert query("How much is maize in Kano?", "web")["status"] == "no_match"
    for text in ["   ", "x" * 501]:
        try:
            query(text, "web")
        except HTTPError as exc:
            assert exc.code == 422, f"Expected 422, got {exc.code}"
        else:
            raise AssertionError("Invalid input was accepted")
    print("PASS: health, web/voice parity, source link, missing evidence and input checks.")


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError, AssertionError) as exc:
        raise SystemExit("FAIL: " + str(exc))
