"""Shared web and phone decision path. Guest history stays out of storage."""
import json
import re
import time
from threading import Lock
from fastapi import HTTPException
from . import advisory, markets
from .db import database, stamp, uid

temporary={}
lock=Lock()


def expire():
    with lock:
        for key in list(temporary):
            if temporary[key][0]<time.monotonic():
                del temporary[key]


def insert(db, owner, msg):
    db.run("INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?)",msg["id"],owner,msg["question"],msg["answer"],
           msg["lang"],msg["kind"],json.dumps(msg["sources"]),msg["score"],msg["created"])


def reply(q,requested,user=None,channel="web"):
    expire()
    lang=advisory.language(q,requested)
    # Mask phone numbers before sending text to an external model or an expert.
    q=re.sub(r"(?<!\d)(?:\+?234|0)[ -]?[789](?:[ -]?\d){9}\b","[phone]",q)
    with database() as db:
        if re.search(r"\b(prices?|costs?|how much (?:is|are|for|be|dem|dey|na)|naira|sell for|how market)\b|₦",q,re.I) and not advisory.RISK.search(q):
            result=markets.price_answer(db,q,lang)
        else:
            result=advisory.answer(db,q,lang)
        msg=dict(result,id=uid(),lang=lang,question=q,created=stamp())
        db.run("INSERT INTO events VALUES(?,?,?,?)",stamp(),channel,result["kind"],None)
        if channel=="web":
            if user:
                insert(db,user["id"],msg)
            else:
                with lock:
                    if len(temporary)>=1000:
                        del temporary[next(iter(temporary))]
                    temporary[msg["id"]]=(time.monotonic()+1800,msg)
    return msg


def escalate(db,mid,reason):
    db.run("""INSERT INTO reviews VALUES(?,?,'open',?,NULL,NULL,NULL,?)
              ON CONFLICT(message) DO UPDATE SET status='open',reason=excluded.reason,updated=excluded.updated,
              note=NULL,citation=NULL,expert=NULL""",uid(),mid,reason,stamp())


def feedback(user,mid,rating,report):
    expire()
    owner=user["id"] if user else "anonymous"
    with database() as db:
        if owner=="anonymous":
            with lock:
                item=temporary.get(mid)
            if not item:
                raise HTTPException(404,"Guest feedback window expired. Please ask again.")
            msg=item[1] if report else dict(item[1],question="",answer="",sources=[])
            if not db.one("SELECT id FROM messages WHERE id=?",mid):
                insert(db,owner,msg)
            elif report:
                db.run("UPDATE messages SET question=?,answer=?,refs=? WHERE id=? AND owner=?",
                       msg["question"],msg["answer"],json.dumps(msg["sources"]),mid,owner)
        elif not db.one("SELECT id FROM messages WHERE id=? AND owner=?",mid,owner):
            raise HTTPException(404,"Answer unavailable.")
        db.run("""INSERT INTO feedback VALUES(?,?,?) ON CONFLICT(message) DO UPDATE SET
          rating=COALESCE(excluded.rating,feedback.rating),comment=COALESCE(excluded.comment,feedback.comment)""",
          mid,rating,report or None)
        if report:
            escalate(db,mid,report)
    return {"saved":True}


def unpack(rows):
    for r in rows:
        r["sources"]=json.loads(r.pop("refs"))
    return rows
