"""NGN observations only. Never turn missing data into estimated prices."""
import csv
import io
import json
import os
import re
import threading
import time
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from fastapi import HTTPException
from .db import database, stamp, today, uid, DEMO

HDX = "https://data.humdata.org/dataset/wfp-food-prices-for-nigeria"
DATASET = "42db041f-7aaf-4ab4-961f-2a12096861e7"
FEED = os.getenv("FAMA_PRICE_FEED","")
DAYS = int(os.getenv("FAMA_PRICE_DAYS","45"))
LOCK = threading.Lock()
last_attempt = 0
ANIMALS = {"Mature goat","Mature sheep","Adult cattle","Broiler chicken"}
CROPS = {"Maize","Rice","Cassava","Yam","Tomato","Sorghum"}


def reference(db, kind, label, parent=""):
    if not label or len(label)>75 or not all(c.isalnum() or c in " .()/-'’" for c in label):
        raise HTTPException(422,"Check the catalogue name.")
    if kind=="market" and not active(db,"state",parent):
        raise HTTPException(422,"Choose a supported state for this market.")
    if kind=="commodity" and parent not in ("crop","livestock"):
        raise HTTPException(422,"Choose crop or livestock.")
    if kind in ("unit","state") and parent:
        raise HTTPException(422,"Invalid catalogue relationship.")
    if kind=="unit" and label not in ("kg","50 kg bag","100 kg bag","head"):
        raise HTTPException(422,"Use kg, 50 kg bag, 100 kg bag or head.")
    if not db.one("SELECT id FROM catalog WHERE kind=? AND lower(label)=lower(?) AND parent=?",kind,label,parent):
        db.run("INSERT INTO catalog VALUES(?,?,?,?,1)", uid(),kind,label,parent)


def active(db,kind,label):
    return db.one("SELECT * FROM catalog WHERE active=1 AND kind=? AND label=?",kind,label)


def setup(db):
    if db.one("SELECT id FROM catalog LIMIT 1"):
        return
    for c in sorted(ANIMALS|CROPS):
        reference(db,"commodity",c,"livestock" if c in ANIMALS else "crop")
    for unit in ("kg","50 kg bag","100 kg bag","head"):
        reference(db,"unit",unit)
    for st in "Abia|Adamawa|Akwa Ibom|Anambra|Bauchi|Bayelsa|Benue|Borno|Cross River|Delta|Ebonyi|Edo|Ekiti|Enugu|FCT|Gombe|Imo|Jigawa|Kaduna|Kano|Katsina|Kebbi|Kogi|Kwara|Lagos|Nasarawa|Niger|Ogun|Ondo|Osun|Oyo|Plateau|Rivers|Sokoto|Taraba|Yobe|Zamfara".split("|"):
        reference(db,"state",st)
    for state,name in [("FCT","Wuse"),("FCT","Garki"),("Kano","Dawanau"),("Lagos","Mile 12"),("Kaduna","Kawo"),("Borno","Maiduguri")]:
        reference(db,"market",name,state)


def validate(db,c,u,s,m):
    item=active(db,"commodity",c)
    if not item or not active(db,"unit",u) or not active(db,"state",s):
        raise HTTPException(422,"Choose a supported commodity, unit and state.")
    if (item["parent"]=="livestock")!=(u=="head"):
        raise HTTPException(422,"Use a defined livestock class per head, or a crop by weight.")
    if m and not db.one("SELECT id FROM catalog WHERE kind='market' AND label=? AND parent=? AND active=1",m,s):
        raise HTTPException(422,"Check that the market belongs to the selected state.")
    return item


def amount(value):
    try:
        n=Decimal(str(value))
        if not n.is_finite() or n<=0 or n>100000000 or n*100!=int(n*100):
            raise ValueError()
        return int(n*100)
    except (ValueError,InvalidOperation):
        raise HTTPException(422,"Enter a positive naira amount with at most two decimal places.")


def save(db,c,u,s,m,value,when,source,link="",reporter="",note="",pending=False):
    validate(db,c,u,s,m)
    if not m or date.fromisoformat(when)>today():
        raise HTTPException(422,"Select a market and a date no later than today.")
    price=amount(value)
    args=(uid(),c,u,s,m,price,when,stamp(),source,link,"pending" if pending else "approved",reporter,note)
    if pending:
        changed=db.run("INSERT INTO prices VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING",*args)
        if not changed.rowcount:
            raise HTTPException(409,"You already submitted this observation.")
    else:
        db.run("""INSERT INTO prices VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                  ON CONFLICT(commodity,unit,state,market,observed,source,reporter)
                  DO UPDATE SET kobo=excluded.kobo,fetched=excluded.fetched,link=excluded.link""",*args)


