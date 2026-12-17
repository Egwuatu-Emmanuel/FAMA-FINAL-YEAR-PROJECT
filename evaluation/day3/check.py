"""Check the ten reviewed cases and new challenges offline or on a live API."""
import argparse
import csv
from pathlib import Path
import sys
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation/day2"))
from check_guide import read_cases, evaluate, live
from backend.app.services.advisory.maize import GuideUnavailable, retrieve


def challenge_rows(key):
    with Path(__file__).with_name("challenges.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or len(set(row["case_id"] for row in rows)) != len(rows):
        raise ValueError("Provide unique challenge IDs.")
    for r in rows:
        if None in r or any(s is None for s in r.values()):
            raise ValueError("Check the CSV column count.")
        expected = r["expected"]
        if not r["case_id"].startswith("C") or not r["question"].strip():
            raise ValueError("Use a C ID and a question.")
        if expected == "no_match":
            if r["reason"] not in {"unsupported_crop", "price_lookup_outside_guide"}:
                raise ValueError("Unknown reason in " + r["case_id"])
        elif expected not in key or key[expected]["answerability"] != "answerable" or r["reason"]:
            raise ValueError("Expected a supported reference case and a blank reason.")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", help="URL of the team review API")
    parser.add_argument("--validate", action="store_true")
    opts = parser.parse_args()
    key = {r["case_id"]: r for r in read_cases()}
    if len(key) != 10 or any(not r["reviewer"].strip() for r in key.values()):
        raise ValueError("Expected the ten reviewed Day 2 cases.")
    challenges = challenge_rows(key)
    print(len(key), "reviewed cases and", len(challenges), "development challenges")
    if opts.validate:
        return
    out = []
    for row in list(key.values()) + challenges:
        cid, q = row["case_id"], row["question"]
        if opts.api:
            result = live(opts.api, q, "web")
            same = result == live(opts.api, q, "voice")
        else:
            result, same = retrieve(q), None
        expected = row.get("expected", cid)
        if expected == "no_match":
            ok = (result["mode"] == "iita_review" and result["status"] == "no_match"
                  and result["matches"] == [] and result.get("reason") == row["reason"])
            rank = ""
        else:
            ok, rank = evaluate(key[expected], result)
            if "expected" in row:
                ok = ok and rank == 1
        ok = ok and same is not False
        verdict = "PASS" if ok else "FAIL"
        print(cid, verdict, result["status"], result.get("reason", ""), rank or "-")
        out.append((cid, verdict, result["status"], result.get("reason", ""), rank, same))
    kind = "live" if opts.api else "offline"
    dest = ROOT / "evaluation/results" / f"day3-{kind}.csv"
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "outcome", "status", "reason", "rank", "channels_agree"])
        writer.writerows(out)
    passed = sum(r[1] == "PASS" for r in out)
    print(f"{passed}/{len(out)} passed in {kind} mode. See {dest.name}")
    if passed != len(out):
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code}. Check the guide route, index and server restart.")
    except (OSError, ValueError, KeyError, TypeError, GuideUnavailable) as exc:
        raise SystemExit("Check the test data and local setup. " + str(exc))
