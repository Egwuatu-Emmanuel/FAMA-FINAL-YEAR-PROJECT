"""Run the ten practice cases, show each outcome, and optionally save a CSV."""
import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app.services.advisory.day1 import retrieve
from backend.app.services.voice.day1 import ask_api


def run(cases, search):
    results = []
    with cases.open(encoding="utf-8-sig", newline="") as source:
        for case in csv.DictReader(source):
            expected = case["expected_chunk_id"]
            result = search(case["question"])
            ids = [match["chunk_id"] for match in result["matches"]]
            rank = ids.index(expected) + 1 if expected in ids else None
            passed = (result["status"] == "matched" and bool(rank) and rank <= 5) if expected else (
                result["status"] == "no_match" and not ids)
            results.append({"case_id": case["case_id"], "expected": expected, "rank": rank,
                            "actual_ids": "|".join(ids), "result": "PASS" if passed else "FAIL"})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", help="Test a running API, e.g. http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path, help="Optional destination for the results CSV")
    options = parser.parse_args()
    search = (lambda question: ask_api(options.api, question)) if options.api else retrieve
    try:
        rows = run(Path(__file__).with_name("practice-cases.csv"), search)
    except (OSError, ValueError) as exc:
        raise SystemExit("Could not complete the run: " + str(exc))
    for row in rows:
        print(row["case_id"], row["result"], "rank", row["rank"] or "-", row["actual_ids"] or "no match")
    supported = [r for r in rows if r["expected"]]
    unsupported = [r for r in rows if not r["expected"]]
    print("Expected section in top five: {}/{}".format(sum(r["result"] == "PASS" for r in supported), len(supported)))
    print("Correct no-match: {}/{}".format(sum(r["result"] == "PASS" for r in unsupported), len(unsupported)))
    if options.out:
        options.out.parent.mkdir(parents=True, exist_ok=True)
        with options.out.open("w", newline="", encoding="utf-8") as dest:
            writer = csv.DictWriter(dest, fieldnames=["case_id", "expected", "rank", "actual_ids", "result"])
            writer.writeheader()
            writer.writerows(rows)
    raise SystemExit(1 if not rows or any(r["result"] == "FAIL" for r in rows) else 0)
