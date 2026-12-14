"""Evaluate the local review index or compare both API channels with the same key."""
import argparse
import csv
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
CASES = ROOT / "evaluation/day1/real-guide-cases.csv"


def read_cases():
    with CASES.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or len({r["case_id"] for r in rows}) != len(rows):
        raise ValueError("Expected unique case IDs and at least one question.")
    for row in rows:
        if None in row or any(value is None for value in row.values()) or not row["case_id"].strip():
            raise ValueError("Check the number of commas and the case ID in your CSV.")
        label = row["answerability"]
        if not row["question"].strip() or label not in ("answerable", "unanswerable"):
            raise ValueError("Missing question or invalid answerability: " + row["case_id"])
        if label == "answerable" and not (row["printed_page_or_section"].isdigit()
                and row["short_supporting_phrase"].strip() and row["expected_source_id"]
                and row["expected_version"]):
            raise ValueError("Check the source, version, printed page and phrase: " + row["case_id"])
    return rows


def live(base, text, channel):
    body = json.dumps({"question": text, "channel": channel, "language": "en"}).encode()
    req = Request(base.rstrip("/") + "/api/day2/retrieve", data=body,
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=10) as response:
        return json.load(response)


def evaluate(row, result):
    if result["mode"] != "iita_review":
        return False, ""
    if row["answerability"] == "unanswerable":
        return result["status"] == "no_match" and not result["matches"], ""
    for rank, item in enumerate(result["matches"][:5], 1):
        source = item["source"]
        if (result["status"] == "matched" and source["source_id"] == row["expected_source_id"]
                and source["version"] == row["expected_version"]
                and str(source["printed_page"]) == row["printed_page_or_section"]
                and row["short_supporting_phrase"].casefold() in item["text"].casefold()):
            return True, rank
    return False, ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", help="Also compare responses for web and voice on this server.")
    parser.add_argument("--validate", action="store_true", help="Check only the answer key.")
    options = parser.parse_args()
    cases = read_cases()
    print("Cases:", len(cases), "Reviewer initials missing:", sum(not r["reviewer"].strip() for r in cases))
    if options.validate:
        return
    report = []
    if not options.api:
        from backend.app.services.advisory.maize import retrieve
    for row in cases:
        question = row["question"]
        if options.api:
            result = live(options.api, question, "web")
            agree = result == live(options.api, question, "voice")
        else:
            result = retrieve(question)
            agree = None
        passed, rank = evaluate(row, result)
        passed = passed and agree is not False
        outcome = "PASS" if passed else "FAIL"
        print(row["case_id"], outcome, "rank", rank or "-", result["status"])
        report.append([row["case_id"], outcome, rank, result["status"], agree])
    kind = "live" if options.api else "offline"
    path = ROOT / "evaluation/results" / f"day2-{kind}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(["case_id", "outcome", "rank", "status", "web_voice_equal"])
        out.writerows(report)
    total = sum(line[1] == "PASS" for line in report)
    print(f"{total}/{len(report)} automated checks passed. See {path.name}")
    if total != len(report):
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, ModuleNotFoundError) as exc:
        raise SystemExit("Check the branch, answer key and local API. " + str(exc))
