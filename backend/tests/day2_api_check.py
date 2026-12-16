"""Check the review endpoints on a running FAMA server."""
import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

QUESTION = "What colour does the maize silk turn when fresh maize is ready to harvest?"


def query(base, text, channel="web"):
    payload = json.dumps({"question": text, "channel": channel, "language": "en"}).encode()
    request = Request(base + "/api/day2/retrieve", data=payload,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def expect_error(code, *args):
    try:
        query(*args)
    except HTTPError as error:
        assert error.code == code, f"Expected {code}, received {error.code}"
    else:
        raise AssertionError(f"Expected HTTP {code}")


def check(base, missing):
    expect_error(422, base, "  ")
    expect_error(422, base, "")
    expect_error(422, base, "x" * 501)
    expect_error(422, base, QUESTION, "email")
    if missing:
        expect_error(503, base, QUESTION)
        print("PASS - invalid requests return 422 and unavailable guide returns 503.")
        return
    web = query(base, QUESTION)
    assert web == query(base, QUESTION, "voice"), "Channels disagree"
    assert web["mode"] == "iita_review" and web["status"] == "matched"
    first = web["matches"][0]
    assert "silk has turned brown" in first["text"].lower()
    source = first["source"]
    assert source["printed_page"] == 14 and source["section"] == "Harvesting"
    assert source["url"] == f"/api/day2/guide.pdf#page={source['pdf_page']}"
    assert "local_pdf" not in source
    with urlopen(base + source["url"], timeout=10) as response:
        assert response.headers.get_content_type() == "application/pdf"
        assert response.read(5) == b"%PDF-"
    miss = query(base, "Where can I renew my passport?")
    assert miss["status"] == "no_match" and miss["matches"] == []
    print("PASS - both channels found printed page 14, PDF opened, no-match and validation passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--missing", action="store_true")
    args = parser.parse_args()
    try:
        check(args.api.rstrip("/"), args.missing)
    except (OSError, AssertionError, KeyError, IndexError, ValueError) as exc:
        raise SystemExit(f"FAIL - check the server, source import and API branch. {exc}")
