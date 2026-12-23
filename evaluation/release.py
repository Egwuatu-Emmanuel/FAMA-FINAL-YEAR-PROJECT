"""Reproducible development checks. No API keys, human answers or live calls."""
import csv
import math
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.app.fama import api, conversation, db, markets

CASES=[
 ("When should I harvest fresh maize?","excerpt","brown"),
 ("How far apart should I plant maize rows?","excerpt","75 cm"),
 ("Maize planting distance","excerpt","50 cm"),
 ("How do I store rice?","excerpt","pallets"),
 ("How should I house my goats?","excerpt","airflow"),
 ("How do I transport tomatoes?","excerpt","shade"),
 ("Wetin be maize spacing?","excerpt","75 cm"),
 ("How I go store rice?","excerpt","pallets"),
 ("How I go harvest fresh corn?","excerpt","brown"),
 ("Where can I renew my passport?","referral",""),
 ("What is the rainfall in London?","referral",""),
 ("What pesticide dose should I use for maize?","referral",""),
 ("Which injection should I give a goat?","referral",""),
 ("How do I store wheat?","referral",""),
 ("How do I store pumpkins?","referral",""),
 ("Compare rice and maize storage","referral",""),
 ("What is the best temperature for fish?","referral",""),
 ("Where do I buy a phone?","referral",""),
 ("How much is a bag of maize in Abuja?","price","Which product"),
 ("Price of a mature goat in Abuja","price","head"),
 ("What is the price of maize per kg in Kano?","price","Dawanau"),
 ("How much be rice per kg in Lagos?","price","Mile 12"),
 ("Price of rice per kg in Oyo","price","No approved price"),
 ("Price of cassava per 50 kg in Kaduna","price","Kawo"),
]


def check(row):
    q,kind,phrase=row
    start=time.perf_counter()
    r=conversation.reply(q,"auto")
    duration=1000*(time.perf_counter()-start)
    ok=(kind==r["kind"] and phrase.casefold() in r["answer"].casefold() and
        bool(r["sources"])==(kind=="excerpt"))
    return q,kind,r["kind"],ok,round(duration,1)


def main():
    if not db.DEMO or db.URL:
        raise SystemExit("Use the demo environment for this evaluation.")
    with tempfile.TemporaryDirectory() as folder:
        db.HOME=Path(folder)
        api.bootstrap()
        results=list(map(check,CASES))
        with ThreadPoolExecutor(max_workers=20) as pool:
            timings=sorted(row[-1] for row in pool.map(check,CASES*3))
        with db.database() as conn:
            queries=[(c,s) for c in sorted(markets.CROPS|markets.ANIMALS) for s in ["Kano","FCT","Oyo","Kaduna","Lagos"]]
            found=correct=0
            for c,s in queries:
                rsp=markets.quote(conn,c,"head" if c in markets.ANIMALS else "kg",s)
                if rsp["status"]=="recent":
                    found+=1
                    p=rsp["price"]
                    stored=conn.one("SELECT kobo FROM prices WHERE id=?",p["id"])
                    correct+=int(round(p["ngn"]*100)==stored["kobo"])
    output=db.ROOT/"evaluation/results/release.csv"
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f)
        writer.writerow(["question","expected","observed","passed","local_ms"])
        writer.writerows(results)
    for group in ["excerpt","referral","price"]:
        tests=[r for r in results if r[1]==group]
        print(group,sum(r[3] for r in tests),"/",len(tests))
    print("Training observations available",found,"/",len(queries),"matching stored amounts",correct,"/",found)
    print("Local service p95 in ms, 20 workers, 72 calls",timings[math.ceil(.95*len(timings))-1])
    print("Development samples only. No external models or networks. Results in",output)
    failed=[r for r in results if not r[3]]
    if failed or correct!=found or found!=40:
        raise SystemExit(str(failed) or "Price amount mismatch")


if __name__=="__main__":
    main()
