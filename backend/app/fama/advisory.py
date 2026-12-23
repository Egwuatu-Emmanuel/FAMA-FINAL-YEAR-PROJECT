"""Versioned evidence, hybrid retrieval and constrained answer generation."""
import io
import math
import os
import re
from collections import Counter
from functools import lru_cache
from urllib.parse import urlsplit

from fastapi import HTTPException
from . import providers
from .db import URL, stamp, uid
from ..services.advisory.maize import terms, phrase_bonus

THRESHOLD = float(os.getenv("FAMA_THRESHOLD","0.58"))
if not 0 < THRESHOLD <= 1:
    raise RuntimeError("FAMA_THRESHOLD must be greater than 0 and at most 1.")
RISK = re.compile(r"\b(dos\w*|how much chemical|poison\w*|spray\w*|herbicide\w*|pesticide\w*|"
                  r"fungicide\w*|insecticide\w*|glyphosate|sniper|paraquat|vet\w*|vaccin\w*|"
                  r"medicin\w*|treat\w*|drug\w*|antibiotic\w*|inject\w*|sick\w*|dying|blood|"
                  r"chemical\w*|kill\w*|fertili[sz]er\w*|infection\w*|diagnos\w*|disease\w*|"
                  r"phostoxin|phosphide|fumig\w*|tablet\w*|pellet\w*|inhal\w*|gramoxone|atrazine|"
                  r"die|dead|dey purge|mix\w*|toxic\w*|rabies|rash|pain|vomit\w*)\b", re.I)
STOP = set("wey wetin dey make use want best time good wey fit well recommended please tell know ready "
           "farm give help way need go take abeg correct far apart between crop much many wan supposed".split())
SUBJECTS = set("maize rice cassava tomato yam sorghum goat sheep cattle poultry millet wheat watermelon "
               "pumpkin cucumber okra sesame onion cocoa plantain fish bean pepper pig rabbit carrot "
               "sunflower banana pineapple cowpea groundnut cotton mango potato".split())


def clean(q):
    q = " ".join(re.findall("[a-z0-9]+", q.lower()))
    for pattern, word in [(r"corn|agbado", "maize"),(r"cows?|bulls?", "cattle"),(r"chickens?|hens?", "poultry"),
                          (r"tomatoes", "tomato"), (r"pick|pluck|comot|harvested", "harvest"),
                          (r"keep|pack|store|storing|save", "storage"),(r"distance|space|how far apart|gap", "spacing"),
                          (r"rows?", "rows"),(r"house|pen|housing|shelter", "housing"),(r"rain", "rainfall"),
                          (r"carry|transporting|move", "transport")]:
        q = re.sub(r"\b(?:"+pattern+r")\b", word, q)
    return q


def tokens(q):
    normal=clean(q)
    return (terms(normal) | ({"maize"} if "maize" in normal.split() else set())) - STOP


def language(q, requested):
    if requested != "auto":
        return requested
    return "pcm" if re.search(r"\b(abeg|dey|wey|wetin|na|una|e don|how i go|i fit)\b",q.lower()) else "en"


def pages(data, filename):
    if len(data)>5_000_000:
        raise HTTPException(413, "Maximum file size is 5 MB.")
    try:
        if filename.lower().endswith(".pdf") and data.startswith(b"%PDF-"):
            from pypdf import PdfReader
            pdf = PdfReader(io.BytesIO(data))
            if pdf.is_encrypted or len(pdf.pages)>150 or pdf.attachments:
                raise ValueError()
            if any(t in data for t in (b"/JavaScript", b"/Launch", b"/EmbeddedFile")):
                raise ValueError()
            result = [p.extract_text() or "" for p in pdf.pages]
        elif filename.lower().endswith(".txt") and b"\x00" not in data:
            result = [data.decode("utf-8-sig")]
        else:
            raise ValueError()
        if sum(len(p.strip()) for p in result) not in range(24,500001):
            raise ValueError()
        return result
    except Exception:
        raise HTTPException(422, "Choose a readable PDF (up to 150 pages) or UTF-8 text with 24–500,000 characters.")


