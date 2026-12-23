"""One-command setup for the offline-capable classroom edition."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv" / ("fama%d%d" % sys.version_info[:2])
PY = ENV / ("Scripts/python.exe" if os.name=="nt" else "bin/python")
WEB = ROOT / "frontend"
REQ = ROOT / "backend/requirements-fama.txt"


def run(*args):
    subprocess.run([str(a) for a in args],cwd=ROOT,check=True)


def signature(files):
    h=hashlib.sha256()
    for path in sorted(files):
        if path.is_file():
            h.update(path.read_bytes())
    return h.hexdigest()


def setup(build):
    if sys.version_info<(3,12):
        raise SystemExit("Use Python 3.12, 3.13 or 3.14.")
    if not PY.exists():
        print("Preparing a private Python environment…",flush=True)
        venv.create(ENV,with_pip=True)
    fingerprint=signature([REQ,ROOT/"backend/requirements-day1.txt"])
    marker=ENV/"deps.txt"
    if not marker.exists() or marker.read_text()!=fingerprint:
        run(PY,"-m","pip","install","--disable-pip-version-check","-r",REQ)
        marker.write_text(fingerprint)
    if not build:
        return
    web_hash=signature([WEB/"index.html",WEB/"package-lock.json",WEB/"vite.config.js",
                        *(WEB/"src").glob("*"),*(WEB/"public").glob("*")])
    compiled=ENV/"web.txt"
    if not compiled.exists() or compiled.read_text()!=web_hash or not (WEB/"dist/index.html").exists():
        npm=shutil.which("npm.cmd" if os.name=="nt" else "npm")
        if not npm:
            raise SystemExit("Install Node.js 22.12+ or 24 and reopen PowerShell.")
        run(npm,"--prefix",WEB,"ci","--no-audit","--no-fund")
        run(npm,"--prefix",WEB,"run","build")
        compiled.write_text(web_hash)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["demo","setup","test","evaluate","import-guide"],default="demo",nargs="?")
    parser.add_argument("--pdf",type=Path,default=Path.home()/"Downloads/GuidetoMaizeProductioninNorthernNigeria.pdf")
    parser.add_argument("--port",type=int,default=8000)
    cmd=parser.parse_args()
    if os.getenv("FAMA_DATABASE_URL") or os.getenv("FAMA_MODE","demo")!="demo":
        raise SystemExit("This launcher is demo-only. Use the deployment instructions for a live server.")
    os.environ["FAMA_MODE"]="demo"
    os.environ["PYTHONUTF8"]="1"
    setup(cmd.command in ("demo","setup"))
    if cmd.command=="demo":
        print(f"FAMA demo | Open http://127.0.0.1:{cmd.port} | Stop with Ctrl+C",flush=True)
        run(PY,"-m","uvicorn","backend.app.fama.api:app","--host","127.0.0.1","--port",cmd.port,"--no-access-log")
    elif cmd.command=="test":
        run(PY,"-m","unittest","discover","-s","backend/tests","-p","test_release*.py","-v")
    elif cmd.command=="evaluate":
        run(PY,"-m","evaluation.release")
    elif cmd.command=="import-guide":
        if not cmd.pdf.is_file():
            raise SystemExit('Guide not found. Use import-guide --pdf "C:\\path\\to\\your\\guide.pdf".')
        run(PY,"-m","backend.app.fama.manage","import-guide",cmd.pdf.resolve())


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError as e:
        raise SystemExit(e.returncode)
