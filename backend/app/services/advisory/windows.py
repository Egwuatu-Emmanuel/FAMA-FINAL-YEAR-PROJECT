"""Read an overlapping evidence window without changing the stored passage."""
from .maize import GuideUnavailable


def evidence_window(rows, chunk_id):
    positions = [i for i, row in enumerate(rows) if row["id"] == chunk_id]
    if not positions:
        raise KeyError(chunk_id)
    if len(positions) != 1:
        raise GuideUnavailable("Duplicate passage ID. Re-import the guide.")
    i = positions[0]
    centre = rows[i]
    fields = ("section", "printed_page", "pdf_page")
    items = []
    for j, label in ((i - 1, "before"), (i, "match"), (i + 1, "after")):
        if not 0 <= j < len(rows):
            continue
        row = rows[j]
        if all(row[k] == centre[k] for k in fields):
            items.append({"id": row["id"], "text": row["text"], "position": label})
    return {"center_id": chunk_id, **{k: centre[k] for k in fields}, "items": items}


if __name__ == "__main__":
    from .maize import load_index, retrieve
    import json
    import sys

    q = " ".join(sys.argv[1:]) or "How far apart should I plant maize rows?"
    result = retrieve(q)
    if not result["matches"]:
        raise SystemExit(result.get("reason", "No passage found"))
    rows = load_index()["passages"]
    print(json.dumps(evidence_window(rows, result["matches"][0]["chunk_id"]), indent=2))