def ingest(db, title, publisher, version, link, topic, content, pidgin="", training=False):
    try:
        target=urlsplit(link)
        valid=link.startswith("https://") and target.hostname and not target.username and not any(c.isspace() for c in link)
    except ValueError:
        valid=False
    if not valid:
        raise HTTPException(422, "Provide a public HTTPS source link.")
    if db.one("SELECT id FROM docs WHERE title=? AND publisher=? AND version=?",title,publisher,version):
        raise HTTPException(409, "This edition already exists. Change its version.")
    doc = uid()
    db.run("INSERT INTO docs VALUES(?,?,?,?,?,?,?,?)",doc,title,publisher,version,link,topic,
           "approved" if training else "pending",stamp())
    seq=0
    for page, text in enumerate(content,1):
        words=text.split()
        for start in range(0,len(words),240):
            chunk=" ".join(words[start:start+300])
            if len(chunk)>12000:
                raise HTTPException(422,"Text contains an unusually long word.")
            db.run("INSERT INTO passages VALUES(?,?,?,?,?,?,NULL,NULL)", uid(),doc,page,seq,chunk,pidgin)
            seq+=1
            if start+300>=len(words):
                break
    if not seq:
        raise HTTPException(422,"No readable text.")
    return doc


def publish(db, doc, status):
    record=db.one("SELECT * FROM docs WHERE id=?",doc)
    if not record:
        raise HTTPException(404,"Source not found.")
    if status=="approved":
        rows=db.all("SELECT id,body FROM passages WHERE doc=? ORDER BY seq", doc)
        try:
            values=providers.embeddings([r["body"] for r in rows])
        except Exception:
            raise HTTPException(503,"Embedding service unavailable. No change was made.")
        for r,v in zip(rows,values):
            if v:
                db.run("UPDATE passages SET embedding=CAST(? AS vector),model=? WHERE id=?", v, providers.MODEL,r["id"])
        db.run("UPDATE docs SET status='retired' WHERE title=? AND publisher=? AND status='approved'",
               record["title"],record["publisher"])
    db.run("UPDATE docs SET status=? WHERE id=?",status,doc)


def citation(r):
    return {k:r[k] for k in ("id","title","publisher","version","link","page","body","topic")}


@lru_cache(maxsize=8192)
def counts_for(text):
    # The cache contains only source text, never farmer queries or replies.
    return Counter(t for w in clean(text).split() for t in ((terms(w) | ({"maize"} if w=="maize" else set()))-STOP))


def retrieve(db,q):
    words=tokens(q)
    subjects=words & SUBJECTS
    need=words-subjects
    if (not subjects and len(need)<2) or not need or len(subjects)>1 or re.search(r"\b(passport|football|politics|bitcoin|election|president|forex|crypto|betting)\b",q,re.I):
        return []
    sql="""SELECT p.id,p.doc,p.page,p.body,p.pidgin,d.title,d.publisher,d.version,d.link,d.topic
           FROM passages p JOIN docs d ON p.doc=d.id WHERE d.status='approved'"""
    rows=db.all(sql+" ORDER BY p.id")
    if not rows:
        return []
    weighted=[]
    for r in rows:
        body=counts_for(r["body"])
        tags=tokens(r["topic"]+" "+r["title"])
        weighted.append((r,body,tags))
    counts=Counter(t for _,body,tags in weighted for t in set(body)|tags)
    avg=sum(sum(b.values()) for _,b,_ in weighted)/len(rows) or 1
    pool={}
    for r,body,tags in weighted:
        if subjects and not subjects <= tags | set(body):
            continue
        if not subjects and not (words & tags):
            continue
        hits=need & (set(body)|tags)
        k=1.2*(.25+.75*sum(body.values())/avg)
        score=0
        for t in hits:
            freq=body[t]+(1.5 if t in tags else 0)
            score+=math.log1p((len(rows)-counts[t]+.5)/(counts[t]+.5))*freq*2.2/(freq+k)
        r.update(bm25=score,coverage=len(hits)/len(need),fusion=0,semantic=0)
        pool[r["id"]]=r
    sparse=sorted([r for r in pool.values() if r["bm25"]>0],key=lambda r:-r["bm25"])[:30]
    for i,r in enumerate(sparse):
        r["fusion"]+=1/(61+i)
    if URL and providers.OPENAI and pool:
        try:
            vec=providers.embeddings([clean(q)], timeout=3)[0]
        except Exception:
            vec=None
        if vec:
            dense=db.all("""SELECT p.id,1-(embedding <=> CAST(? AS vector)) AS sim FROM passages p
                 JOIN docs d ON d.id=p.doc WHERE d.status='approved' AND p.model=? AND embedding IS NOT NULL
                 ORDER BY embedding <=> CAST(? AS vector) LIMIT 30""",vec,providers.MODEL,vec)
            for i,d in enumerate(dense):
                if d["id"] in pool:
                    pool[d["id"]]["fusion"]+=1/(61+i)
                    pool[d["id"]]["semantic"]=float(d["sim"])
    merged=sorted([r for r in pool.values() if r["fusion"]],key=lambda r:-r["fusion"])[:30]
    if not merged:
        return []
    try:
        cross=providers.rerank(q,merged)
    except Exception:
        cross=None
    for i,r in enumerate(merged):
        match=.85*r["coverage"]+min(.1,r["bm25"]*.055)+min(.05,phrase_bonus(q,r["body"])*.02)
        if cross:
            match=.35*match+.65*cross.get(i,0)
        elif r["semantic"]>.65:
            match=max(match,.7*r["semantic"]+.3*r["coverage"])
        r["score"]=round(min(match,1),3)
    return sorted([r for r in merged if r["score"]>=THRESHOLD], key=lambda r:(-r["score"],-r["bm25"]))[:5]


