"""Check the review status and both retrieval channels on a running FAMA server."""
import argparse
import json
from urllib.error import HTTPError
from urllib.request import urlopen

from day2_api_check import check, query


def verify(base, missing=False, scope=False):
    try:
        with urlopen(base + "/api/day3/guide-status", timeout=10) as response:
            status = json.load(response)
    except HTTPError as exc:
        if not missing or exc.code != 503:
            raise
        check(base, True)
        print("PASS - unavailable index reported by status and search")
        return
    assert not missing, "The guide is already loaded. Run without --missing."
    assert set(status) == {"mode", "ready", "source_id", "version", "review_status",
                           "passage_count", "page_count"}, "Unexpected status fields"
    assert status["mode"] == "iita_review" and status["ready"] is True
    assert status["review_status"] in {"pending", "approved"}
    assert status["source_id"] == "iita-maize-ng-2020"
    assert status["page_count"] == 18
    assert status["version"] == "Revised edition 2020"
    assert status["passage_count"] > 0
    print("PASS - status", status)
    check(base, False)
    if scope:
        for question, reason in [
            ("When should I harvest rice for dry grain?", "unsupported_crop"),
            ("What is the price of maize?", "price_lookup_outside_guide"),
        ]:
            result = query(base, question)
            assert result == query(base, question, "voice"), "Channel disagreement"
            assert result["status"] == "no_match" and result["matches"] == []
            assert result["reason"] == reason
        print("PASS - web and voice returned both expected reasons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--missing", action="store_true")
    parser.add_argument("--scope", action="store_true", help="After the crop rules merge")
    args = parser.parse_args()
    try:
        verify(args.api.rstrip("/"), args.missing, args.scope)
    except (AssertionError, KeyError, ValueError, OSError, IndexError) as exc:
        raise SystemExit(f"FAIL - check the running branch and PDF. {exc}")
