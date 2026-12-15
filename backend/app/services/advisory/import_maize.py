"""Build an offline review index from the 2020 IITA guide. Keep source files local."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .maize import INDEX, pdf_for, source_record


def atomic_write(target, data):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        temp_path.write_bytes(data)
        os.replace(temp_path, target)
    finally:
        temp_path.unlink(missing_ok=True)


def split_page(page, printed, pdf_page, headings, title):
    section = f"Page {printed}"
    body = []
    passages = []

    def flush():
        joined = re.sub(r"\s+", " ", " ".join(body)).strip()
        for text in re.split(r"(?<=[.!?])\s+(?=[A-Z])", joined):
            if text:
                passages.append({"id": f"iita2020-p{printed}-{len(passages) + 1}",
                                 "printed_page": printed, "pdf_page": pdf_page,
                                 "section": section, "text": text})
        body.clear()

    for line in page:
        if line.casefold() == title.casefold():
            continue
        heading = headings.get(line.casefold().rstrip("."))
        if heading:
            flush()
            section = heading
        else:
            body.append(line)
    flush()
    return passages


def extract(data, title):
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [unicodedata.normalize("NFKC", page.extract_text() or "") for page in reader.pages]
    except PdfReadError as exc:
        raise ValueError("Cannot read this PDF. Check the downloaded file.") from exc
    front = " ".join(" ".join(pages[:5]).casefold().split())
    if not all(s in front for s in (title.casefold(), "2020", "kamara", "iita")):
        raise ValueError("Choose the text-readable 2020 IITA maize guide.")
    headings = {}
    for line in "\n".join(pages[:8]).splitlines():
        entry = re.match(r"^\s*(?:\d+\.\s*)?([^.\n].*?)\s*\.{3,}\s*\d+\s*$", line)
        if entry:
            heading = entry.group(1).strip()
            headings[heading.casefold().rstrip(".")] = heading
    passages = []
    for pdf_page, page in enumerate(pages, 1):
        lines = [s.strip() for s in page.splitlines() if s.strip()]
        if not lines or not lines[0].isdigit():
            continue
        printed = int(lines[0])
        if 1 <= printed <= 18:
            passages.extend(split_page(lines[1:], printed, pdf_page, headings, title))
    if {p["printed_page"] for p in passages} != set(range(1, 19)):
        raise ValueError("Expected 18 numbered pages. Check the edition and PDF text.")
    if len({p["id"] for p in passages}) != len(passages):
        raise ValueError("Repeated page numbering. Check the PDF.")
    return passages


def import_pdf(path):
    record = source_record()
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    passages = extract(data, record["title"])
    meta = {k: record[k] for k in ("source_id", "version", "title", "publisher", "source_url")}
    meta.update(sha256=digest, review_status=record["approval_status"],
                authors="A.Y. Kamara, N. Kamai, L.O. Omoigui, A. Togola, F. Ekeleme and J.E. Onyibe",
                licence=record["license_or_permission"], adaptation="Page text normalized and split into passages")
    index = {"source": meta, "passages": passages}
    atomic_write(pdf_for(digest), data)
    atomic_write(INDEX, json.dumps(index, ensure_ascii=False, indent=2).encode("utf-8"))
    return index
