"""Local review search. Only the selected 2020 IITA guide is eligible."""
import csv
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]
CORPUS = ROOT / "data/corpus"
INDEX = CORPUS / "processed/day2-maize.json"
SOURCE_ID = "iita-maize-ng-2020"
VERSION = "Revised edition 2020"
STOP = set("a about according after an and are as at be by can do does for from guide how i in into "
           "is it maize my of on or should that the their this to was what when where which with".split())


class GuideUnavailable(Exception):
    """No local reviewed copy is available for this exercise."""


def source_record():
    with (CORPUS / "source-register.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [row for row in csv.DictReader(f)
                if row["source_id"] == SOURCE_ID and row["version"] == VERSION]
    if len(rows) != 1 or rows[0]["approval_status"] not in {"pending", "approved"}:
        raise GuideUnavailable("The IITA record is missing, duplicated or inactive.")
    return rows[0]


def pdf_for(digest):
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise GuideUnavailable("Invalid document fingerprint. Import the PDF again.")
    return CORPUS / "raw" / f"iita-{digest}.pdf"


def load_index():
    try:
        record = source_record()
        index = json.loads(INDEX.read_text(encoding="utf-8"))
        source = index["source"]
        pdf = pdf_for(source["sha256"])
        if (source["source_id"], source["version"]) != (SOURCE_ID, VERSION):
            raise GuideUnavailable("The index refers to another source version.")
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != source["sha256"]:
            raise GuideUnavailable("The local PDF has changed. Import the original again.")
        passages = index["passages"]
        if not isinstance(passages, list) or not passages:
            raise ValueError("Empty index")
        for passage in passages:
            for key in ("id", "text", "section"):
                if not isinstance(passage[key], str) or not passage[key].strip():
                    raise ValueError("Missing passage field")
            if not (1 <= passage["printed_page"] <= 18 and passage["pdf_page"] > 0):
                raise ValueError("Missing page number")
        source["review_status"] = record["approval_status"]
        return index
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        raise GuideUnavailable("Guide unavailable. Run day2.py import-guide in this clone.") from exc


def terms(text):
    result = set()
    for token in re.findall(r"[a-z0-9]+", text.casefold()):
        if token in STOP:
            continue
        if len(token) > 6 and token.endswith("ing"):
            token = token[:-3]
        elif len(token) > 5 and token.endswith("ed"):
            token = token[:-2]
        elif len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
            token = token[:-1]
        result.add(token)
    return result


def retrieve(question):
    index = load_index()
    meta = index["source"]
    # A static production manual cannot supply a current market quote.
    if re.search(r"\b(?:prices?|costs?|market rates?)\b", question, re.IGNORECASE):
        return {"mode": "iita_review", "status": "no_match", "matches": [],
                "reason": "price_lookup_outside_guide"}
    query = terms(question)
    passages = index["passages"]
    words = [(terms(p["text"]), terms(p["section"])) for p in passages]
    counts = Counter(t for body, heading in words for t in body | heading)
    matches = []
    for passage, (body, heading) in zip(passages, words):
        hits = query & (body | heading)
        if not query & body or len(hits) < min(2, len(query)):
            continue
        score = sum(math.log1p(len(passages) / counts[t]) * (1 if t in body else 0.3)
                    for t in sorted(hits))
        source = {k: meta[k] for k in ("source_id", "version", "title", "publisher", "review_status")}
        source.update(section=passage["section"], printed_page=passage["printed_page"],
                      pdf_page=passage["pdf_page"], url=f"/api/day2/guide.pdf#page={passage['pdf_page']}")
        matches.append({"chunk_id": passage["id"], "text": passage["text"],
                        "heading": passage["section"], "score": round(score, 4), "source": source})
    matches.sort(key=lambda item: -item["score"])
    return {"mode": "iita_review", "status": "matched" if matches else "no_match",
            "matches": matches[:5]}
