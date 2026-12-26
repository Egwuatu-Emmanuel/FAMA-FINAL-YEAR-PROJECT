"""FAMA Day 1. Run from an extracted pack with Python 3.12 or 3.14."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv" / f"py{sys.version_info.major}{sys.version_info.minor}"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["setup", "serve", "rag", "voice", "voice-test",
                                         "api-test", "qa", "qa-live", "db", "db-stop"])
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.task == "setup":
        if not PY.is_file():
            venv.create(ENV, with_pip=True)
        subprocess.run([str(PY), "-m", "pip", "install", "-r", "backend/requirements-day1.txt"], check=True)
        print("Ready. Run the serve command in START-HERE.txt.")
        return
    if args.task == "serve":
        if not PY.is_file():
            parser.exit(1, "Run the setup command first.\n")
        cmd = [str(PY), "-m", "uvicorn", "backend.app.api.day1:app", "--host", "127.0.0.1", "--port", "8000"]
    else:
        current = sys.executable
        tasks = {
            "rag": ["-m", "backend.app.services.advisory.day1", args.question or "What is on the harvest label?"],
            "voice": ["-m", "backend.app.services.voice.day1"],
            "voice-test": ["-m", "unittest", "discover", "-s", "backend/tests", "-p", "test_day1_voice.py", "-v"],
            "api-test": ["backend/tests/day1_api_check.py"],
            "qa": ["evaluation/day1/check.py", "--out", "evaluation/results/day1-offline.csv"],
            "qa-live": ["evaluation/day1/check.py", "--api", "http://127.0.0.1:8000", "--out", "evaluation/results/day1-live.csv"],
            "db": ["backend/day1_database.py"],
            "db-stop": ["backend/day1_database.py", "stop"],
        }
        cmd = [current, *tasks[args.task]]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    try:
        launch()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode)
    except KeyboardInterrupt:
        pass
