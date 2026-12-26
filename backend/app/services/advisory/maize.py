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


# This local review collection covers maize only. Decline mixed-crop comparisons
# until the corpus can supply evidence for every crop in the question.
OTHER_CROPS = frozenset("""
rice paddy cassava wheat yam yams millet sorghum groundnut groundnuts
peanut peanuts soybean soybeans soya soy cowpea cowpeas bean beans
tomato tomatoes potato potatoes pepper peppers cocoa cotton plantain
plantains banana bananas okra onion onions sugarcane barley oats cucumber cucumbers
watermelon watermelons sesame beniseed sunflower sunflowers carrot carrots
cabbage pineapple pineapples lettuce ginger garlic rubber cashew mango mangoes pumpkin pumpkins
""".split())


def outside_scope(question):
    text = " ".join(question.casefold().split())
    if re.search(r"\b(?:prices?|costs?|market rates?|naira|sell for|selling for)\b", text):
        return "price_lookup_outside_guide"
    # Quantities such as "how much water" are not necessarily prices.
    if (re.search(r"\bhow much (?:is|are|does|do|for|will)\b", text)
            and re.search(r"\b(?:bags?|sacks?|cartons?|baskets?|kilos?|kg|tonnes?|worth|buy|sell)\b", text)):
        return "price_lookup_outside_guide"
    if set(re.findall(r"[a-z]+", text)) & OTHER_CROPS:
        return "unsupported_crop"
    return None


def phrase_bonus(question, passage):
    """Reward adjacent words and direct definitions in the original passage."""
    tokens = re.findall(r"[a-z0-9]+", question.casefold())
    pairs = {a + " " + b for a, b in zip(tokens, tokens[1:])
             if a not in STOP and b not in STOP}
    text = " " + " ".join(re.findall(r"[a-z0-9]+", passage.casefold())) + " "
    score = 0
    for pair in pairs:
        phrase = " " + pair + " "
        if phrase in text:
            score += 3
            if tokens[0] in {"what", "which", "who"}:
                if re.search(re.escape(phrase) + r"(?:of \w+ )?(?:are|is|include|includes) ", text):
                    score += 1
    return score


def spacing_intent(question):
    """Expand planting-distance wording only in a crop or planting context."""
    text = " ".join(re.findall(r"[a-z]+", question.casefold()))
    planting = re.search(r"\b(maize|corn|plant|plants|planting|seeds?|rows?|sow|sowing|stands?)\b", text)
    distance = re.search(r"\b(spacing|spaced|how far apart|row distance|planting distance|distance between|space between|space apart)\b", text)
    return bool(planting and distance)


def retrieve(question):
    index = load_index()
    meta = index["source"]
    reason = outside_scope(question)
    if reason:
        return {"mode": "iita_review", "status": "no_match", "matches": [], "reason": reason}
    query = terms(question)
    spacing = spacing_intent(question)
    if spacing:
        query.update(terms("plant spacing"))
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
        score += phrase_bonus(question, passage["text"])
        if spacing and "spac" in body:
            # Prefer a specific measurement within the relevant section over a summary.
            if "spac" in heading:
                score += 3
            if re.search(r"\b\d+(?:\.\d+)?\s*(?:cm|mm|metres?|meters?)\b", passage["text"], re.I):
                score += 5
        source = {k: meta[k] for k in ("source_id", "version", "title", "publisher", "review_status")}
        source.update(section=passage["section"], printed_page=passage["printed_page"],
                      pdf_page=passage["pdf_page"], url=f"/api/day2/guide.pdf#page={passage['pdf_page']}")
        matches.append({"chunk_id": passage["id"], "text": passage["text"],
                        "heading": passage["section"], "score": round(score, 4), "source": source})
    matches.sort(key=lambda item: -item["score"])
    return {"mode": "iita_review", "status": "matched" if matches else "no_match",
            "matches": matches[:5]}