def quote(db,c,u,s,m=""):
    item=validate(db,c,u,s,m)
    units={"head":1} if item["parent"]=="livestock" else {"kg":1,"50 kg bag":50,"100 kg bag":100}
    def candidates(market):
        rows=db.all("""SELECT id,commodity,unit,state,market,kobo,observed,fetched,source,link FROM prices p
          WHERE commodity=? AND state=? AND status='approved' AND (market=? OR ?='')
          AND EXISTS(SELECT 1 FROM catalog WHERE kind='market' AND label=p.market AND parent=p.state AND active=1)
          AND EXISTS(SELECT 1 FROM catalog WHERE kind='unit' AND label=p.unit AND active=1)
          ORDER BY observed DESC, CASE WHEN source='Farmer report' THEN 1 ELSE 0 END,
          CASE WHEN unit=? THEN 0 ELSE 1 END, fetched DESC,id""",c,s,market,market,u)
        return [r for r in rows if r["unit"] in units]
    rows=candidates(m)
    fallback=bool(m and not rows)
    if fallback:
        rows=candidates("")
    if not rows:
        db.run("INSERT INTO events VALUES(?,?,?,?)",stamp(),"market","missing",None)
        return {"status":"missing","trend":[],"price":None,"fallback":False}
    first=rows[0]
    def show(r):
        return {**r, "ngn":float((Decimal(r["kobo"])*units[u]/units[r["unit"]]/100).quantize(Decimal("0.01"))),
                "display_unit":u}
    trend={}
    for r in rows:
        if r["market"]==first["market"] and r["source"]==first["source"] and r["unit"]==first["unit"]:
            trend.setdefault(r["observed"],show(r))
    days=(today()-date.fromisoformat(first["observed"])).days
    status="stale" if days>DAYS else "recent"
    db.run("INSERT INTO events VALUES(?,?,?,?)",stamp(),"market",status,first["id"])
    points=list(trend.values())[:12][::-1]
    return {"status":status,"fallback":fallback,"age":days,"price":show(first),
            "trend":points if len(points)>=3 else []}


def download(url, limit=32_000_000):
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS feeds")
    with urlopen(Request(url,headers={"User-Agent":"FAMA university market research/1.0"}),timeout=10) as response:
        raw=response.read(limit+1)
        if len(raw)>limit:
            raise ValueError("Oversized feed")
        return raw.decode("utf-8-sig")


def wfp_rows():
    info=json.loads(download("https://data.humdata.org/api/3/action/package_show?id="+DATASET, 2000000))
    url=next(v["url"] for v in info["result"]["resources"] if v["name"].lower()=="wfp_food_prices_nga.csv")
    if urlsplit(url).hostname!="data.humdata.org":
        raise ValueError("Unexpected host")
    mapping={"maize":"Maize","rice":"Rice","tomatoes":"Tomato","cassava":"Cassava",
             "yam":"Yam","sorghum":"Sorghum","maize (white)":"White maize","maize (yellow)":"Yellow maize",
             "rice (local)":"Local rice","rice (imported)":"Imported rice","sorghum (white)":"White sorghum",
             "sorghum (red)":"Red sorghum"}
    cutoff=(today()-timedelta(days=400)).isoformat()
    for row in csv.DictReader(io.StringIO(download(url))):
        c=mapping.get(row["commodity"].lower())
        if (not c or row["date"]<cutoff or row["currency"]!="NGN" or row["unit"].lower()!="kg"
                or row["pricetype"]!="Retail" or row.get("priceflag","actual").lower()!="actual"):
            continue
        yield dict(commodity=c,unit="kg",state=row["admin1"],market=row["market"],
                   ngn=row["price"],date=row["date"],category="crop")


