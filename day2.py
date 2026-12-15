"""Import a local copy of the maize guide and search it for source review."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from backend.app.services.advisory.maize import GuideUnavailable, retrieve
from day1 import PY


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="task", required=True)
    ingest = commands.add_parser("import-guide")
    ingest.add_argument("pdf", type=Path, nargs="?",
                        default=Path.home() / "Downloads/GuidetoMaizeProductioninNorthernNigeria.pdf")
    commands.add_parser("search").add_argument("question")
    args = parser.parse_args()
    if args.task == "search":
        print(json.dumps(retrieve(args.question), indent=2))
        return
    if not args.pdf.is_file():
        raise SystemExit('Pass the PDF location after import-guide, for example "C:\\Downloads\\guide.pdf".')
    if PY.is_file() and Path(sys.executable).absolute() != PY.absolute():
        subprocess.run([str(PY), str(Path(__file__).resolve()), "import-guide", str(args.pdf)], check=True)
        return
    try:
        from backend.app.services.advisory.import_maize import import_pdf
    except ModuleNotFoundError as error:
        if error.name != "pypdf":
            raise
        raise SystemExit("Run day1.py setup with the same Python version, then retry.")
    source = import_pdf(args.pdf)
    print(f"Indexed {len(source['passages'])} passages from 18 printed pages for local review.")
    print("Source SHA-256", source["source"]["sha256"])


if __name__ == "__main__":
    try:
        main()
    except (GuideUnavailable, ValueError, OSError) as exc:
        raise SystemExit(str(exc))
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode)
