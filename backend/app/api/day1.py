"""Start from the project root with python -m uvicorn backend.app.api.day1:app."""
import re
from html import escape
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.app.services.advisory.day1 import ROOT, load_guide, retrieve
from backend.app.services.advisory.maize import GuideUnavailable, load_index, pdf_for
from backend.app.services.advisory.maize import retrieve as search_maize
from backend.app.services.advisory.windows import evidence_window

app = FastAPI(title="FAMA guide review", version="0.6")


class RetrievalRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    language: Literal["en"] = "en"
    channel: Literal["web", "voice"] = "web"


@app.get("/health")
def health():
    return {"status": "ok", "mode": "practice"}


@app.post("/api/retrieve")
def search(request: RetrievalRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Enter a question.")
    return retrieve(question)


@app.post("/api/day2/retrieve")
def review_guide(request: RetrievalRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Enter a question.")
    try:
        return search_maize(question)
    except GuideUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/day3/guide-status")
def guide_status():
    """Report which review index is loaded, without exposing paths or guide text."""
    try:
        index = load_index()
    except GuideUnavailable as exc:
        raise HTTPException(503, "Guide unavailable. Check the local import.") from exc
    source = index["source"]
    rows = index["passages"]
    return {
        "mode": "iita_review",
        "ready": True,
        "source_id": source["source_id"],
        "version": source["version"],
        "review_status": source["review_status"],
        "passage_count": len(rows),
        "page_count": len({p["printed_page"] for p in rows}),
    }


@app.get("/api/day6/context/{chunk_id}")
def passage_context(chunk_id: str):
    """A small review window, scoped to the current local guide."""
    if not re.fullmatch(r"iita2020-p[1-9][0-9]?-[1-9][0-9]{0,4}", chunk_id):
        raise HTTPException(422, "Invalid passage ID.")
    try:
        index = load_index()
        window = evidence_window(index["passages"], chunk_id)
    except GuideUnavailable as exc:
        raise HTTPException(503, "Guide unavailable. Check the local import.") from exc
    except KeyError as exc:
        raise HTTPException(404, "Passage unavailable in this guide.") from exc
    meta = index["source"]
    return {**window, "source_id": meta["source_id"], "version": meta["version"],
            "review_status": meta["review_status"]}


@app.get("/api/day2/guide.pdf")
def guide_pdf():
    try:
        source = load_index()["source"]
    except GuideUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    return FileResponse(pdf_for(source["sha256"]), media_type="application/pdf",
                        headers={"Cache-Control": "no-store"})


@app.get("/demo-guide", response_class=HTMLResponse)
def demo_guide():
    guide = load_guide()
    sections = "".join(
        f'<section id="{escape(s["id"], quote=True)}"><h2>{escape(s["heading"])}</h2>'
        f'<p>{escape(s["text"])}</p></section>' for s in guide["sections"]
    )
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>FAMA practice notebook</title><main style="max-width:44rem;margin:auto;'
            'padding:1rem;font:1.1rem/1.6 system-ui"><h1>FAMA practice notebook</h1>'
            '<p>Version 1 · Synthetic material for software testing.</p>' + sections + '</main></html>')


class WebFiles(StaticFiles):
    """Use browser-compatible types even if Windows associates .js with plain text."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if response.status_code in (200, 304):
            name = path.lower()
            if name.endswith((".js", ".mjs")):
                response.headers["Content-Type"] = "text/javascript; charset=utf-8"
            elif name.endswith(".css"):
                response.headers["Content-Type"] = "text/css; charset=utf-8"
        return response


# Register this after the API routes so the practice web page can share their origin.
build_dir = ROOT / "frontend/dist"
if (build_dir / "index.html").is_file():
    app.mount("/", WebFiles(directory=build_dir, html=True), name="web")
else:
    @app.get("/", response_class=HTMLResponse)
    def build_help():
        return "<h1>FAMA API is ready</h1><p>Build the web client in frontend to open the search page.</p>"