def sync(manual=False):
    global last_attempt
    if DEMO:
        return {"state":"Demo uses local samples only","added":0}
    if not LOCK.acquire(False):
        return {"state":"Already syncing","added":0}
    try:
        if not manual and time.monotonic()-last_attempt<900 and last_attempt:
            return
        last_attempt=time.monotonic()
        totals=[]
        for source,link,reader in [("WFP · HDX",HDX,wfp_rows)]+(
              [("Partner",os.getenv("FAMA_PRICE_SOURCE",""),lambda:json.loads(download(FEED))["observations"])] if FEED else []):
            if not manual:
                from datetime import datetime
                with database() as db:
                    ok=db.one("SELECT finished FROM syncs WHERE source=? AND state='ok' ORDER BY finished DESC LIMIT 1",source)
                if ok and time.time()-datetime.fromisoformat(ok["finished"]).timestamp()<86400:
                    continue
            start=stamp()
            count=0
            state="ok"
            try:
                if not link.startswith("https://"):
                    raise ValueError("Require public attribution link")
                rows=list(reader())
                with database() as db:
                    for row in rows:
                        try:
                            c,u,s,m=(row[k].strip() for k in ("commodity","unit","state","market"))
                            if not active(db,"state",s) or not m:
                                continue
                            observed=date.fromisoformat(row["date"])
                            when=observed.isoformat()
                            if observed>today() or row.get("currency","NGN")!="NGN":
                                continue
                            amount(row["ngn"])
                            if source=="WFP · HDX":
                                reference(db,"commodity",c,"crop")
                            reference(db,"market",m,s)
                            save(db,c,u,s,m,row["ngn"],when,source,link)
                            count+=1
                        except (HTTPException,KeyError,ValueError,AttributeError,TypeError):
                            continue
                if not count:
                    state="no valid observations"
            except Exception:
                state="feed unavailable"
                count=0
            with database() as db:
                db.run("INSERT INTO syncs VALUES(?,?,?,?,?)",start,stamp(),source,count,state)
            totals.append((source,state,count))
        return {"state":", ".join(f"{name} · {status}" for name,status,_ in totals) or "Up to date",
                "added":sum(n for _,_,n in totals)}
    finally:
        LOCK.release()


def parse_price(db,q):
    def contains(label):
        return bool(re.search(r"\b"+re.escape(label.lower())+r"s?\b",q))
    q=re.sub(r"\b(?:kilograms?|kilos?|kgs)\b","kg",q.lower())
    q=re.sub(r"\babuja\b","fct",re.sub(r"\bcorn\b","maize",q))
    catalog=db.all("SELECT * FROM catalog WHERE active=1 ORDER BY length(label) DESC")
    def find(k):
        return next((r for r in catalog if r["kind"]==k and contains(r["label"])),{})
    c=find("commodity")
    m=find("market")
    s=find("state").get("label") or m.get("parent")
    if not c or not s:
        return None
    for kind in ("state","market","commodity"):
        matches={r["label"].casefold() for r in catalog if r["kind"]==kind and contains(r["label"])}
        if len([n for n in matches if not any(n!=b and n in b for b in matches)])>1:
            return None
    if ' and ' in q and sum(1 for r in catalog if r['kind']=='commodity' and contains(r['label']))>1:
        return None
    if c["parent"]=="livestock":
        if re.search(r"\b(kg|kilo|bags?|sacks?)\b",q):
            return None
        u="head"
    elif re.search(r"\b100\s*kg\b",q):
        u="100 kg bag"
    elif re.search(r"\b50\s*kg\b",q):
        u="50 kg bag"
    elif re.search(r"\b1\s*kg\b",q) and not re.search(r"\bbags?|sacks?",q):
        u="kg"
    elif re.search(r"\b\d+\s*kg|bags?|sacks?",q):
        return None
    elif re.search(r"\b(kg|kilos?)\b",q):
        u="kg"
    else:
        return None
    if m and m["parent"]!=s:
        return None
    return quote(db,c["label"],u,s,m.get("label",""))


def price_answer(db,q,lang):
    result=parse_price(db,q)
    base=dict(kind="price",sources=[],score=0,market=result)
    if not result:
        if lang=="pcm":
            return dict(base,answer="Which product, state or market, and unit? Try ‘How much be maize per kg for Kano?’")
        return dict(base,answer="Which product, state or market, and unit? Try ‘price of maize per kg in Kano’ or ‘price of a mature goat in Abuja’.")
    p=result["price"]
    if not p:
        return dict(base,answer="We never get approved price for that one." if lang=="pcm" else "No approved price for that selection yet.")
    prefix=("Older record. " if result["status"]=="stale" else "")+("Another market. " if result["fallback"] else "")
    verb="na" if lang=="pcm" else "was"
    return dict(base,answer=f"{prefix}{p['commodity']} {verb} ₦{p['ngn']:,.2f} per {p['display_unit']} at {p['market']}, {p['state']} on {p['observed']}. Source: {p['source']}.")