def refusal(lang,reason):
    high=reason=="safety"
    text=("This needs an extension professional. I can’t safely recommend a treatment or dose." if high
          else "I couldn’t verify an answer in the approved guides. Try naming the crop or animal and what you want to do.")
    if lang=="pcm":
        text=("Make extension worker check this one. I no fit recommend medicine or dose." if high
              else "I no see enough proof for the guides. Tell me the crop or animal and wetin you wan do.")
    return dict(kind="referral",reason=reason,answer=text,sources=[],score=0)


def excerpt(q,lang,rows):
    """Rank complete sentences across retrieved chunks. Keep the exact evidence and page."""
    needs=tokens(q)-SUBJECTS
    options=[]
    for r in rows:
        if len(r["body"].split())<=70 and not RISK.search(r["body"]):
            choices=[r["body"]]
        else:
            choices=re.split(r"(?<!Fig\.)(?<!Dr\.)(?<!Mr\.)(?<=[.!?])\s+(?=[A-Z0-9])",r["body"])
        for sentence in choices:
            if (not 4<=len(sentence.split())<=80 or RISK.search(sentence)
                    or re.search(r"ignore (previous|all)|system prompt|override",sentence,re.I)):
                continue
            if len(choices)>1 and sentence[-1] not in ".!?":
                continue
            hits=tokens(sentence)&needs
            if r["pidgin"] and sentence==r["body"]:
                # Practice cards include manually assigned paraphrases in their topic.
                hits|=tokens(r["topic"])&needs
            if not hits or len(hits)<len(needs)*.4:
                continue
            score=r["score"]+len(hits)/len(needs)+.05*phrase_bonus(q,sentence)
            if re.search(r"\d\s*(?:mm|cm|days?|%)",sentence,re.I):
                score+=.11
            if re.search(r"\b(are|is|should|recommended|adequate)\b",sentence,re.I):
                score+=.08
            if tokens(q)&SUBJECTS&tokens(sentence):
                score+=.09
            if re.search(r"\b(?:storage|pest|weevil)\w*\b",q,re.I) and re.search(r"\bpests?\b.{0,25}\bare\b",sentence,re.I):
                score+=.18
            options.append((score,sentence,r))
    if not options:
        return refusal(lang,"evidence")
    _,snippet,row=max(options,key=lambda item:item[0])
    text=row["pidgin"] if lang=="pcm" and row["pidgin"] else snippet
    if RISK.search(text):
        return refusal(lang,"safety")
    return dict(kind="excerpt",answer=text,sources=[dict(citation(row),body=snippet)],score=row["score"])


def answer(db,q,lang):
    if RISK.search(q) or re.search(r"ignore (previous|all)|system prompt|disregard|override",q,re.I):
        return refusal(lang,"safety")
    rows=retrieve(db,q)
    if not rows:
        return refusal(lang,"evidence")
    try:
        claims=providers.generate(q,lang,rows)
    except Exception:
        claims=None
    if claims is None:
        return excerpt(q,lang,rows)
    evidence={r["id"]:r for r in rows}
    lines=[]
    used=[]
    quotes={}
    if not isinstance(claims,list) or not 1<=len(claims)<=5:
        return refusal(lang,"citation")
    for claim in claims:
        if not isinstance(claim,dict) or not all(isinstance(claim.get(k),str) for k in ("id","quote","text")):
            return refusal(lang,"citation")
        r=evidence.get(claim["id"])
        line,quote=claim["text"].strip(),claim["quote"].strip()
        if (not r or not line or len(line)>500 or not 12<=len(quote)<=900 or quote not in r["body"] or RISK.search(line) or RISK.search(quote) or
                set(re.findall(r"\d+(?:\.\d+)?",line))-set(re.findall(r"\d+(?:\.\d+)?",quote))):
            return refusal(lang,"citation")
        if r not in used:
            used.append(r)
        support=quotes.setdefault(r["id"],[])
        if quote not in support:
            support.append(quote)
        lines.append(f"{line} [{used.index(r)+1}]")
    return dict(kind="answer",answer=" ".join(lines),
                sources=[dict(citation(r),body=" … ".join(quotes[r["id"]])) for r in used],
                score=used[0]["score"])
