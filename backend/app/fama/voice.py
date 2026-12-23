"""One-worker call state machine. Audio is handled by the gateway, never recorded here."""
import os
import re
import time
import xml.etree.ElementTree as ET
from threading import RLock
from fastapi import HTTPException

from . import auth, conversation
from .db import DEMO, ORIGIN, database, stamp, uid

sessions={}
mutex=RLock()
TTL=600


def expire():
    with mutex:
        for sid in list(sessions):
            if sessions[sid]["until"]<=time.monotonic():
                del sessions[sid]


def prompt(s,text,pc=None):
    return pc if s["lang"]=="pcm" and pc else text


def step(key, value="", confidence=1.0, caller=None, expected=None):
    expire()
    with mutex:
        if key not in sessions:
            if expected or value:
                raise HTTPException(409,"This call ended. Start another.")
            if len(sessions)>=200:
                raise HTTPException(429,"Call capacity reached.")
            s=dict(id=uid(),stage="language",lang="en",consent=False,until=time.monotonic()+TTL,
                   turns=0,misses=0,nonce=uid(),lock=RLock())
            with database() as db:
                db.run("INSERT INTO calls VALUES(?,?,?,'undecided',NULL,NULL)",s["id"],stamp(),"en")
            sessions[key]=s
            return view(s,"Welcome to FAMA. We process speech to answer your question. No audio is kept by FAMA. Press 1 for English or 2 for Nigerian Pidgin, or say the language.")
        s=sessions[key]
    with s["lock"]:
        if key not in sessions:
            raise HTTPException(409,"This call ended. Start another.")
        if expected and s["nonce"]!=expected:
            raise HTTPException(409,"That turn has already been processed.")
        s["until"]=time.monotonic()+TTL
        s["nonce"]=uid()
        stage=s["stage"]
        value=value.strip()
        v=value.lower().strip(" .!?")
        if not v:
            s["misses"]+=1
        else:
            s["misses"]=0
        if v in ("stop","end call","goodbye","9") or s["misses"]>=2 or (s["turns"]>=8 and stage=="question"):
            return finish(key,s)
        if stage=="language":
            if v not in ("1","2","english","pidgin","nigerian pidgin","one","two"):
                return view(s,"Please press 1 for English or 2 for Nigerian Pidgin.")
            s["lang"]="pcm" if v in ("2","pidgin","nigerian pidgin","two") else "en"
            s["stage"]="consent"
            with database() as db:
                db.run("UPDATE calls SET lang=? WHERE id=?",s["lang"],s["id"])
            return view(s,prompt(s,"May we keep a text transcript for service review for up to 30 days? 1 for yes, 2 for no. Either way you can ask a question.",
                                  "We fit keep wetin you talk as text for 30 days to check our service? Press 1 if you agree, 2 if you no agree. You fit still ask."))
        yes=v in ("1","yes","one","correct","yes please","i agree")
        if stage=="consent":
            s["consent"]=yes and .55<=confidence<=1
            with database() as db:
                db.run("UPDATE calls SET consent=? WHERE id=?","yes" if yes else "no",s["id"])
            return ask(s)
        if stage=="question":
            if not v or len(value)>500 or not .55<=confidence<=1:
                return view(s,prompt(s,"I didn’t catch that. Please repeat the question.","I no hear you well. Abeg talk am again."))
            s.update(stage="confirm",question=value)
            return view(s,prompt(s,f"I heard {value}. Press 1 to confirm or 2 to correct.",
                                 f"Na {value} I hear. Press 1 if e correct, 2 to talk again."))
        if stage=="confirm":
            if not yes or not .55<=confidence<=1:
                return ask(s)
            msg=conversation.reply(s["question"],s["lang"],channel="phone")
            s.update(turns=s["turns"]+1,stage="menu",message=msg)
            names=", ".join(dict.fromkeys(r["publisher"] for r in msg["sources"]))
            spoken=" ".join(msg["answer"].split()[:75])
            s["spoken"]=spoken+(". Source: "+names if names else "")
            with database() as db:
                db.run("UPDATE calls SET outcome=? WHERE id=?",msg["kind"],s["id"])
                if s["consent"]:
                    db.run("INSERT INTO transcripts VALUES(?,?,?,?)",s["id"],msg["question"],msg["answer"],int(time.time())+2592000)
            return view(s,s["spoken"]+menu(s))
        if stage=="menu":
            if v in ("1","repeat","again"):
                return view(s,s["spoken"]+menu(s))
            if v in ("2","next","another"):
                return ask(s)
            if v in ("3","sms","text") and .55<=confidence<=1:
                if not s.get("sent"):
                    status=auth.send_sms(caller,"FAMA • "+s["spoken"],ORIGIN+"/api/phone/sms/"+s["id"])
                    with database() as db:
                        db.run("UPDATE calls SET sms=? WHERE id=?",status,s["id"])
                    s["sent"]=status
                return view(s,"SMS "+s["sent"]+"."+menu(s))
            if v in ("4","expert") and .55<=confidence<=1 and s["consent"] and s["message"]["kind"]=="referral":
                if not s.get("referred"):
                    with database() as db:
                        conversation.insert(db,"phone",s["message"])
                        conversation.escalate(db,s["message"]["id"],"Consented phone referral")
                    s["referred"]=True
                return view(s,"Submitted for expert review."+menu(s))
            return view(s,menu(s))
        return finish(key,s)


def ask(s):
    for k in ("question","message","spoken","sent","referred"):
        s.pop(k,None)
    s["stage"]="question"
    return view(s,prompt(s,"What would you like to know about farming or market prices?",
                         "Wetin you wan ask about farm or market price?"))


def menu(s):
    extra=""
    if s["message"]["kind"]=="referral":
        extra=" Press 4 for expert review." if s["consent"] else " Please contact a local extension professional."
    return prompt(s," Press 1 to repeat, 2 for a new question, 3 for an SMS, 9 to end.",
                  " Press 1 to hear am again, 2 to ask again, 3 for text message, 9 to stop.")+extra


def finish(key,s):
    with mutex:
        sessions.pop(key,None)
    return dict(stage="end",speech="Thank you for calling FAMA. Goodbye.")


def view(s,speech):
    return dict(stage=s["stage"],speech=speech,nonce=s["nonce"])


def xml(reply):
    root=ET.Element("Response")
    if reply["stage"]=="end":
        ET.SubElement(root,"Say").text=reply["speech"]
        ET.SubElement(root,"Hangup")
    else:
        opt=dict(input="speech dtmf",action="/api/phone/incoming?turn="+reply["nonce"],
                 method="POST",timeout="7",speechTimeout="2",numDigits="1",actionOnEmptyResult="true",language="en-GB")
        gather=ET.SubElement(root,"Gather",**opt)
        ET.SubElement(gather,"Say",language="en-GB").text=reply["speech"]
    return ET.tostring(root,encoding="unicode")


def gateway(path,query,params,signature):
    if DEMO or not os.getenv("TWILIO_AUTH_TOKEN"):
        raise HTTPException(503,"Telephone service is not configured.")
    from twilio.request_validator import RequestValidator
    url=ORIGIN+path+("?"+query if query else "")
    if (not RequestValidator(os.environ["TWILIO_AUTH_TOKEN"]).validate(url,params,signature)
            or params.get("AccountSid")!=os.getenv("TWILIO_ACCOUNT_SID")):
        raise HTTPException(403,"Invalid gateway signature.")
    return auth.digest(params.get("CallSid",""))
