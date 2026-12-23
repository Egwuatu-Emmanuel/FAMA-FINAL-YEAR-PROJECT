"""Offline bridge for the browser tests. No listening socket or external API."""
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend/tests"))
from test_release import Client, api, db

if not db.DEMO or db.URL:
    raise RuntimeError("Browser test requires demo mode.")
with tempfile.TemporaryDirectory() as folder:
    db.HOME=Path(folder)
    api.bootstrap()
    c=Client()
    for line in sys.stdin:
        try:
            path,body=json.loads(line)
            result=c.call(path,body)
            print(json.dumps(result),flush=True)
        except Exception as e:
            print(json.dumps({"test_error":str(e)}),flush=True)
