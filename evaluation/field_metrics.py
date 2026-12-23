"""Score de-identified, consented field records supplied by the research team."""
import argparse
import csv
from collections import defaultdict
from math import ceil
from statistics import mean, median
import re


def distance(a,b):
    costs=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        prev,costs=costs,[i]
        for j,y in enumerate(b,1):
            costs.append(min(costs[-1]+1,prev[j]+1,prev[j-1]+int(x!=y)))
    return costs[-1]


def words(s):
    return re.findall(r"\w+",s.casefold())


def score(path,kind):
    with open(path,encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    if not rows:
        raise ValueError("No measurements.")
    if kind=="speech":
        group=defaultdict(list)
        for r in rows:
            ref=words(r["reference"])
            latency=float(r["seconds"])
            if not ref or not 0<=latency<3600 or r["completed"] not in {"0","1"}:
                raise ValueError("Check transcript, latency or completion.")
            group[r["language"]].append((len(ref),distance(ref,words(r["hypothesis"])),latency,int(r["completed"])))
        for lang,data in group.items():
            length,errors,seconds,done=zip(*data)
            print(lang,"N",len(data),"WER",round(sum(errors)/sum(length),4),"median seconds",median(seconds),
                  "p90",sorted(seconds)[ceil(.9*len(seconds))-1],"completion",mean(done))
    else:
        scores=[]
        for r in rows:
            values=[int(r["Q"+str(i)]) for i in range(1,11)]
            if any(x not in range(1,6) for x in values):
                raise ValueError("SUS responses must be 1 to 5.")
            scores.append(2.5*sum(x-1 if i%2==0 else 5-x for i,x in enumerate(values)))
        print("SUS participants",len(scores),"mean",mean(scores))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=["speech","sus"])
    p.add_argument("path")
    args=p.parse_args()
    score(args.path,args.kind)
