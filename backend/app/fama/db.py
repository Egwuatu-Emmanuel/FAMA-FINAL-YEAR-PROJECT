"""Small DB adapter. The SQLite edition is for local demonstrations."""
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HOME = Path(os.getenv("FAMA_HOME", ROOT / "runtime" / "fama"))
URL = os.getenv("FAMA_DATABASE_URL")
DEMO = os.getenv("FAMA_MODE", "production") == "demo"
ORIGIN = os.getenv("FAMA_ORIGIN", "").rstrip("/")
KEY = os.getenv("FAMA_SECRET") or secrets.token_urlsafe(48)


def uid():
    return secrets.token_hex(16)


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def today():
    return datetime.now(timezone(timedelta(hours=1))).date()


class Store:
    def __init__(self, connection):
        self.conn = connection

    def run(self, sql, *args):
        return self.conn.execute(sql.replace("?", "%s") if URL else sql, args)

    def one(self, sql, *args):
        row = self.run(sql, *args).fetchone()
        return dict(row) if row else None

    def all(self, sql, *args):
        return [dict(r) for r in self.run(sql, *args).fetchall()]

    def log(self, actor, event, target):
        self.run("INSERT INTO audit VALUES(?,?,?,?)", stamp(), actor, event, target)


@contextmanager
def database():
    if URL:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(URL, row_factory=dict_row, connect_timeout=5)
    else:
        HOME.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(HOME / "demo.sqlite", timeout=12)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield Store(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def init():
    if not DEMO:
        if not URL or not ORIGIN.startswith("https://") or len(os.getenv("FAMA_SECRET", "")) < 32:
            raise RuntimeError("Set FAMA_DATABASE_URL, HTTPS FAMA_ORIGIN and a long random FAMA_SECRET.")
    if DEMO and URL:
        raise RuntimeError("Demo data must stay in the local SQLite store.")
    HOME.mkdir(parents=True, exist_ok=True)
    with database() as db:
        if URL:
            db.run("CREATE EXTENSION IF NOT EXISTS vector")
        else:
            db.run("PRAGMA journal_mode=WAL")
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        for sql in schema.split(";"):
            if sql.strip():
                db.run(sql.replace("VECTOR(768)", "TEXT") if not URL else sql)
        if URL:
            db.run("CREATE INDEX IF NOT EXISTS semantic_idx ON passages USING hnsw (embedding vector_cosine_ops)")
            db.run("CREATE INDEX IF NOT EXISTS text_idx ON passages USING gin(to_tsvector('simple',body))")
        db.run("DELETE FROM sessions WHERE expires<=?", int(time.time()))
        db.run("DELETE FROM challenges WHERE expires<=?", int(time.time()))
        db.run("DELETE FROM transcripts WHERE expires<=?", int(time.time()))
