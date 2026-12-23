"""FAMA application. Run from the repository root with fama.py or the container."""
import asyncio
import base64
import json
import os
import time
from contextlib import asynccontextmanager, suppress
from typing import Literal
from urllib.parse import parse_qsl

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from urllib.parse import urlsplit

from . import advisory, auth, conversation, demo, markets, providers, voice
from .db import DEMO, ORIGIN, ROOT, URL, database, init, stamp, today
from datetime import datetime, timedelta, timezone


def bootstrap():
    init()
    with database() as db:
        markets.setup(db)
        demo.seed(db)


def maintain():
    voice.expire()
    conversation.expire()
    with database() as db:
        for table in ("sessions","challenges","transcripts"):
            db.run("DELETE FROM "+table+" WHERE expires<=?",int(time.time()))
        cutoff=(datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
        db.run("""UPDATE reviews SET status='closed',note='Phone record expired',citation=NULL,expert=NULL
                  WHERE message IN (SELECT id FROM messages WHERE owner='phone' AND created<?)""",cutoff)
        db.run("""UPDATE messages SET question='',answer='',refs='[]'
          WHERE owner='phone' AND created<? AND question<>''""",cutoff)
    if not DEMO:
        markets.sync()


@asynccontextmanager
async def lifespan(app):
    bootstrap()
    async def worker():
        while True:
            try:
                await run_in_threadpool(maintain)
            except Exception:
                import logging
                logging.getLogger("fama").error("Maintenance failed. Check database and provider health.")
            await asyncio.sleep(300)
    task=asyncio.create_task(worker())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app=FastAPI(title="FAMA",version="1.0",lifespan=lifespan,docs_url="/docs" if DEMO else None,redoc_url=None)
hosts=["localhost","127.0.0.1","testserver"] if DEMO else [urlsplit(ORIGIN).hostname or "localhost"]
app.add_middleware(TrustedHostMiddleware,allowed_hosts=hosts)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({"detail":"Check the required fields and their format."},422)


@app.middleware("http")
async def boundaries(request, call_next):
    if request.method not in ("GET","HEAD","OPTIONS"):
        length=request.headers.get("content-length","0")
        if not length.isdigit() or int(length)>7_000_000 or "transfer-encoding" in request.headers:
            return JSONResponse({"detail":"Request too large or missing length."},413)
        origin=request.headers.get("origin")
        if not request.url.path.startswith("/api/phone/"):
            expected=str(request.base_url).rstrip("/") if DEMO else ORIGIN
            if request.headers.get("x-fama")!="1" or (origin and origin!=expected):
                return JSONResponse({"detail":"Use the FAMA web application."},403)
            try:
                auth.throttle("ip:"+request.client.host,120)
                if request.url.path.startswith("/api/auth/"):
                    auth.throttle("auth:"+request.client.host,25)
            except HTTPException as exc:
                return JSONResponse({"detail":exc.detail},exc.status_code)
    result=await call_next(request)
    result.headers["X-Content-Type-Options"]="nosniff"
    result.headers["Referrer-Policy"]="no-referrer"
    if request.url.path.startswith("/api/"):
        result.headers["Cache-Control"]="no-store"
    if request.url.path!="/docs":
        result.headers["Content-Security-Policy"]="default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    return result


class Model(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True,str_min_length=1)


class Login(BaseModel):
    model_config=ConfigDict(extra="forbid")
    phone: str=Field(max_length=25)
    password: str=Field(min_length=1,max_length=128)


class Verify(Model):
    phone: str=Field(max_length=25)
    code: str=Field(pattern=r"^\d{6}$")


class Chat(Model):
    question: str=Field(max_length=500)
    language: Literal["en","pcm","auto"]="auto"


class Feedback(BaseModel):
    rating: int|None=Field(default=None,ge=1,le=5)
    report: str=Field(default="",max_length=500)


class Report(BaseModel):
    commodity: str
    unit: str
    state: str
    market: str=Field(min_length=1,max_length=75)
    ngn: str=Field(max_length=16,pattern=r"^\d+(\.\d{1,2})?$")
    observed: str=Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    note: str=Field(default="",max_length=300)


class Decision(BaseModel):
    status: Literal["resolved","closed"]
    note: str=Field(min_length=4,max_length=1800)
    citation: str=""


class Document(Model):
    title: str=Field(max_length=160)
    publisher: str=Field(max_length=160)
    version: str=Field(max_length=64)
    topic: str=Field(max_length=150)
    link: str=Field(max_length=1000)
    filename: str=Field(max_length=250)
    data: str=Field(max_length=6800000)


class Reference(BaseModel):
    kind: Literal["commodity","unit","state","market"]
    label: str=Field(min_length=1,max_length=75)
    parent: str=""


class Turn(BaseModel):
    key: str=Field(min_length=15,max_length=72)
    value: str=Field(default="",max_length=550)
    confidence: float=Field(default=1,ge=0,le=1)
    nonce: str=""


@app.get("/health")
def health():
    with database() as db:
        db.one("SELECT 1 AS status")
    return {"status":"ok"}


@app.get("/api/start")
def start(request:Request):
    with database() as db:
        return dict(user=auth.identity(request),demo=DEMO,today=today(),ai=bool(providers.OPENAI),
                    phone=None if DEMO else os.getenv("FAMA_CALL_NUMBER"),
                    catalog=db.all("SELECT * FROM catalog WHERE active=1 ORDER BY label"),
                    guides=db.all("SELECT * FROM docs WHERE status='approved' ORDER BY title"))


@app.post("/api/auth/register")
def register(body:Login):
    return auth.register(body.phone,body.password)


@app.post("/api/auth/verify")
def verify(body:Verify):
    return auth.verify(body.phone,body.code)


@app.post("/api/auth/login")
def login(body:Login,response:Response):
    return auth.sign_in(body.phone,body.password,response)


@app.post("/api/auth/demo/{role}")
def quick(role:Literal["farmer","admin","expert"],response:Response):
    if not DEMO:
        raise HTTPException(404,"Unavailable.")
    return auth.sign_in(None,None,response,role)


@app.post("/api/logout")
def logout(request:Request,response:Response):
    with database() as db:
        db.run("DELETE FROM sessions WHERE token=?",auth.digest(request.cookies.get("fama","")))
    response.delete_cookie("fama")
    return {"ok": True}


@app.post("/api/ask")
def ask(body:Chat,request:Request):
    return conversation.reply(body.question,body.language,auth.identity(request))


@app.get("/api/history")
def history(request:Request):
    user=auth.identity(request,"farmer","expert","admin")
    with database() as db:
        return conversation.unpack(db.all("""SELECT m.*,r.note AS correction,r.status AS review_status,
          r.citation AS correction_doc,d.title AS correction_title,d.link AS correction_link
          FROM messages m LEFT JOIN reviews r ON r.message=m.id LEFT JOIN docs d ON d.id=r.citation
          WHERE owner=? ORDER BY m.created DESC LIMIT 100""",user["id"]))


@app.post("/api/feedback/{mid}")
def feedback(mid:str,body:Feedback,request:Request):
    if not body.rating and not body.report.strip():
        raise HTTPException(422,"Choose a rating or share a reason.")
    return conversation.feedback(auth.identity(request),mid,body.rating,body.report.strip())


@app.get("/api/prices")
def prices(commodity:str,unit:str,state:str,request:Request,background:BackgroundTasks,market:str=""):
    if not DEMO:
        auth.throttle("prices:"+request.client.host,60)
        background.add_task(markets.sync)
    with database() as db:
        return markets.quote(db,commodity,unit,state,market)


@app.post("/api/reports")
def report(body:Report,request:Request):
    user=auth.identity(request,"farmer")
    try:
        with database() as db:
            markets.save(db,body.commodity,body.unit,body.state,body.market,body.ngn,body.observed,
                         "Farmer report",reporter=user["id"],note=body.note,pending=True)
    except ValueError:
        raise HTTPException(422,"Check your observation date.")
    return {"status":"pending"}


@app.get("/api/reviews")
def reviews(request:Request):
    auth.identity(request,"expert")
    with database() as db:
        return conversation.unpack(db.all("""SELECT r.*,m.question,m.answer,m.refs,m.lang FROM reviews r
           JOIN messages m ON r.message=m.id ORDER BY CASE WHEN r.status='open' THEN 0 ELSE 1 END,
           updated DESC LIMIT 200"""))


@app.post("/api/reviews/{rid}")
def resolve(rid:str,body:Decision,request:Request):
    user=auth.identity(request,"expert")
    with database() as db:
        if body.status=="resolved" and not db.one("SELECT id FROM docs WHERE status='approved' AND id=?",body.citation):
            raise HTTPException(422,"Cite an approved source.")
        if len(body.note.strip())<4:
            raise HTTPException(422,"Explain your decision.")
        row=db.run("""UPDATE reviews SET status=?,note=?,citation=?,expert=?,updated=? WHERE id=? AND status='open'""",
                   body.status,body.note,body.citation if body.status=="resolved" else None,user["id"],stamp(),rid)
        if not row.rowcount:
            raise HTTPException(409,"This review is already closed or unavailable.")
        db.log(user["id"],body.status,rid)
    return {"saved":True}


@app.get("/api/admin")
def panel(request:Request):
    auth.identity(request,"admin")
    with database() as db:
        return dict(docs=db.all("""SELECT d.*,(SELECT count(*) FROM passages p WHERE p.doc=d.id) AS chunks
                    FROM docs d ORDER BY created DESC"""),
            reports=db.all("""SELECT id,commodity,unit,state,market,kobo,observed,note,status FROM prices
                           WHERE source='Farmer report' ORDER BY CASE WHEN status='pending' THEN 0
                           WHEN status='flagged' THEN 1 ELSE 2 END, fetched DESC LIMIT 200"""),
            catalog=db.all("SELECT * FROM catalog ORDER BY kind,label"),
            events=db.all("SELECT channel,kind,count(*) AS n FROM events GROUP BY channel,kind"),
            calls=db.all("SELECT consent,sms,count(*) AS n FROM calls GROUP BY consent,sms"),
            ratings=db.one("SELECT avg(rating) AS average,count(rating) AS n FROM feedback"),
            queue=db.one("SELECT count(*) AS n FROM reviews WHERE status='open'")["n"],
            audit=db.all("SELECT * FROM audit ORDER BY at DESC LIMIT 50"),
            syncs=db.all("SELECT * FROM syncs ORDER BY finished DESC LIMIT 12"),
            backend="PostgreSQL / pgvector" if URL else "SQLite",reranker=bool(providers.COHERE))


@app.post("/api/admin/reports/{pid}/{action}")
def moderate(pid:str,action:Literal["approved","flagged","rejected"], request:Request):
    user=auth.identity(request,"admin")
    with database() as db:
        row=db.run("""UPDATE prices SET status=? WHERE id=? AND source='Farmer report'
                    AND status IN ('pending','flagged')""",action,pid)
        if not row.rowcount:
            raise HTTPException(409,"This report has already been reviewed.")
        db.log(user["id"],"report "+action,pid)
    return {"status":action}


@app.post("/api/admin/catalog")
def add_reference(body:Reference,request:Request):
    user=auth.identity(request,"admin")
    with database() as db:
        markets.reference(db,body.kind,body.label.strip(),body.parent)
        db.log(user["id"],"add "+body.kind,body.label)
    return {"saved":True}


@app.post("/api/admin/catalog/{rid}")
def toggle(rid:str,request:Request):
    user=auth.identity(request,"admin")
    with database() as db:
        if not db.run("UPDATE catalog SET active=1-active WHERE id=?",rid).rowcount:
            raise HTTPException(404,"Unknown item.")
        db.log(user["id"],"toggle catalogue",rid)
    return {"saved":True}


@app.post("/api/admin/sync")
def sync(request:Request):
    user=auth.identity(request,"admin")
    with database() as db:
        db.log(user["id"],"price sync","all")
    return markets.sync(True)


@app.get("/api/admin/documents/{doc}")
def preview(doc:str,request:Request):
    auth.identity(request,"admin")
    with database() as db:
        return db.all("SELECT page,seq,body FROM passages WHERE doc=? ORDER BY seq",doc)


@app.post("/api/admin/documents")
def upload(body:Document,request:Request):
    user=auth.identity(request,"admin")
    try:
        raw=base64.b64decode(body.data,validate=True)
    except ValueError:
        raise HTTPException(422,"Invalid file.")
    pages=advisory.pages(raw,body.filename)
    with database() as db:
        doc=advisory.ingest(db,body.title,body.publisher,body.version,body.link,body.topic,pages)
        db.log(user["id"],"upload",doc)
    return {"id":doc,"status":"pending"}


@app.post("/api/admin/documents/{doc}/{action}")
def publish(doc:str,action:Literal["approved","retired"],request:Request):
    user=auth.identity(request,"admin")
    with database() as db:
        advisory.publish(db,doc,action)
        db.log(user["id"],"document "+action,doc)
    return {"status":action}


@app.post("/api/simulator")
def simulator(body:Turn):
    if not DEMO:
        raise HTTPException(404,"Unavailable.")
    return voice.step("demo:"+body.key,body.value,body.confidence,expected=body.nonce)


async def signed(request):
    try:
        raw=await request.body()
        if len(raw)>65536:
            raise ValueError()
        data=dict(parse_qsl(raw.decode(),keep_blank_values=True,max_num_fields=150))
    except ValueError:
        raise HTTPException(400,"Invalid webhook form.")
    key=voice.gateway(request.url.path,request.url.query,data,request.headers.get("x-twilio-signature",""))
    return key,data


@app.post("/api/phone/incoming")
async def phone(request:Request, turn:str=""):
    key,data=await signed(request)
    value=data.get("Digits") or data.get("SpeechResult","")
    try:
        confidence=float(data.get("Confidence","1"))
    except ValueError:
        confidence=0
    if not turn and key in voice.sessions:
        raise HTTPException(409,"Call already started.")
    reply=await run_in_threadpool(voice.step,key,value,confidence,data.get("From"),turn)
    return Response(voice.xml(reply),media_type="application/xml")


@app.post("/api/phone/sms/{cid}")
async def delivery(cid:str,request:Request):
    _,data=await signed(request)
    status=data.get("MessageStatus")
    if status in ("delivered","failed","undelivered","sent"):
        with database() as db:
            db.run("UPDATE calls SET sms=? WHERE id=?",status,cid)
    return Response(status_code=204)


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


web=ROOT/"frontend"/"dist"
if (web/"index.html").is_file():
    app.mount("/",WebFiles(directory=web,html=True),name="web")
