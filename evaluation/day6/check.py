"""Development cases. Keep the Day 3 suite separate for regression testing."""
import argparse
import csv
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "evaluation/day2"))
sys.path.insert(0, str(ROOT))
from check_guide import live
from backend.app.services.advisory.maize import retrieve

REASONS = {"unsupported_crop", "price_lookup_outside_guide"}


def read_suite(path=HERE / "cases.csv"):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["case_id", "question", "reason", "page", "phrase"]:
            raise ValueError("Unexpected CSV columns")
        rows = list(reader)
    seen = set()
    questions = set()
    for row in rows:
        if None in row or None in row.values():
            raise ValueError("Wrong column count. Quote questions containing commas.")
        cid, text, reason, page, phrase = (s.strip() for s in row.values())
        if not re.fullmatch(r"D[0-9]{2,3}", cid) or cid in seen:
            raise ValueError("Invalid or duplicate case " + cid)
        norm = " ".join(text.casefold().split())
        if not norm or norm in questions or len(text) > 500:
            raise ValueError("Invalid or duplicate question " + cid)
        if any(v.strip() != v for v in row.values()):
            raise ValueError("Remove spaces at the ends of fields in " + cid)
        if reason:
            if reason not in REASONS or page or phrase:
                raise ValueError("Invalid refusal expectation " + cid)
        elif not (page.isdigit() and 1 <= int(page) <= 18 and phrase):
            raise ValueError("Expected a printed page and supporting phrase " + cid)
        seen.add(cid)
        questions.add(norm)
    if not rows:
        raise ValueError("No cases")
    return rows


def grade(row, result):
    if result.get("mode") != "iita_review":
        return False
    hits = result["matches"]
    if row["reason"]:
        return (result["status"] == "no_match" and hits == [] and
                result.get("reason") == row["reason"])
    if result["status"] != "matched" or not hits:
        return False
    first = hits[0]
    src = first["source"]
    return (src["source_id"] == "iita-maize-ng-2020" and src["version"] == "Revised edition 2020"
            and src["printed_page"] == int(row["page"])
            and src["url"] == f"/api/day2/guide.pdf#page={src['pdf_page']}"
            and row["phrase"].casefold() in " ".join(first["text"].casefold().split()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--label", choices=["before", "after"], default="after")
    args = parser.parse_args()
    rows = read_suite()
    print(len(rows), "valid development cases")
    if args.validate:
        return
    results = []
    totals = {"evidence": [0, 0], "refusal": [0, 0]}
    for row in rows:
        q = row["question"]
        if args.api:
            item = live(args.api, q, "web")
            same = item == live(args.api, q, "voice")
        else:
            item, same = retrieve(q), None
        ok = grade(row, item) and same is not False
        group = "refusal" if row["reason"] else "evidence"
        totals[group][0] += int(ok)
        totals[group][1] += 1
        page = item["matches"][0]["source"]["printed_page"] if item["matches"] else ""
        verdict = "PASS" if ok else "FAIL"
        results.append((row["case_id"], verdict, group, page, item.get("reason", ""), same))
        print(*results[-1])
    kind = "live" if args.api else "offline"
    path = ROOT / "evaluation/results" / f"day6-{args.label}-{kind}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as report:
        writer = csv.writer(report)
        writer.writerow(["id", "result", "group", "first_page", "reason", "channels_agree"])
        writer.writerows(results)
    for group, (passed, count) in totals.items():
        print(group, passed, "/", count)
    print(path.name)
    if any(success != count for success, count in totals.values()):
        raise SystemExit("Some cases failed. Record their IDs and investigate.")


if __name__ == "__main__":
    main()
