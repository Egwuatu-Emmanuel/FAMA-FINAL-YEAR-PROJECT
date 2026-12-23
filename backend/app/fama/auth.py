"""Identity, SMS verification and revocable sessions."""
import hashlib
import hmac
import os
import re
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from fastapi import HTTPException
from .db import DEMO, KEY, uid, stamp, database

_buckets = defaultdict(deque)
_lock = Lock()


def throttle(key, limit, seconds=60):
    now = time.monotonic()
    with _lock:
        q = _buckets[key]
        while q and q[0] <= now - seconds:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, "Please wait a little before trying again.")
        q.append(now)
        if len(_buckets) > 4000:
            for k in list(_buckets):
                if not _buckets[k] or _buckets[k][-1] < now - 3600:
                    del _buckets[k]


def phone(raw):
    n = re.sub(r"[- ()]", "", raw)
    if re.fullmatch(r"0[789]\d{9}", n):
        n = "+234" + n[1:]
    if not re.fullmatch(r"\+234[789]\d{9}", n):
        raise HTTPException(422, "Use a Nigerian mobile number, for example 08012345678.")
    return n


def digest(value):
    return hmac.new(KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def hash_password(password):
    if len(password.strip()) < 10:
        raise HTTPException(422, "Use a password of at least 10 characters.")
    return Argon2id(salt=os.urandom(16), length=32, iterations=3, lanes=2,
                    memory_cost=65536).derive_phc_encoded(password.encode())


def send_sms(number, text, callback=None):
    if DEMO:
        return "simulated"
    try:
        from twilio.rest import Client
        from twilio.http.http_client import TwilioHttpClient
        sender = os.environ["TWILIO_FROM"]
        client = Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"],
                        http_client=TwilioHttpClient(timeout=6))
        client.messages.create(to=phone(number), from_=sender, body=text[:600], status_callback=callback)
        return "submitted"
    except Exception:
        return "failed"


def register(number, password):
    number = phone(number)
    throttle("verify:" + number, 3, 600)
    code = f"{secrets.randbelow(1000000):06d}"
    hashed = hash_password(password)
    with database() as db:
        if db.one("SELECT id FROM users WHERE phone=?", number):
            raise HTTPException(409, "Account already registered. Sign in instead.")
        db.run("DELETE FROM challenges WHERE phone=?", number)
        db.run("INSERT INTO challenges VALUES(?,?,?,?,?)", number, hashed, digest(number+code),
               0, int(time.time())+300)
        if send_sms(number, f"Your FAMA verification code is {code}. Expires in five minutes.") == "failed":
            raise HTTPException(503, "We could not send the code. Please try again later.")
    return {"sent": True, **({"demo_code": code} if DEMO else {})}


def verify(number, code):
    number = phone(number)
    with database() as db:
        row = db.one("UPDATE challenges SET attempts=attempts+1 WHERE phone=? AND attempts<5 AND expires>? RETURNING *",
                     number, int(time.time()))
        if row and hmac.compare_digest(row["digest"], digest(number+code)):
            db.run("DELETE FROM challenges WHERE phone=?", number)
            db.run("INSERT INTO users VALUES(?,?,?,?,?)", uid(), number, row["password"], "farmer", stamp())
            return {"verified": True}
    raise HTTPException(400, "Incorrect or expired code. Request a new code after five attempts.")


def sign_in(number, password, response, demo_role=None):
    with database() as db:
        if DEMO and demo_role in ("admin", "expert", "farmer"):
            user = db.one("SELECT * FROM users WHERE id=?", "training-"+demo_role)
        else:
            user = db.one("SELECT * FROM users WHERE phone=?", phone(number))
            try:
                if not user or user["id"].startswith("training-"):
                    raise InvalidKey()
                Argon2id.verify_phc_encoded(password.encode(), user["password"])
            except (InvalidKey, ValueError):
                raise HTTPException(401, "Check your phone number and password.")
        token = secrets.token_urlsafe(36)
        db.run("INSERT INTO sessions VALUES(?,?,?)", digest(token), user["id"], int(time.time())+3600)
        response.set_cookie("fama", token, max_age=3600, httponly=True, secure=not DEMO, samesite="strict")
        return {"role":user["role"], "id":user["id"]}


def identity(request, *roles):
    token = request.cookies.get("fama","")
    user = None
    if token:
        with database() as db:
            user = db.one("SELECT u.id,u.role FROM sessions s JOIN users u ON s.owner=u.id WHERE s.token=? AND s.expires>?",
                          digest(token), int(time.time()))
    if roles and (not user or user["role"] not in roles):
        raise HTTPException(403, "Please sign in with the right account for this action.")
    return user
