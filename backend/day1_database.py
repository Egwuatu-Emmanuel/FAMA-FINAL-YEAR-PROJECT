"""Create an isolated local Docker lab, run schema and smoke tests, keep the volume."""
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = ROOT / ".env.fama-day1"
COMPOSE = ["docker", "compose", "-f", "compose.day1.yaml"]


def run():
    try:
        with PASSWORD.open("x", encoding="utf-8") as key:
            key.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    env = {**os.environ, "FAMA_DB_PASSWORD": PASSWORD.read_text(encoding="utf-8").strip()}
    def compose(args, data=None):
        subprocess.run(COMPOSE + args, cwd=ROOT, env=env, input=data, check=True)
    if sys.argv[1:] == ["stop"]:
        compose(["stop"])
        return
    if sys.argv[1:]:
        raise SystemExit("Usage: python backend/day1_database.py [stop]")
    compose(["up", "-d", "--wait", "db"])
    sql = ["backend/migrations/001_day1_sources.sql", "backend/tests/day1_db.sql"]
    for path in sql:
        compose(["exec", "-T", "db", "psql", "-X", "-v", "ON_ERROR_STOP=1",
                 "-U", "fama", "-d", "fama_day1"], (ROOT / path).read_bytes())
    print("PASS: schema, repeat insert, vector lookup and source retirement.")


if __name__ == "__main__":
    try:
        run()
    except FileNotFoundError as exc:
        raise SystemExit("Check that Docker Desktop is installed and open. " + str(exc))
    except subprocess.CalledProcessError:
        raise SystemExit("Database check failed. See Docker or SQL output above.")
