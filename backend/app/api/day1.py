"""Start from the project root with python -m uvicorn backend.app.api.day1:app."""
from html import escape
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.app.services.advisory.day1 import ROOT, load_guide, retrieve

app = FastAPI(title="FAMA Day 1", version="0.1")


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


# Register this after the API routes so the practice web page can share their origin.
build_dir = ROOT / "frontend/dist"
if (build_dir / "index.html").is_file():
    app.mount("/", StaticFiles(directory=build_dir, html=True), name="web")
else:
    @app.get("/", response_class=HTMLResponse)
    def build_help():
        return "<h1>FAMA API is ready</h1><p>Build the web client in frontend to open the search page.</p>"
