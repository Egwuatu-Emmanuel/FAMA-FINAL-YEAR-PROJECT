"""Small, offline passage search for the FAMA practice notebook."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]
GUIDE_PATH = ROOT / "data/corpus/day1/demo-guide.json"
STOP = set("a an and are as at by can did do does each for from has how i in is it me my of on or should show the this to what when where which with maize notebook practice fama records record".split())


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def load_guide():
    return json.loads(GUIDE_PATH.read_text(encoding="utf-8"))


def retrieve(question):
    guide = load_guide()
    query = words(question)
    sections = guide["sections"]
    documents = [words(s["heading"] + " " + s["text"]) for s in sections]
    frequency = Counter(term for doc in documents for term in doc)
    matches = []
    for section, document in zip(sections, documents):
        hits = query & document
        if len(hits) < 2:
            continue
        score = sum(math.log(1 + len(sections) / frequency[w]) for w in sorted(hits))
        matches.append({
            "chunk_id": section["id"], "heading": section["heading"],
            "text": section["text"], "score": round(score, 3),
            "source": {"title": guide["title"], "publisher": guide["publisher"],
                       "version": guide["version"], "section": section["heading"],
                       "url": "/demo-guide#" + section["id"]},
        })
    matches.sort(key=lambda m: (-m["score"], m["chunk_id"]))
    return {"status": "matched" if matches else "no_match", "mode": "practice",
            "matches": matches[:5]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    result = retrieve(parser.parse_args().question)
    print(json.dumps(result, indent=2, ensure_ascii=False))
