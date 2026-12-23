"""Administrative CLI. Grant staff roles only to verified accounts."""
import argparse
from pathlib import Path
from .db import database, DEMO, stamp
from .auth import phone
from .api import bootstrap
from .advisory import pages, ingest
from .demo import IITA


def main():
    cmd=argparse.ArgumentParser()
    cmd.add_argument("task",choices=["import-guide","admin","expert","farmer"])
    cmd.add_argument("value",help="Local PDF path or a verified staff phone number")
    args=cmd.parse_args()
    bootstrap()
    with database() as db:
        if args.task=="import-guide":
            file=Path(args.value)
            text=pages(file.read_bytes(),file.name)
            front=" ".join(" ".join(text[:6]).casefold().split())
            if not all(k in front for k in ("maize","northern nigeria","2020","kamara","iita")):
                raise SystemExit("Choose the text-readable 2020 IITA northern Nigeria maize guide.")
            key=ingest(db,"Guide to maize production in northern Nigeria","IITA","2020",IITA,"maize",text)
            db.log("operator","import",key)
            print("Pending review.",len(text),"PDF pages. Use Admin desk > Documents.")
        else:
            if DEMO:
                raise SystemExit("Use the demo roles in the sign-in menu.")
            row=db.one("UPDATE users SET role=? WHERE phone=? RETURNING id",args.task,phone(args.value))
            if not row:
                raise SystemExit("Account must be registered and verified first.")
            db.run("DELETE FROM sessions WHERE owner=?",row["id"])
            db.log("operator","grant "+args.task,row["id"])
            print("Role updated. Sign in again.")


if __name__=="__main__":
    main()
