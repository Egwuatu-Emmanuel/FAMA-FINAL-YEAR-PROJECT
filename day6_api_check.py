"""Run from the project root. This file requires the API server for live checks."""
import argparse
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from day2_api_check import query

ROOT = Path(__file__).resolve().parents[2]
PATH = "/api/day6/context/"
INVALID = ["not-a-chunk", "iita2020-p0-1", "iita2020-p1-0", "iita2020-p1-01"]


def preflight():
    folder = ROOT / "backend/app/api"
    copies = sorted(p.name for p in folder.glob("day1*.py") if p.name != "day1.py")
    assert not copies, f"Unexpected API copies {copies}"
    assert (ROOT / "backend/tests/day3_api_check.py").is_file(), "Missing Day 3 test"
    code = (folder / "day1.py").read_text(encoding="utf-8-sig")
    for path in ["/api/day2/retrieve", "/api/day3/guide-status", PATH + "{chunk_id}"]:
        assert code.count('"' + path + '"') == 1, "Missing or repeated route " + path
    print("PASS single API file and three expected routes")


def get(base, path, expected=200):
    try:
        with urlopen(base + path, timeout=10) as response:
            code, data = response.status, json.load(response)
    except HTTPError as exc:
        code, data = exc.code, None
    assert code == expected, f"{path} returned {code}, expected {expected}"
    return data


def run(base, missing):
    for bad in INVALID:
        get(base, PATH + bad, 422)
    if missing:
        get(base, PATH + "iita2020-p10-3", 503)
        print("PASS missing guide and invalid IDs")
        return
    get(base, PATH + "iita2020-p99-999", 404)
    status = get(base, "/api/day3/guide-status")
    for q, page in [("How far apart should I plant maize rows?", 10),
                    ("Which storage pests damage maize?", 16),
                    ("When should I harvest fresh maize by looking at the silk?", 14)]:
        hit = query(base, q)["matches"][0]
        result = get(base, PATH + hit["chunk_id"])
        assert set(result) == {"center_id", "items", "section", "printed_page", "pdf_page",
                               "source_id", "version", "review_status"}
        assert result["printed_page"] == page == hit["source"]["printed_page"]
        assert result["pdf_page"] == hit["source"]["pdf_page"]
        assert result["section"] == hit["heading"]
        assert result["center_id"] == hit["chunk_id"]
        for field in ("source_id", "version", "review_status"):
            assert result[field] == status[field]
        items = result["items"]
        assert 1 <= len(items) <= 3
        assert all(set(r) == {"position", "id", "text"} for r in items)
        assert [r for r in items if r["position"] == "match"] == [
            {"id": hit["chunk_id"], "text": hit["text"], "position": "match"}]
        print("PASS", hit["chunk_id"], "page", page, "items", len(items))
    print("PASS malformed and unknown IDs")


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--api", default="http://127.0.0.1:8000")
    modes = cmd.add_mutually_exclusive_group()
    modes.add_argument("--preflight", action="store_true")
    modes.add_argument("--missing", action="store_true")
    args = cmd.parse_args()
    preflight()
    if not args.preflight:
        run(args.api.rstrip("/"), args.missing)
